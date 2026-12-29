"""Headless survey lifecycle shared with the desktop UI; no Tk calls here."""
from dataclasses import dataclass
from datetime import datetime
import math
from pathlib import Path
import re
import threading
import time
import tempfile

from . import collectors, report, store
from .association import normalize, state
from .exports import export_csv
from .roam import RoamTracker


@dataclass(frozen=True)
class SurveyConfig:
    name: str
    output: Path
    interval: float = 2
    duration: float = 0
    scan_interval: float = 30

    def validate(self):
        if not math.isfinite(self.interval) or self.interval < 0.25:
            raise ValueError("Sample interval must be at least 0.25 seconds.")
        if not math.isfinite(self.duration) or self.duration < 0:
            raise ValueError("Duration must be non-negative (0 = unlimited).")
        if not math.isfinite(self.scan_interval) or self.scan_interval < 0:
            raise ValueError("Scan interval must be non-negative.")


def sample_backend(backend):
    try:
        raw, neighbors = backend.collect()
        sample = normalize(raw, backend.name, time.time())
        if backend.name == "windows":
            sample.setdefault("diagnostic", collectors._WINDOWS_DIAGNOSTIC)
        if state(sample) != "connected" and not sample.get("diagnostic"):
            sample["diagnostic"] = "Association identity unavailable; no roam inferred."
        return sample, neighbors
    except Exception as exc:
        sample = normalize(None, backend.name, time.time())
        sample["diagnostic"] = "Collector failed: " + type(exc).__name__
        return sample, None


def is_roam(event):
    return bool(event and event["reason"] not in ("disconnect", "reconnect"))


class SurveyRunner:
    """Run on one worker thread, with its own DB connection and interruptible waits."""
    def __init__(self, backend, emit=lambda kind, value: None):
        self.backend, self.emit = backend, emit

    def run(self, config, stop):
        config.validate()
        self.emit("status", "Checking connected Wi-Fi identity…")
        first, neighbors = sample_backend(self.backend)
        self.emit("telemetry", first)
        if stop.is_set():
            self.emit("status", "Survey canceled before capture.")
            return None
        if state(first) != "connected":
            raise ValueError("Survey cannot start without a valid connected SSID and BSSID. "
                             + first.get("diagnostic", "Check Wi-Fi and Location permissions."))
        root = Path(config.output).expanduser()
        root.mkdir(parents=True, exist_ok=True)
        name = re.sub(r"[^A-Za-z0-9_-]+", "-", config.name).strip("-")[:60] or "survey"
        stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
        folder = Path(tempfile.mkdtemp(prefix=f"roamscope-{name}-{stamp}-", dir=root))
        dbpath = folder / "survey.sqlite"
        tracker, count, roams, gaps = RoamTracker(), 0, 0, 0
        start = time.monotonic()
        next_scan = start
        outcome = "completed"
        self.emit("status", "Survey running")
        db = store.open_db(str(dbpath))
        try:
            for key, value in (("platform", self.backend.name), ("survey_name", config.name),
                               ("started", datetime.now().isoformat(timespec="seconds")),
                               ("sampling_interval_s", str(config.interval)),
                               ("scan_source", "CoreWLAN cache (age unknown)" if self.backend.name == "macos" else "backend scan output")):
                store.set_meta(db, key, value)
            sample, pending = first, neighbors
            while True:
                tick = time.monotonic()
                if stop.is_set() or (count and config.duration and tick - start >= config.duration):
                    break
                count += 1
                if state(sample) != "connected":
                    gaps += 1
                store.insert_sample(db, sample)
                # Only scan periodically; never select the association from scan results.
                nb = pending
                if config.scan_interval and tick >= next_scan and not stop.is_set():
                    if nb is None:
                        try:
                            nb = self.backend.scan()
                        except Exception:
                            nb = []
                            self.emit("status", "Neighbor scan unavailable; association capture continues.")
                    store.insert_scans(db, nb, sample["ts_epoch"])
                    next_scan = tick + config.scan_interval
                event = tracker.feed(sample, nb)
                if event:
                    store.insert_roam(db, event)
                    roams += int(is_roam(event))
                self.emit("telemetry", sample)
                self.emit("progress", {"samples": count, "roams": roams, "gaps": gaps,
                                       "elapsed": time.monotonic() - start})
                if event:
                    self.emit("event", event)
                delay = max(0, config.interval - (time.monotonic() - tick))
                if config.duration:
                    delay = min(delay, max(0, config.duration - (time.monotonic() - start)))
                if stop.wait(delay) or (config.duration and time.monotonic() - start >= config.duration):
                    break
                sample, pending = sample_backend(self.backend)
            if stop.is_set():
                outcome = "stopped"
        except Exception:
            outcome = "partial"
            raise
        finally:
            try:
                store.set_meta(db, "outcome", outcome)
                store.set_meta(db, "identity_gap_samples", str(gaps))
            finally:
                db.close()
        elapsed = time.monotonic() - start
        self.emit("status", "Generating report and CSV files…")
        html = folder / "report.html"
        try:
            export_csv(str(dbpath), str(folder), "survey")
            report.build_report(str(dbpath), str(html))
        except Exception as exc:
            raise RuntimeError(f"Report generation failed; raw data retained in {folder}: {exc}") from exc
        result = {"folder": folder, "report": html, "database": dbpath,
                  "samples": count, "roams": roams, "gaps": gaps,
                  "elapsed": elapsed}
        self.emit("result", result)
        self.emit("status", "Survey complete" if not gaps else
                  "Survey complete — identity gaps; roaming count is incomplete.")
        return result


class DesktopWorker:
    """One owner of collector/helper/DB; UI consumes messages via a queue."""
    def __init__(self, backend_factory, emit):
        import queue
        self.factory, self.emit = backend_factory, emit
        self.commands = queue.Queue()
        self.stop = threading.Event()
        self.closing = threading.Event()
        self.busy = threading.Event()
        self.thread = threading.Thread(target=self._work, name="roamscope-worker")

    def start(self):
        self.thread.start()

    def start_survey(self, config):
        if self.busy.is_set() or self.closing.is_set():
            return False
        self.busy.set()
        self.stop.clear()
        self.commands.put(config)
        return True

    def stop_survey(self):
        self.stop.set()

    def close(self):
        self.closing.set()
        self.stop.set()
        self.commands.put(None)

    def _work(self):
        import queue
        backend = closer = None
        try:
            backend, closer = self.factory()
            while not self.closing.is_set():
                try:
                    config = self.commands.get(timeout=2)
                except queue.Empty:
                    sample, _ = sample_backend(backend)
                    self.emit("telemetry", sample)
                    continue
                if config is None or self.closing.is_set():
                    break
                try:
                    SurveyRunner(backend, self.emit).run(config, self.stop)
                except Exception as exc:
                    self.emit("error", str(exc))
                finally:
                    self.busy.clear()
                    self.emit("idle", None)
        except Exception as exc:
            self.emit("error", str(exc))
        finally:
            try:
                if closer:
                    closer()
            finally:
                self.emit("closed", None)


def desktop_backend():
    name = collectors.resolve_backend_name("auto")
    if name == "macos":
        from .mac_helper import ManagedMacHelper
        helper = ManagedMacHelper()
        helper.start()
        return collectors.Backend("macos", helper.collect, helper.scan,
                                  "Managed CoreWLAN helper"), helper.close
    if name == "windows":
        return collectors.get_backend("windows"), None
    raise RuntimeError("Standalone desktop builds currently target Windows and macOS.")
