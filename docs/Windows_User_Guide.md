# Windows user guide
## RoamScope 2.0 | Standalone development candidate

This guide describes the intended standalone workflow. Native builds and endpoint validation are pending. Use only an approved package; no separate Python, pip, Matplotlib or virtual environment should be required.

## 1. Select and launch
- In Settings > System > About, confirm an x64 Windows system. Windows ARM64 is not a target for this candidate.
- Obtain RoamScope-Windows-x64.zip from an approved release. Verify its SHA-256 against the release checksum; PowerShell Get-FileHash -Algorithm SHA256 can verify the ZIP.
- Extract the complete package to an approved writable location and launch RoamScope.exe. Do not run directly from a compressed folder.
- If SmartScreen or corporate controls block the app, stop and request an approved signed package. Do not disable protections or elevate solely to bypass permission failures.

## 2. Connect and authorize
- Connect to Wi-Fi; use one connected Wi-Fi adapter. The primary collector queries the Windows Native Wi-Fi API for actual connected identity.
- Follow permitted Windows Location access prompts. If needed, review Settings > Privacy & security > Location and desktop app access.
- Confirm the current SSID and full connected BSSID appear in the main window. A missing BSSID blocks a real roaming survey. The fallback cannot invent BSSID or use a nearby AP.
- If the adapter is not detected, check Wi-Fi, driver and WLAN AutoConfig status. Report the sanitized native error category.

## 3. Configure and run the survey
- Enter a descriptive, non-sensitive survey name and choose a writable output directory.
- Keep the default two-second sampling interval or configure it. Set a timed duration in seconds, or zero for unlimited. Neighbor interval zero disables periodic scans.
- Select Start Survey. For validation, first observe a stationary baseline; then run an authorized same-SSID AP-to-AP walk.
- Select Stop Survey & Generate Report or wait for the timer. Wait for pending collector requests and report rendering.
- Select Open Report or Open Output Folder.

## 4. Understand the output
- Each run creates report.html, survey-samples.csv, survey-roams.csv, survey-scans.csv, and survey.sqlite in its own folder.
- Windows converts signal quality to estimated dBm; no noise floor/SNR or channel width is supplied by the implemented backend. Tx/Rx rates are reported PHY rates, not throughput.
- Channel/frequency/band are available only with reliable evidence. Neighbor scans are optional and may be denied or unavailable.
- Explicit disconnect/reconnect are separate from observed roams. Missing association identity breaks roaming continuity. Review gap warnings before interpreting zero roams.
- Historical Windows source validation recorded 10 valid BSSID samples in a stationary check. Windows multi-AP roaming and standalone validation are still pending.

## 5. Troubleshoot
- No BSSID: confirm connectivity and Location Services; the Native Wi-Fi API may return access denied. Use only approved permission settings.
- The English netsh fallback may be unavailable on localized Windows. No data should be invented.
- If stop is delayed, wait for in-flight native/scan requests and report generation. The report may be opened directly from its output directory.
- Keep SSIDs, BSSIDs and raw captures private. Per-roam 802.11r and actual interruption duration are out of scope.
