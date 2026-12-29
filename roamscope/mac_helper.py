"""Manage the signed CoreWLAN application via LaunchServices and a per-run bridge."""
import json
import os
from pathlib import Path
import plistlib
import secrets
import socket
import subprocess
import sys
import urllib.request

from .association import valid_bssid
from .util import channel_to_freq_mhz

BUNDLE_ID = "org.roamscope.wifihelper.localtest"
HELPER_NAME = "RoamScopeWiFiHelper.app"


def helper_path(executable=None, source_root=None, frozen=None):
    """A packaged helper lives in Contents/Helpers, not the working directory."""
    frozen = getattr(sys, "frozen", False) if frozen is None else frozen
    if frozen:
        exe = Path(executable or sys.executable).resolve()
        app = exe.parent.parent / "Helpers" / HELPER_NAME
    else:
        root = Path(source_root or Path(__file__).resolve().parents[1])
        app = root / "RoamScopeHelper" / HELPER_NAME
    return app


def verify_helper(app):
    with (app / "Contents" / "Info.plist").open("rb") as f:
        meta = plistlib.load(f)
    if meta.get("CFBundleIdentifier") != BUNDLE_ID or meta.get("CFBundleExecutable") != "RoamScopeWiFiHelper":
        raise RuntimeError("Unexpected CoreWLAN helper application identity.")
    if not (app / "Contents" / "MacOS" / "RoamScopeWiFiHelper").is_file():
        raise RuntimeError("Compiled CoreWLAN helper is missing.")
    subprocess.run(["/usr/bin/codesign", "--verify", "--strict", str(app)],
                   check=True, capture_output=True, timeout=10)


def parse_payload(data):
    """Only verified, explicit associated identity; nulls for unsupported fields."""
    if not isinstance(data, dict):
        raise ValueError("Invalid helper response")
    result = {"platform": "macos", "interface": data.get("interface") or None,
              "ssid": data.get("ssid") or None, "bssid": valid_bssid(data.get("bssid")),
              "diagnostic": data.get("diagnostic") or "CoreWLAN helper",
              "association_state": data.get("association_state", "unknown"),
              "rssi_source": "reported dBm", "phy": data.get("phy") or None}
    if result["association_state"] == "disconnected":
        result["ssid"] = result["bssid"] = None
    for key in ("rssi", "noise", "tx_mbps", "channel", "width_mhz"):
        value = data.get(key)
        result[key] = value if isinstance(value, (int, float)) and value != 0 else None
    band = data.get("band")
    result["freq_mhz"] = (channel_to_freq_mhz(result["channel"], band)
                          if band in ("2.4", "5", "6") and result["channel"] else None)
    return result


class ManagedMacHelper:
    def __init__(self, app=None):
        self.app = Path(app or helper_path())
        self.token = None
        self.port = None
        self.opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))

    def start(self):
        verify_helper(self.app)
        with socket.socket() as sock:
            sock.bind(("127.0.0.1", 0))
            self.port = sock.getsockname()[1]
        self.token = secrets.token_urlsafe(32)
        # LaunchServices preserves the .app identity for Location authorization.
        subprocess.run(["/usr/bin/open", "-n", "-a", str(self.app), "--args",
                        "--port", str(self.port), "--token", self.token,
                        "--parent", str(os.getpid())], check=True, timeout=12,
                       capture_output=True)

    def _request(self, route):
        if not self.token:
            raise RuntimeError("CoreWLAN helper has not started")
        req = urllib.request.Request(f"http://127.0.0.1:{self.port}/{route}",
                                     headers={"Authorization": "Bearer " + self.token})
        with self.opener.open(req, timeout=2) as response:
            data = json.loads(response.read(262144))
        if data.get("bundle_id") != BUNDLE_ID:
            raise RuntimeError("Unexpected helper identity")
        return data

    def collect(self):
        import time
        try:
            sample = parse_payload(self._request("sample"))
        except (OSError, ValueError, RuntimeError):
            sample = {"association_state": "unknown",
                      "diagnostic": "Waiting for CoreWLAN helper. Open its window and grant Location access if prompted."}
        sample["ts_epoch"] = time.time()
        return sample, None

    def scan(self):
        try:
            data = self._request("scan")
            result = []
            for row in data.get("neighbors", []):
                bssid = valid_bssid(row.get("bssid"))
                channel = row.get("channel") or None
                band = row.get("band")
                if bssid:
                    result.append({"ssid": row.get("ssid") or None, "bssid": bssid,
                                   "rssi": row.get("rssi"), "channel": channel,
                                   "freq_mhz": channel_to_freq_mhz(channel, band) if band in ("2.4", "5", "6") else None})
            return result
        except (OSError, ValueError, RuntimeError, TypeError, AttributeError):
            return []

    def close(self):
        if self.token:
            try:
                self._request("shutdown")
            except (OSError, ValueError, RuntimeError):
                pass  # Parent-PID watchdog also exits the owned helper.
            finally:
                self.token = None
