# Changelog

## 2.0.0 development candidate (unreleased)

- Added lightweight Tk desktop UI, off-thread collection, manual/timed lifecycle, automatic report and data exports.
- Kept existing Native Wi-Fi and CoreWLAN sources; added Windows Rx rate and explicit RSSI provenance, helper bundle discovery/lifecycle, automatic unambiguous interface detection and cache neighbor collection.
- Hardened roaming state machine to reject missing/ambiguous identity, separate disconnect/reconnect and avoid cross-gap/SSID/interface false roam detection.
- Added sample state, interface, Rx, signal provenance and diagnostic SQLite/CSV columns; preserved HTML/Matplotlib graphs and dependency-free SVG fallback.
- Added native three-target PyInstaller build workflow, generated icons, packaged smoke test, per-package and aggregated SHA-256 checksums.
- Replaced endpoint installation guides; retained source CLI. MIT license unchanged.

Native builds, endpoint tests, signing/notarization, and owner approval pending. Do not tag or publish until these gates are satisfied.

## 1.x stable

See the existing main branch and GitHub releases. Historical evidence: nine macOS BSSID transitions aligned with nine Mist events within approximately 0–2 seconds; Windows stationary verification only, multi-AP roaming pending.
