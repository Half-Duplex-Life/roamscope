# Troubleshooting

## The app will not launch
Check the package architecture and checksum. A draft build is not equivalent to a trusted signed/notarized release. Do not bypass Gatekeeper, SmartScreen or organizational security policy. Contact the owner for an approved signed package. Report OS version, architecture, and sanitized error.

## Missing associated BSSID / SSID
A survey must have valid association identity. Verify Wi-Fi is connected, only one Wi-Fi adapter is connected, and the OS allows Wi-Fi/location access. No client MAC, scanned AP, channel or strongest signal may substitute for the connected BSSID.

macOS: open the RoamScope Wi-Fi Access helper window. Select Request Location Access when available. Review System Settings > Privacy & Security > Location Services. Keep the helper running during the survey; if it stopped, close and relaunch RoamScope. A changed build/signature may require renewed permission.

Windows: review Settings > Privacy & security > Location, including desktop app access if offered; verify WLAN AutoConfig and Wi-Fi adapter status. A native current-connection error 5 can mean Location access was denied. RoamScope will try the existing safe netsh fallback where appropriate. Localized fallback output may be unavailable. Do not use administrator elevation to evade consent.

## Missing RF metrics
Not every radio exposes every metric. Windows RSSI is estimated; noise, SNR and width are unavailable. macOS Rx PHY rate is unavailable. Frequency is unavailable without reliable band/channel evidence. A missing reading is not zero. Neighbor cache/scan entries may be empty or stale.

## Stop or close takes time
The GUI remains responsive while a pending collector query/scan and report generation finish. Windows command timeouts may delay finalization by several seconds. Do not force-quit unless necessary. A unique output directory preserves raw SQLite data written so far; report generation can be retried with the source CLI if required.

## Report doesn't open
Check the output directory is writable and report.html exists. Open it from your browser or use Open Output Folder. CSV and SQLite files remain local. Report failures do not imply no radio events.

## Roams are missing
Check association coverage, sample cadence, recorded identity gaps, interface changes, and that both APs use the same SSID. Two-second polling can miss short transitions. Compare displayed timestamps with infrastructure time sources. Reason tags are heuristics, not proof of 802.11r or actual interruption duration.
