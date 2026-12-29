# Validation and release gates

## Source-edition baseline and historical results

Retrieved main from GitHub, commit 9d5f39446c119b0683e0b37a4a179bd4e6719327. All 17 existing tests passed on the Linux development environment (Python 3.12.16, Matplotlib 3.10.8). These tests use simulated input/ABI structures; they do not interrogate a real Windows or Mac adapter.

Reported source-edition macOS pilot detected nine BSSID transitions aligning with nine Mist events within approximately 0–2 seconds in compared displayed timestamps. Raw captures excluded. A Windows stationary source-edition check recorded 10/10 valid associated BSSIDs in approximately 18 seconds using Native Wi-Fi; CSV/SQLite counts agreed and embedded charts were generated. Windows browser display confirmation and multi-AP roaming remained pending. Neither historical result validates the standalone application.

## Candidate test matrix

| Gate | Status |
| --- | --- |
| Original unit/regression suite | 17/17 passes before changes |
| Expanded Linux automated tests | 37/37 passes (17 original + 20 new); Linux synthetic native structures and survey samples only |
| Native Windows x64 build, package smoke | Pending GitHub Actions execution |
| Native macOS arm64 build, package smoke | Pending GitHub Actions execution |
| Native macOS x86_64 build, package smoke | Pending GitHub Actions execution |
| Clean Windows endpoint launch, stationary and multi-AP walk | Pending |
| Clean Apple Silicon endpoint launch, helper permission and multi-AP walk | Pending |
| Clean Intel endpoint launch, helper permission and multi-AP walk | Pending |
| Signing/notarization, distribution notices and owner release approval | Pending |

## Physical endpoint acceptance protocol (each architecture)

Use an authorized endpoint without Python/dev tools installed. Verify package checksum and OS security approval. Record only platform, architecture, OS version, package hash and sanitized aggregate results.

1. Launch without installing prerequisites. Confirm permissions are requested normally and helper startup/close succeeds on macOS. Denied permission must block a real survey.
2. Verify actual associated SSID and full BSSID against the endpoint OS or approved infrastructure evidence. Verify automatic adapter detection; multiple connected adapters must not introduce guessed identity.
3. Perform a short stationary survey, check sample counts, available RF telemetry, stable BSSID and zero true roams. Check all five output files.
4. On an approved same-SSID multi-AP walk, compare observed connected-BSSID transitions and displayed timestamps with infrastructure records. Record counts/offset range and valid identity coverage, not private identifiers. Try missing/denied telemetry and disconnect/reconnect.
5. Test manual stop, timed end, repeated surveys, opening report/folder, close during active survey and ordinary app exit. Confirm no orphaned managed helper.
6. Validate a clean endpoint on all three build architectures. Record failures; fix and retest. Confirm GUI rendering and file opening without dependencies.

Per-roam 802.11r negotiation and actual roaming interruption duration remain explicitly out of scope.
