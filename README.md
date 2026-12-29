# RoamScope 2.0 — Standalone Edition

Endpoint-based Wi-Fi roaming and RF diagnostics for macOS and Windows.

**Development candidate — not a published or validated v2.0.0 release.** The existing main branch and stable release remain authoritative until native builds, endpoint tests and owner approval are complete.

RoamScope records Wi-Fi association and RF data from an endpoint, detects observed BSSID transitions, and creates local reports for comparison with infrastructure telemetry. The standalone desktop edition is designed to include the Python runtime, Tk, Matplotlib and the macOS CoreWLAN helper. No separate Python, pip, Homebrew, virtual environment, Swift tools or Xcode Command Line Tools installation should be required on target endpoints.

## Features

- Automatic detection of an unambiguous connected Wi-Fi interface; live SSID, full BSSID, signal, channel and available RF telemetry.
- Named, timed or manual surveys; two-second default sampling; optional periodic neighbor collection.
- Non-blocking desktop workflow, elapsed time, sample and observed-roam counters, identity-gap diagnostics, and a one-click stop/report flow.
- Self-contained HTML graphs, samples, roaming/association events and neighbor CSV files, and a SQLite database.
- Native Windows Wi-Fi connection queries, retaining the English netsh fallback only when appropriate.
- Bundled Swift/CoreWLAN helper on macOS, launched through LaunchServices with a verified bundle identifier and legitimate Location Services permission.

## Download and launch (once approved release assets exist)

Go to [GitHub Releases](https://github.com/Half-Duplex-Life/roamscope/releases). Select the asset for the endpoint:

| Platform | Release package | Launch |
| --- | --- | --- |
| Windows x64 | RoamScope-Windows-x64.zip | Extract and open RoamScope.exe |
| macOS Apple Silicon | RoamScope-macOS-arm64.zip | Extract and open RoamScope.app |
| macOS Intel | RoamScope-macOS-x86_64.zip | Extract and open RoamScope.app |

Verify the package SHA-256 against the published checksums. These filenames are targets, not a claim that the builds are already available. For exact security and permission guidance see the [Windows user guide](docs/Windows_User_Guide.pdf) or [macOS user guide](docs/macOS_User_Guide.pdf). Do not disable security protections to run a build. Signed/notarized distribution and minimum supported OS versions are pending.

## Run a survey

1. Join an authorized Wi-Fi network. Open RoamScope.
2. On macOS, the helper opens automatically; request Location Access in its window if necessary. On Windows, allow the operating system's Wi-Fi/location prompt if permitted.
3. Verify the current SSID and BSSID appear. Start is rejected if either identity is unavailable or ambiguous.
4. Choose a survey name, sampling interval (default 2 seconds), duration (0 = unlimited), optional scan interval, and a writable output directory.
5. Select **Start Survey**. Observe the live telemetry while walking between AP coverage areas.
6. Select **Stop Survey & Generate Report**, or let the timer expire. Wait for report creation.
7. Use **Open Report** or **Open Output Folder**. Each survey gets a unique folder; existing results are not overwritten.

If identity becomes unavailable mid-survey, RoamScope keeps recording available data and identity gaps; it does not infer a roam across the gap. An explicit Windows disconnect and reconnect can be recorded separately. An absence of events during gaps does not mean no roaming occurred.

## Output files

| File | Content |
| --- | --- |
| report.html | Summary, RF charts, observed APs and association events |
| survey-samples.csv | Timestamped association/RF samples, state, source, interface and diagnostics |
| survey-roams.csv | Observed roam events and explicit disconnect/reconnect events (reason field) |
| survey-scans.csv | Periodic neighbor observations; macOS uses the CoreWLAN scan cache, age unknown |
| survey.sqlite | Raw local database including metadata and all three tables |

Outputs default to a writable RoamScope Surveys folder under your home directory. A survey's report is stored in its own subfolder. CSVs and reports can include real SSIDs, AP identifiers and RF evidence; keep them private. CSV values are raw network data; inspect responsibly before opening in a spreadsheet.

## Architecture and platform support

The Python GUI delegates collection and report generation to a single worker. Existing Python collectors, roam tracker, SQLite store and HTML/Matplotlib reporting code are reused. The Swift helper retrieves the actual connected identity through CoreWLAN; no neighbor is substituted for the connection. The Windows Native Wi-Fi API is the primary source on Windows.

See [architecture](docs/ARCHITECTURE.md), [platform matrix](docs/PLATFORM_MATRIX.md), [troubleshooting](docs/TROUBLESHOOTING.md), [knowledge article](KNOWLEDGE_ARTICLE.md) and [validation](VALIDATION.md).

- Windows signal quality is converted to approximate dBm; noise/SNR and channel width are unavailable on the implemented backend. Receive and transmit PHY rates are OS-reported, not application throughput.
- macOS reports RSSI/noise and transmit rate when CoreWLAN exposes them. SNR is derived from RSSI minus noise. Receive PHY rate is not provided by the implemented API. Unknown frequency/band/width remain unavailable.
- Neighbor data can be cached, incomplete or unavailable. Channel and band alone are not association identity.
- Two-second polling is a target; OS queries/scans may delay samples. Timestamp alignment is not interruption duration. Roam reason tags are heuristics, not proof of causality or 802.11r.

## Validation status

Historical source-edition pilot: the reported macOS walk detected **nine BSSID transitions**, matching **nine Juniper Mist roaming events within approximately 0–2 seconds** in compared timestamps. A historical Windows stationary check recorded 10/10 valid connected BSSIDs over approximately 18 seconds; no AP-to-AP roaming was exercised. Windows multi-AP roaming remains pending.

For this standalone candidate, automated synthetic tests, native build results and endpoint tests are separately tracked in [VALIDATION.md](VALIDATION.md). The historical pilots do not validate the new bundles. Per-roam 802.11r negotiation and actual roaming interruption duration remain out of scope.

## Source development and release engineering (not endpoint prerequisites)

The legacy CLI, simulation, analyzer, report rebuild, live dashboard, and Linux/Termux source backends remain in the tree. For a development environment use Python 3.12, install requirements, and run:

```sh
python -m pip install -r requirements-build.txt
python -m unittest discover -s tests -v
python roamscope.py --simulate --duration 5 --csv --no-open
```

For macOS source GUI development compile the helper with `bash RoamScopeHelper/build.sh` first. For source GUI use `python desktop.py` on Windows/macOS. CLI source usage remains available via `python roamscope.py --help`; the stable source setup guides are available at the pre-v2 commit.

The candidate [native workflow](.github/workflows/standalone.yml) is configured for Windows x64, macOS arm64 and macOS x86_64 runners. Each job runs tests, builds, checks resources, launches a packaged smoke test and produces ZIP and SHA-256 assets. Jobs do not publish a release.

## Privacy and license

The existing [MIT License](LICENSE) is retained unchanged. Copyright (c) 2026 Param Chawla. No deployment telemetry, actual enterprise captures, credentials, AP inventories or generated reports are included. Do not share sensitive captures or change OS permissions contrary to organizational policy. Public distribution requires IP/third-party notice review and owner approval.
