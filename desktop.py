"""RoamScope desktop entry point. All collection and rendering run off Tk's UI thread."""
import argparse
import os
from pathlib import Path
import queue
import sys
import tkinter as tk
from tkinter import ttk, filedialog, messagebox
import webbrowser

from roamscope.association import state
from roamscope.survey import DesktopWorker, SurveyConfig, desktop_backend
from roamscope.util import freq_to_band


def open_folder(path):
    import subprocess
    if sys.platform == "win32":
        os.startfile(str(path))
    else:
        subprocess.Popen(["open" if sys.platform == "darwin" else "xdg-open", str(path)])


class RoamScopeWindow:
    def __init__(self, root, factory=desktop_backend, start_worker=True):
        self.root, self.messages, self.result = root, queue.Queue(), None
        self.closing = self.closed = False
        self.worker = DesktopWorker(factory, lambda kind, value: self.messages.put((kind, value)))
        root.title("RoamScope · Standalone")
        root.minsize(810, 570)
        root.columnconfigure(0, weight=1)
        root.rowconfigure(0, weight=1)
        outer = ttk.Frame(root, padding=20)
        outer.grid(sticky="nsew")
        outer.columnconfigure(0, weight=1)
        ttk.Label(outer, text="RoamScope", font=("TkDefaultFont", 20, "bold")).grid(sticky="w")
        self.status = tk.StringVar(value="Detecting Wi-Fi…")
        ttk.Label(outer, textvariable=self.status, wraplength=760).grid(sticky="ew", pady=(3, 12))
        form = ttk.LabelFrame(outer, text="Survey settings", padding=12)
        form.grid(sticky="ew")
        form.columnconfigure(1, weight=1)
        self.name = tk.StringVar(value="Site survey")
        self.interval = tk.StringVar(value="2")
        self.duration = tk.StringVar(value="0")
        self.scan = tk.StringVar(value="30")
        self.output = tk.StringVar(value=str(Path.home() / "RoamScope Surveys"))
        self.entries = []
        for row, (label, value) in enumerate((
            ("Survey name", self.name), ("Sampling interval (seconds)", self.interval),
            ("Duration (seconds; 0 = unlimited)", self.duration),
            ("Neighbor scan interval (seconds; 0 = off)", self.scan),
            ("Output directory", self.output)), 0):
            ttk.Label(form, text=label).grid(row=row, column=0, sticky="w", pady=3, padx=(0, 10))
            entry = ttk.Entry(form, textvariable=value)
            entry.grid(row=row, column=1, sticky="ew", pady=3)
            self.entries.append(entry)
        self.browse = ttk.Button(form, text="Browse…", command=self.choose_folder)
        self.browse.grid(row=4, column=2, padx=(8, 0))
        telemetry = ttk.LabelFrame(outer, text="Current Wi-Fi", padding=12)
        telemetry.grid(sticky="ew", pady=(12, 0))
        for col in (1, 3):
            telemetry.columnconfigure(col, weight=1)
        self.fields = {}
        for i, key in enumerate(("Status", "Interface", "SSID", "BSSID", "RSSI", "Noise",
                                 "SNR", "Channel", "Band", "Frequency", "Width", "Tx PHY rate", "Rx PHY rate")):
            row, col = divmod(i, 2)
            col *= 2
            value = tk.StringVar(value="Unavailable")
            self.fields[key] = value
            ttk.Label(telemetry, text=key + ":").grid(row=row, column=col, sticky="w", padx=(0, 8), pady=2)
            ttk.Label(telemetry, textvariable=value, wraplength=230).grid(row=row, column=col+1, sticky="w", pady=2)
        self.diagnostic = tk.StringVar(value="Wi-Fi permission may be required.")
        ttk.Label(outer, textvariable=self.diagnostic, wraplength=760).grid(sticky="ew", pady=8)
        self.progress = tk.StringVar(value="Elapsed 00:00  |  Samples 0  |  Roams 0")
        ttk.Label(outer, textvariable=self.progress, font=("TkDefaultFont", 11, "bold")).grid(sticky="w", pady=4)
        actions = ttk.Frame(outer)
        actions.grid(sticky="ew", pady=(8, 0))
        self.start_button = ttk.Button(actions, text="Start Survey", command=self.start_survey)
        self.stop_button = ttk.Button(actions, text="Stop Survey & Generate Report", command=self.stop_survey, state="disabled")
        self.report_button = ttk.Button(actions, text="Open Report", command=self.open_report, state="disabled")
        self.folder_button = ttk.Button(actions, text="Open Output Folder", command=self.open_output, state="disabled")
        for button in (self.start_button, self.stop_button, self.report_button, self.folder_button):
            button.pack(side="left", padx=(0, 8))
        root.protocol("WM_DELETE_WINDOW", self.close)
        if start_worker:
            self.worker.start()
            root.after(100, self.poll)

    def choose_folder(self):
        path = filedialog.askdirectory(initialdir=str(Path(self.output.get()).expanduser().parent))
        if path:
            self.output.set(path)

    def set_busy(self, busy):
        for widget in [*self.entries, self.browse, self.start_button]:
            widget.configure(state="disabled" if busy else "normal")
        self.stop_button.configure(state="normal" if busy else "disabled")

    def start_survey(self):
        try:
            if not self.output.get().strip():
                raise ValueError("Choose an output directory.")
            config = SurveyConfig(self.name.get(), Path(self.output.get()), float(self.interval.get()),
                                  float(self.duration.get()), float(self.scan.get()))
            config.validate()
            if self.worker.start_survey(config):
                self.set_busy(True)
                self.status.set("Checking Wi-Fi association…")
                self.progress.set("Elapsed 00:00  |  Samples 0  |  Roams 0")
                self.result = None
                self.report_button.configure(state="disabled")
                self.folder_button.configure(state="disabled")
        except ValueError as exc:
            messagebox.showerror("Survey settings", str(exc))

    def stop_survey(self):
        self.worker.stop_survey()
        self.status.set("Stopping; waiting for the current collection and report…")
        self.stop_button.configure(state="disabled")

    def open_report(self):
        if self.result:
            webbrowser.open(self.result["report"].resolve().as_uri())

    def open_output(self):
        if self.result:
            open_folder(self.result["folder"])

    def display(self, sample):
        def fmt(key, unit=""):
            value = sample.get(key)
            return "Unavailable" if value is None or value == "" else f"{value}{unit}"
        rss, noise = sample.get("rssi"), sample.get("noise")
        association = state(sample)
        labels = {"connected": "Connected", "disconnected": "Disconnected", "unknown": "Identity unavailable"}
        vals = {"Status": labels[association], "Interface": sample.get("interface_label") or fmt("interface"),
                "SSID": fmt("ssid"), "BSSID": fmt("bssid"),
                "RSSI": fmt("rssi", " dBm") + (" (estimated)" if rss is not None and sample.get("rssi_source") == "estimated quality" else ""),
                "Noise": fmt("noise", " dBm"),
                "SNR": f"{rss-noise:g} dB (derived)" if rss is not None and noise is not None else "Unavailable",
                "Channel": fmt("channel"), "Band": freq_to_band(sample.get("freq_mhz")) or "Unavailable",
                "Frequency": fmt("freq_mhz", " MHz"), "Width": fmt("width_mhz", " MHz"),
                "Tx PHY rate": fmt("tx_mbps", " Mbps"), "Rx PHY rate": fmt("rx_mbps", " Mbps")}
        for key, value in vals.items():
            self.fields[key].set(value)
        message = sample.get("diagnostic") or ""
        if association != "connected":
            message += " | Check Wi-Fi and Location permissions; roaming unavailable."
        self.diagnostic.set(message.strip(" |"))

    def poll(self):
        while True:
            try:
                kind, data = self.messages.get_nowait()
            except queue.Empty:
                break
            if kind == "telemetry":
                self.display(data)
            elif kind == "status" and not self.closing:
                self.status.set(data)
            elif kind == "progress":
                elapsed = int(data["elapsed"])
                self.progress.set(f"Elapsed {elapsed//60:02}:{elapsed%60:02}  |  Samples {data['samples']}  |  Roams {data['roams']}  |  Gaps {data['gaps']}")
            elif kind == "result":
                self.result = data
                self.report_button.configure(state="normal")
                self.folder_button.configure(state="normal")
            elif kind == "error":
                self.status.set(data)
            elif kind == "idle" and not self.closing:
                self.set_busy(False)
            elif kind == "closed":
                self.closed = True
                self.start_button.configure(state="disabled")
                if self.closing:
                    self.root.destroy()
                    return
        self.root.after(100, self.poll)

    def close(self):
        if self.closed:
            self.root.destroy()
            return
        self.closing = True
        self.worker.close()
        self.set_busy(True)
        self.stop_button.configure(state="disabled")
        self.status.set("Closing after current survey has been saved…")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--smoke-test", metavar="MARKER")
    args = parser.parse_args()
    if args.smoke_test:
        from roamscope.smoke import run_smoke
        return run_smoke(Path(args.smoke_test))
    root = tk.Tk()
    RoamScopeWindow(root)
    root.mainloop()
    return 0


if __name__ == "__main__":
    sys.exit(main())
