# RoamScope | Endpoint Wi-Fi roaming and RF diagnostics

## Purpose

RoamScope is a free, open-source endpoint diagnostic project. The standalone v2 development candidate is designed to bundle its runtime and reporting dependencies, so an onsite technician can start from a desktop window rather than a Python environment. It is not yet a validated public v2 release.

Use it to observe actual connected AP transitions while moving through coverage areas. Compare the endpoint's observations with infrastructure events using the same time zone and matching timestamps. Endpoint polling cannot determine every frame exchange or the true service interruption.

## Technician procedure

1. Select the appropriate prebuilt package from an approved release; verify its checksum.
2. Extract and launch the executable or application bundle. No separate runtime installation is intended.
3. Join the network; grant legitimate OS Location access when allowed. Confirm the live SSID and BSSID before starting.
4. Enter name, interval, duration, optional neighbor interval and output directory.
5. Start a stationary baseline, then a separate authorized multi-AP walk. Stop each survey or use a timer.
6. Open the HTML and compare observed transitions, valid identity coverage and available signal measurements. Keep raw files local.

## Interpretation

- A roam = an observed change in connected BSSID between successive known samples on the same SSID/interface.
- Unknown associations break continuity. Explicit disconnect/reconnect are separate association events.
- Windows dBm is estimated from signal quality. macOS RSSI and noise are OS-reported; SNR is derived. Frequency is available when band/channel evidence is sufficient.
- The same-SSID neighbor information provides context, not proof of why a client roamed. macOS cache results may be stale.
- No 802.11r negotiation or exact roaming interruption measurement is claimed.

## Evidence and escalation

Historical macOS source-edition pilot: nine BSSID transitions aligned with nine Mist events within approximately 0–2 seconds. Historical Windows stationary source-edition check: 10/10 valid BSSIDs; the AP-to-AP walk remains pending. Neither establishes standalone validation. See [VALIDATION.md](VALIDATION.md).

When BSSID is unavailable, check OS Wi-Fi and Location permissions and use one connected Wi-Fi adapter. Do not use neighbor scans or client MACs as a replacement BSSID. Record the OS build and sanitized failure category, not SSID, BSSID, client MAC or site name. See [troubleshooting](docs/TROUBLESHOOTING.md).
