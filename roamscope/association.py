"""Normalize association evidence; never infer identity from scans."""
import re

def valid_bssid(value):
    if not isinstance(value, str):
        return None
    parts = value.strip().lower().replace("-", ":").split(":")
    if len(parts) != 6 or any(not re.fullmatch(r"[0-9a-f]{1,2}", p) for p in parts):
        return None
    mac = bytes(int(p, 16) for p in parts)
    if mac == bytes(6) or mac == b"\xff"*6 or mac[0] & 1:
        return None
    return ":".join(f"{p:02x}" for p in mac)

def state(sample):
    if not sample:
        return "unknown"
    if sample.get("association_state") == "disconnected":
        return "disconnected"
    if sample.get("association_state") == "unknown":
        return "unknown"
    if valid_bssid(sample.get("bssid")) and sample.get("ssid"):
        return "connected"
    return "unknown"

def normalize(sample, platform, ts):
    result = dict(sample or {})
    result.setdefault("ts_epoch", ts)
    result.setdefault("platform", platform)
    result["bssid"] = valid_bssid(result.get("bssid"))
    result["association_state"] = state(result)
    if result["association_state"] == "disconnected":
        result["bssid"] = result["ssid"] = None
    return result
