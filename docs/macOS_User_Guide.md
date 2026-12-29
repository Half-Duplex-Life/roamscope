# macOS user guide
## RoamScope 2.0 | Standalone development candidate

This guide describes the intended standalone workflow. Native builds and endpoint validation are pending. Use only an approved package; no separate Python, Homebrew, pip or Swift tooling should be required.

## 1. Select and launch
- In Apple menu > About This Mac, confirm Apple Silicon or Intel.
- Obtain the matching approved release ZIP: RoamScope-macOS-arm64.zip (Apple Silicon) or RoamScope-macOS-x86_64.zip (Intel).
- Verify the SHA-256 checksum against the release checksum. In Terminal, use shasum -a 256 on the ZIP if an approved verification workflow is available.
- Extract the ZIP, move RoamScope.app to an approved location and open it. Keep the bundle intact.
- If Gatekeeper or corporate policy blocks the app, stop and request an approved signed/notarized distribution. Do not disable security controls.

## 2. Connect and authorize
- Connect to the Wi-Fi network before surveying. RoamScope launches its bundled Swift Wi-Fi Access helper automatically.
- In the helper window, select Request Location Access as needed. Follow the macOS prompt and Privacy & Security > Location Services only if authorized.
- Confirm the main window displays the current SSID and a complete connected BSSID. Missing identity blocks real surveys. If multiple interfaces are connected, choose a single Wi-Fi connection.
- Leave the helper open. If it stops, close and reopen RoamScope; the managed helper is expected to terminate when the desktop closes.

## 3. Configure and run the survey
- Enter a descriptive, non-sensitive survey name and an approved writable output directory.
- Use the default two-second sample interval or choose another interval. Set duration in seconds; zero runs until you stop it. Set neighbor interval to zero to disable cache snapshots, or use the default 30 seconds.
- Select Start Survey. Walk between AP coverage areas on the same SSID; watch live signal, BSSID, sample count, observed roams and gaps.
- Select Stop Survey & Generate Report or wait for the timer. Wait for the report to finish, then select Open Report or Open Output Folder.

## 4. Understand the output
- Every run creates its own folder: report.html, survey-samples.csv, survey-roams.csv, survey-scans.csv, survey.sqlite.
- RSSI/noise are reported by CoreWLAN when available; SNR is derived. Tx rate is OS-reported; Rx rate unavailable. Band/frequency/width may be missing.
- Neighbor observations are from the CoreWLAN scan cache; do not infer real-time neighbor availability from them.
- A BSSID change across missing identity is not counted as a roam. Zero observed roams during gaps does not establish zero actual roaming.
- Keep the raw reports, SSID and BSSID data private. Historical macOS source pilot observed nine transitions matching nine Mist events within roughly 0-2 seconds; standalone endpoint verification is still pending.

## 5. Troubleshoot
- No BSSID: check Wi-Fi, single-interface selection and Location Services for the helper. Stop if not authorized.
- If a report is incomplete, inspect identity-gap warnings and compare the same time window with infrastructure telemetry. No per-roam 802.11r or exact interruption duration is measured.
- If stop is delayed, wait for pending collection and report generation. Do not force-quit unless necessary.
- For more detail use the repository troubleshooting and platform matrix files; submit only sanitized issues.
