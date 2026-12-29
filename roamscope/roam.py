"""Roam detection: a roam = BSSID change while the SSID stays the same.

Also records disconnects/reconnects, dwell time on the previous AP, the
strongest same-SSID neighbor visible at roam time, and a rough reason tag:
  sticky  - client clung to a weak AP (RSSI < -70 dBm) before roaming
  fast    - roamed again within 20 s (flapping between APs)
  normal  - everything else
"""


from .association import state, valid_bssid


class RoamTracker:
    def __init__(self):
        self.bssid = None
        self.ssid = None
        self.since = None      # epoch when we joined the current BSSID
        self.last_rssi = None
        self.interface = None
        self.previous_state = "unknown"

    def _event(self, ts, ssid, frm, to, r_before, r_after, dwell, neighbors, reason):
        best_b, best_r = None, None
        for n in neighbors or []:
            nb = n.get("bssid")
            nr = n.get("rssi")
            if not nb or nr is None or nb == to:
                continue
            if (n.get("ssid") or "") != (ssid or ""):
                continue
            if best_r is None or nr > best_r:
                best_b, best_r = nb, nr
        delta = None
        if r_before is not None and r_after is not None:
            delta = round(r_after - r_before, 1)
        return {
            "ts_epoch": ts,
            "ssid": ssid,
            "from_bssid": frm,
            "to_bssid": to,
            "rssi_before": r_before,
            "rssi_after": r_after,
            "rssi_delta": delta,
            "dwell_prev_s": round(dwell, 1) if dwell is not None else None,
            "best_neighbor_bssid": best_b,
            "best_neighbor_rssi": best_r,
            "reason": reason,
        }

    def feed(self, sample, neighbors):
        """Only consecutive known associations on the same interface/SSID roam."""
        current = state(sample)
        b = valid_bssid(sample.get("bssid")) if sample else None
        ssid = sample.get("ssid") if sample else None
        ts = sample.get("ts_epoch") if sample else None
        rssi = sample.get("rssi") if sample else None
        interface = sample.get("interface") if sample else None
        event = None
        if current == "unknown":
            self.bssid = self.ssid = self.since = self.last_rssi = self.interface = None
        elif current == "disconnected":
            if self.previous_state == "connected" and self.bssid:
                event = self._event(ts, self.ssid, self.bssid, None,
                                    self.last_rssi, None, max(0, ts - self.since),
                                    neighbors, "disconnect")
            self.bssid = self.ssid = self.since = self.last_rssi = self.interface = None
        else:
            if self.previous_state == "disconnected":
                event = self._event(ts, ssid, None, b, None, rssi, None,
                                    neighbors, "reconnect")
            elif (self.previous_state == "connected" and self.ssid == ssid
                  and self.interface == interface and self.bssid != b):
                dwell = max(0, ts - self.since)
                before = self.last_rssi
                reason = "sticky" if before is not None and before < -70 else (
                    "fast" if dwell < 20 else "normal")
                event = self._event(ts, ssid, self.bssid, b, before, rssi,
                                    dwell, neighbors, reason)
            if (self.previous_state != "connected" or self.bssid != b
                    or self.ssid != ssid or self.interface != interface):
                self.since = ts
            self.bssid, self.ssid, self.interface, self.last_rssi = b, ssid, interface, rssi
        self.previous_state = current
        return event
