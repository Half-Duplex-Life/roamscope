"""Synthetic desktop lifecycle, association safety and resource tests."""
import ctypes
from contextlib import closing
from pathlib import Path
import queue
import sqlite3
import tempfile
import threading
import time
import unittest
from unittest.mock import patch

from roamscope import collectors, store
from roamscope.association import valid_bssid, state
from roamscope.mac_helper import helper_path, parse_payload
from roamscope.roam import RoamTracker
from roamscope.survey import DesktopWorker, SurveyConfig, SurveyRunner
from roamscope.util import channel_to_freq_mhz, freq_to_band
from roamscope.windows_wifi import Connection, decode_connection

A = "02:00:00:00:00:01"
B = "02:00:00:00:00:02"


def connected(bssid=A, ssid="Synthetic", iface="test", ts=1):
    return {"bssid": bssid, "ssid": ssid, "interface": iface,
            "ts_epoch": ts, "rssi": -60, "noise": -90, "channel": 36,
            "freq_mhz": 5180, "rx_mbps": 200, "tx_mbps": 300}


class FakeBackend:
    name = "simulate"
    def __init__(self, seq):
        self.seq = iter(seq)
        self.last = None
        self.calls = 0
    def collect(self):
        self.calls += 1
        self.last = next(self.seq, self.last)
        sample = dict(self.last) if self.last else None
        if sample:
            sample["ts_epoch"] = time.time()
        return sample, [{"ssid": "Synthetic", "bssid": B, "rssi": -30}]
    def scan(self):
        return []


class AssociationTests(unittest.TestCase):
    def test_real_transition(self):
        t = RoamTracker()
        self.assertIsNone(t.feed(connected(), []))
        self.assertEqual(t.feed(connected(B, ts=3), [])["to_bssid"], B)

    def test_missing_bssid_no_false_roam(self):
        t = RoamTracker()
        t.feed(connected(), [])
        self.assertIsNone(t.feed(connected(None, ts=2), [{"bssid": B, "rssi": -20}]))
        self.assertIsNone(t.feed(connected(B, ts=3), []))

    def test_missing_sample_no_false_roam(self):
        t = RoamTracker()
        t.feed(connected(), [])
        self.assertIsNone(t.feed(None, []))
        self.assertIsNone(t.feed(connected(B, ts=3), []))

    def test_explicit_disconnect_reconnect(self):
        t = RoamTracker()
        t.feed(connected(), [])
        ev = t.feed({"association_state": "disconnected", "ts_epoch": 2}, [])
        self.assertEqual(ev["reason"], "disconnect")
        self.assertEqual(t.feed(connected(B, ts=4), [])["reason"], "reconnect")

    def test_switch_interface_or_network(self):
        t = RoamTracker()
        t.feed(connected(), [])
        self.assertIsNone(t.feed(connected(B, iface="other", ts=3), []))
        self.assertIsNone(t.feed(connected(A, ssid="Other", iface="other", ts=5), []))

    def test_same_bssid_new_ssid_resets_dwell(self):
        t = RoamTracker()
        t.feed(connected(), [])
        t.feed(connected(ssid="New", ts=10), [])
        self.assertEqual(t.feed(connected(B, ssid="New", ts=12), [])["dwell_prev_s"], 2)

    def test_invalid_identifiers(self):
        for bssid in ("00:00:00:00:00:00", "ff:ff:ff:ff:ff:ff", "01:00:00:00:00:01", "redacted", ""):
            self.assertIsNone(valid_bssid(bssid))
        self.assertEqual(valid_bssid("2:0:0:0:0:1"), A)

    def test_known_bssid_unknown_ssid(self):
        self.assertEqual(state(connected(ssid=None)), "unknown")


class LifecycleTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.path = Path(self.tmp.name)
    def test_preflight_blocks_neighbor_guess(self):
        with self.assertRaisesRegex(ValueError, "valid connected"):
            SurveyRunner(FakeBackend([connected(None)])).run(
                SurveyConfig("blocked", self.path, .25, .3), threading.Event())
        self.assertEqual(list(self.path.iterdir()), [])

    def test_output_files_and_recorded_gap(self):
        stop = threading.Event()
        def emit(kind, data):
            if kind == "progress" and data["samples"] == 4:
                stop.set()
        runner = SurveyRunner(FakeBackend([connected(), connected(None), connected(B), connected(A)]), emit)
        result = runner.run(SurveyConfig("gap", self.path, .25, 0), stop)
        self.assertEqual(result["samples"], 4)
        self.assertEqual(result["roams"], 1)
        self.assertEqual(result["gaps"], 1)
        for f in ("report.html", "survey.sqlite", "survey-samples.csv", "survey-roams.csv", "survey-scans.csv"):
            self.assertGreater((result["folder"] / f).stat().st_size, 0)
        with closing(sqlite3.connect(result["database"])) as db:
            self.assertEqual(db.execute("SELECT COUNT(*) FROM samples").fetchone()[0], 4)
            self.assertEqual(db.execute("SELECT COUNT(*) FROM roams").fetchone()[0], 1)
            self.assertEqual(db.execute("SELECT rx_mbps FROM samples LIMIT 1").fetchone()[0], 200)
        self.assertIn("identity", result["report"].read_text().lower())

    def test_timed_stop(self):
        stop = threading.Event()
        result = SurveyRunner(FakeBackend([connected()])).run(
            SurveyConfig("timed", self.path, .25, .60), stop)
        self.assertFalse(stop.is_set())
        self.assertGreaterEqual(result["samples"], 1)
        self.assertLessEqual(result["samples"], 3)
        self.assertGreaterEqual(result["elapsed"], .6)

    def test_unlimited_manual_stop(self):
        stop = threading.Event()
        def emit(kind, data):
            if kind == "progress" and data["samples"] == 2:
                stop.set()
        result = SurveyRunner(FakeBackend([connected(), connected(B)]), emit).run(
            SurveyConfig("manual", self.path, .25, 0), stop)
        self.assertEqual(result["samples"], 2)
        self.assertEqual(result["roams"], 1)

    def test_preflight_cancelled_no_output(self):
        stop = threading.Event()
        stop.set()
        self.assertIsNone(SurveyRunner(FakeBackend([connected()])).run(
            SurveyConfig("cancel", self.path), stop))
        self.assertFalse(list(self.path.iterdir()))

    def test_worker_shutdown_finishes_survey_and_closes_helper(self):
        notes = queue.Queue()
        closed = threading.Event()
        worker = DesktopWorker(lambda: (FakeBackend([connected()]), closed.set),
                               lambda k, v: notes.put((k, v)))
        worker.start()
        try:
            self.assertTrue(worker.start_survey(SurveyConfig("shutdown", self.path, .25)))
            self.assertFalse(worker.start_survey(SurveyConfig("duplicate", self.path)))
            while True:
                key, _ = notes.get(timeout=10)
                if key == "progress":
                    break
            worker.close()
            worker.thread.join(15)
            self.assertFalse(worker.thread.is_alive())
            self.assertTrue(closed.is_set())
            self.assertTrue(list(self.path.glob("*/report.html")))
        finally:
            worker.close()
            worker.thread.join(15)

    def test_settings_validation(self):
        for interval, duration in ((0, 0), (float("nan"), 1), (2, -1), (2, float("inf"))):
            with self.assertRaises(ValueError):
                SurveyConfig("bad", self.path, interval, duration).validate()

    def test_old_db_migration(self):
        path = self.path / "old.sqlite"
        db = sqlite3.connect(path)
        db.execute("CREATE TABLE samples(id INTEGER PRIMARY KEY, ts_epoch REAL, ts TEXT, ssid TEXT, bssid TEXT, rssi REAL, noise REAL, channel INTEGER, width_mhz INTEGER, freq_mhz INTEGER, tx_mbps REAL, phy TEXT, ping_ms REAL, platform TEXT)")
        db.commit()
        db.close()
        db = store.open_db(path)
        try:
            store.insert_sample(db, connected())
            self.assertEqual(store.fetch_samples(db)[0]["rx_mbps"], 200)
        finally:
            db.close()


class NativeCompatibilityTests(unittest.TestCase):
    def test_native_rx_and_estimate(self):
        c = Connection()
        c.state = 1
        c.association.ssid.length = 4
        c.association.ssid.data[:4] = b"Test"
        c.association.bssid[:] = bytes.fromhex(A.replace(":", ""))
        c.association.quality = 75
        c.association.rx = 400000
        self.assertEqual(decode_connection(c)["rx_mbps"], 400)
        self.assertEqual(decode_connection(c)["rssi_source"], "estimated quality")

    def test_explicit_native_disconnection(self):
        with patch("roamscope.windows_wifi.query_current", return_value=(None, "Wi-Fi interfaces disconnected.")):
            sample, _ = collectors.collect_windows()
            self.assertEqual(state(sample), "disconnected")

    def test_mac_payload_and_resource_discovery(self):
        sample = parse_payload({"association_state": "connected", "interface": "en1",
            "ssid": "Synthetic", "bssid": A, "rssi": -55, "noise": -90,
            "channel": 5, "band": "6", "width_mhz": 80, "tx_mbps": 400})
        self.assertEqual(state(sample), "connected")
        self.assertEqual(sample["freq_mhz"], 5975)
        self.assertEqual(freq_to_band(5955), "6 GHz")
        self.assertEqual(channel_to_freq_mhz(2, "6"), 5935)
        self.assertEqual(helper_path("/Applications/RoamScope.app/Contents/MacOS/RoamScope", frozen=True),
                         Path("/Applications/RoamScope.app/Contents/Helpers/RoamScopeWiFiHelper.app").resolve())
        self.assertEqual(helper_path(source_root="/source", frozen=False),
                         Path("/source/RoamScopeHelper/RoamScopeWiFiHelper.app"))
        self.assertEqual(state(parse_payload({"association_state": "unknown", "bssid": A})), "unknown")

    def test_native_band_merge_requires_channel_consistency(self):
        win = {"bssid": A, "ssid": "Synthetic", "channel": 36}
        fallback = f"Name : Wi-Fi\nState : connected\nSSID : Synthetic\nBSSID : {A}\nChannel : 44\nBand : 5 GHz"
        with patch("roamscope.windows_wifi.query_current", return_value=(win, "native")), patch.object(collectors, "run", return_value=fallback):
            sample, _ = collectors.collect_windows()
            self.assertEqual(sample["channel"], 36)
            self.assertIsNone(sample["freq_mhz"])


if __name__ == "__main__":
    unittest.main()
