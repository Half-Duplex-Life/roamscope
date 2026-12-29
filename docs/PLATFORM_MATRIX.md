# Target platform matrix — not yet validated builds

| Field | Windows x64 | macOS arm64 / x86_64 |
| --- | --- | --- |
| Build runner | windows-2025 | macos-15 / macos-15-intel |
| Runtime | PyInstaller bundled | PyInstaller bundled |
| Native source | WLAN current connection API; netsh fallback | Swift CoreWLAN helper |
| SSID / connected BSSID | Reported when permission and adapter permit | Reported when permission and adapter permit |
| RSSI | Estimated dBm from Wi-Fi quality | CoreWLAN reported dBm |
| Noise / SNR | Unavailable | Noise reported / SNR derived when available |
| Channel | Reported | Reported |
| Band / frequency | Derived from explicit band/channel evidence; otherwise unavailable | Derived from explicit CoreWLAN band/channel |
| Width | Unavailable | Reported by CoreWLAN for recognized widths |
| Tx/Rx PHY rate | Reported; not throughput | Tx reported; Rx unavailable |
| Neighbors | netsh scan output; may be denied/unavailable | CoreWLAN cached scan results; age unknown |
| Explicit disconnected state | Native disconnected interface state | No association identity conservatively classified unknown, not confirmed disconnected |
| Minimum OS | Pending native and endpoint testing | Pending native and endpoint testing |
| Native build and standalone launch | Pending | Pending |
| Real standalone roaming | Pending | Pending |

Windows ARM64, Linux and Termux do not have standalone build targets in this development candidate. The prior source CLI backends remain.
