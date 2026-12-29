# Standalone architecture — development candidate

```
Tk/ttk desktop (desktop.py)             Main/UI thread
        | command + stop event
        v
DesktopWorker / SurveyRunner            One worker thread
        |                         |
Windows Native Wi-Fi             macOS ManagedMacHelper
  ctypes wlanapi.dll               signed app via LaunchServices
  netsh fallback                   CoreWLAN + CoreLocation
        |                          loopback, per-run token
        +------------+------------+
                     v
       association normalization + RoamTracker
                     |
          SQLite (samples / roams / scans / meta)
                     |
         Matplotlib HTML report + CSV export
                     |
         per-survey folder on user filesystem
```

## Preserved components

The original CLI, Native Wi-Fi ctypes layout and query, collector registry, macOS Swift helper, analytics, report graph engine, CSV format and SQLite store remain. New sampled-state/interface/Rx/source/diagnostic fields are appended to the samples table; older DBs are migrated when opened. CSVs gain the corresponding columns. Native Windows rates come from WLAN_ASSOCIATION_ATTRIBUTES; supplementary netsh RF fields require BSSID and channel consistency. No guessed BSSID.

The tracker only compares successive known associations on the same SSID and interface. Explicit disconnect/reconnect events are saved separately; unknown state resets continuity. Report counts exclude disconnect/reconnect. Plot points and dwell summaries do not span explicit unknown samples.

## Desktop lifecycle

The worker owns collector access, DB writes, scan queries and report rendering. Tk widgets are updated only by the UI thread via a message queue. Start requests validate settings and fresh association evidence; timed and manual stop share an event. Stop waits for any in-flight native query or scan, then exports. Closing the window requests stop, awaits report completion and closes the helper. The worker refuses concurrent surveys.

## macOS helper and permissions

Use the existing bundle identifier org.roamscope.wifihelper.localtest (not a guarantee of persisted TCC permission). The packaged app includes the precompiled helper in Contents/Helpers. Source builds keep the existing legacy loopback helper for CLI users. The desktop checks the helper Info.plist identifier and executable name, verifies code-signature integrity, launches with LaunchServices, uses a per-run randomized loopback port and token, and closes the owned helper via an authenticated request. A parent-PID watchdog exits it on desktop process termination. The helper displays the normal CoreLocation authorization workflow and does not synthesize identity. It reads the connected interface rather than assuming en0; multiple connected interfaces are refused. Its neighbor snapshots come from the CoreWLAN cache and have unknown age. Native compile, LaunchServices, TCC attribution and endpoint behavior remain release gates.

## Packaging

Native PyInstaller builds on Windows x64, Apple Silicon and Intel, with a native Swift helper compiled on each Mac. Windows packages one executable; macOS packages a .app with the helper. Smoke mode builds the actual GUI, checks resources or WLAN DLL loading, and generates reports from synthetic data. It never claims to test the real radio. ZIP/checksum artifacts are not release publication. Draft builds use ad-hoc macOS signing; production signing/notarization and Windows Authenticode are separate release work.
