"""Packaged smoke: Tk construction, native helper signature/resource check, synthetic report."""
from pathlib import Path
import tempfile
import threading
import tkinter as tk
import importlib
import json
import sys

from . import collectors
from .survey import SurveyConfig, SurveyRunner


def run_smoke(marker):
    from desktop import RoamScopeWindow
    root = tk.Tk()
    root.withdraw()
    ui = RoamScopeWindow(root, start_worker=False)
    root.update_idletasks()
    ui.display({"ssid": "Synthetic smoke", "bssid": "02:00:00:00:00:01", "rssi": -55})
    root.destroy()
    if sys.platform == "darwin":
        from .mac_helper import helper_path, verify_helper
        verify_helper(helper_path())
    elif sys.platform == "win32":
        from ctypes import WinDLL
        WinDLL("wlanapi.dll")
    with tempfile.TemporaryDirectory() as tmp:
        result = SurveyRunner(collectors.get_backend("simulate")).run(
            SurveyConfig("synthetic smoke", Path(tmp), .25, .6, 30), threading.Event())
        for name in ("report.html", "survey.sqlite", "survey-samples.csv",
                     "survey-roams.csv", "survey-scans.csv"):
            assert (result["folder"] / name).stat().st_size > 0
        from .report import CHART_MIME
        assert CHART_MIME == "image/png", "Matplotlib did not bundle"
    marker.write_text(json.dumps({"status": "pass", "platform": sys.platform,
                                  "scope": "Tk, resources, simulated output; no native Wi-Fi validation"}))
    return 0
