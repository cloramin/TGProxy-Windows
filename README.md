<p align="center"><img src="assets/icon.png" width="76" alt="TGProxy"></p>

<h1 align="center">Telegram Proxy Finder</h1>

<p align="center"><strong>TGProxy · Windows x64</strong> · NiMAR </p>

## Nimku tools for Windows

To try these additions before release, build from source. Features are inspired by
[Nimku Proxy](https://github.com/Nimku/Mtproxy-finder-app).

Select a row and click **Open in Telegram** to hand the link to Telegram Desktop.
Use **★ Tools / QR** to save selected rows, test favorites, share a QR image,
read a QR from a local image, or export only MTProto successes in latency order.
Optional checks run every 15 minutes while the window is open and idle.
Failures trigger a tray notification. Closing the program stops checks.

Under **Scan**, choose Quick (300), Balanced (1,000), Full (15,000, up to
60 minutes), or Custom to keep the main controls. Auto uses the Qt network
medium when available, falling back to 24 workers. Wi-Fi uses 32 workers
and LTE uses 10. The two editable default lists are SoliSpirit Mega and
[t.me/s/NimkuProxy](https://t.me/s/NimkuProxy). Use direct public HTTPS
links on port 443, up to 2 MB per list. Removing a list stops new downloads
from it. Previously cached links may still be tested.

**History** retains the last 50 scans and reports verified links divided by
completed checks per source. TCP-only checks cannot verify MTProto.
**Appearance** changes colors, type size and corner radius. Save settings to
apply changes. Favorites and source URLs are stored unencrypted in
`data/tools.json`. QR codes contain the full proxy secret.

[![Build](https://github.com/cloramin/TGProxy-Windows/actions/workflows/windows.yml/badge.svg)](https://github.com/cloramin/TGProxy-Windows/actions/workflows/windows.yml)
[![Release](https://img.shields.io/github/v/release/cloramin/TGProxy-Windows)](https://github.com/cloramin/TGProxy-Windows/releases/latest)
[![MIT](https://img.shields.io/badge/license-MIT-247560)](LICENSE)

[فارسی](README.fa.md) · [TGProxy for Android](https://github.com/cloramin/TGProxy-Android) · [Changelog](CHANGELOG.md)

Find public Telegram MTProxy links and compare response times on your connection. No Telegram account is required.

[![Download TGProxy for Windows](assets/download-windows.svg)](https://github.com/cloramin/TGProxy-Windows/releases/latest/download/TGProxy.exe)

[SHA-256](https://github.com/cloramin/TGProxy-Windows/releases/latest/download/SHA256SUMS.txt) · [All releases](https://github.com/cloramin/TGProxy-Windows/releases)

Save the portable EXE in a writable folder. It opens in English on first use and remembers your language selection. Choose **فارسی** to switch to Persian.

![TGProxy on Windows](docs/screenshot-en.png)


## Start in seconds

1. Click the **Download for Windows** button above to download `TGProxy.exe`.
2. Put the EXE in a writable folder and double-click it. **Python is not required
   for the Windows executable.**
3. Click **Find & test**. Quick mode downloads the built-in sources concurrently
   and shows results as each check finishes.
4. Select one or more rows, then click the **copy icon**. Double-click any row to
   copy that single proxy link. Open the copied link in Telegram to connect.

This source tree also includes a GitHub Actions workflow that builds a Windows
executable and uploads it as a workflow artifact. It does not publish a release
automatically.

## What it does

- **Bilingual interface:** switch instantly between English and Persian, with
  native right-to-left text handling and a saved language preference.
- **Progressive discovery:** fetch public lists in parallel; optionally
  search for additional GitHub repositories in Extended mode.
- **Two independent measurements:** TCP Ping and Real delay, in separate columns.
- **Single or batch tests:** select one row or use Ctrl/Shift to select several;
  test the selection, retest all rows, or paste your own MTProxy links.
- **Resizable columns:** drag a column boundary to widen it. Column proportions are saved and automatically fitted to the window, with subtle separators.
- **Sorting and filtering:** sort TCP or real delay ascending/descending, server,
  source or last-check time. Filter by server/source text and by test status.
  **Test** beside the sort menu retests only the currently visible rows, in that order.
  The default sort is lowest TCP ping.
- **Successful filter:** shows only rows with an **MTProto response**, not merely
  an open TCP port. Choose **Lowest real delay** to rank those responses by latency.
- **Whole-row selection:** clicking any cell selects its row. Ctrl/Shift select
  multiple rows. Copy and trash icons appear beside the selection count. Copying
  or confirming deletion clears the selection and hides these icons. Press **Esc**
  to dismiss a selection without copying or deleting anything.
- **Controlled deletion:** delete selected rows after confirmation, or use
  **Remove failed** to remove all completed TCP/protocol failures. That action
  also asks for confirmation and preserves successful, TCP-only and unfinished rows.
- **Clipboard actions:** double-click to copy one link, Ctrl+C to copy the
  selection, or copy the fastest 20 distinct endpoints / all passing results.
  Scans never change the clipboard automatically.
- **Simple exports:** passing links and detailed JSON are saved in the data directory.
- **Clear results:** asks for confirmation before emptying the current table and
  result exports. Cancel is the default; source cache and settings are retained.
  This button is disabled while a scan is running.
- **Bounded runs:** Quick mode stops after 45 seconds; Extended mode after
  120 seconds. Stop terminates the scanner process and keeps completed results.

## TCP Ping versus Real delay

| Measurement | What is measured | What a passing result means |
| --- | --- | --- |
| **TCP Ping** | Median duration of two successful TCP connections to the proxy | The endpoint's port accepted both connections |
| **Real delay** | TCP connection + MTProxy transport handshake + `req_pq_multi` / nonce-matching `resPQ` response on Telegram DC 2 | A compatible MTProto relay response was received through that proxy |

Choose **TCP Ping**, **Real delay**, or **Both** before starting a test. **Both** is the default, with a 4-second connection timeout. Real delay supports ordinary hexadecimal
secrets, `dd` secure transport and `ee` FakeTLS secrets. Each secret is checked
individually for real delay; a good secret does not validate other secrets on the
same server.

Real delay includes connection setup. It is **not** ICMP ping, bandwidth, an
authenticated Telegram API call, message-delivery latency, or proof that the
operator is trustworthy. The unauthenticated `resPQ` check does not authenticate
Telegram's identity. It tests DC 2, so it may differ from the connection used by
your account or by another Telegram data center.

Failed or interrupted tests show no invented delay. Hover over the real-delay
cell for the latest check time and error code. Explicitly selected links can be
copied regardless of their current test status; top/all-pass exports
exclude failed or pending checks.

Four-digit delays keep their measured value. On timeout, TCP and MTProto each get one retry after 250 ms with a 10-second timeout. Repeated timeouts are marked **Uncertain**, excluded from failure notifications and preserved by **Remove failed**. A confirmed MTProto response still takes priority. The overall scan deadline still applies.

## Discovery and limits

Built-in public sources:

- [SoliSpirit/mtproto](https://github.com/SoliSpirit/mtproto)
- [0xRadikal/Free-Telegram-Proxy](https://github.com/0xRadikal/Free-Telegram-Proxy)
- [tgmtproxy/telegram-mtproto-proxy-list](https://github.com/tgmtproxy/telegram-mtproto-proxy-list)
- [Therealwh/MTPproxyLIST](https://github.com/Therealwh/MTPproxyLIST)
- [suryadev-sm/free-mtproto-proxy-list](https://github.com/suryadev-sm/free-mtproto-proxy-list)
- [leshchenko1979/tgproxy](https://github.com/leshchenko1979/tgproxy)

The app reads text files; it does not run code from those repositories. Repository
stars and public availability are not endorsements. Discovery is bounded by
source/file limits, the selected link limit, GitHub rate limits and the run's
time budget. It is **not an exhaustive GitHub search**.

Cached links are retested while fresh sources load. Availability and latency can
change at any time. The download log shows source failures and cache use.
`GITHUB_TOKEN` is optional and only sent to the GitHub API; it is never written
into settings or included in exports.

## Files and privacy

The portable app creates a `data/` directory next to the EXE:

| File | Contents |
| --- | --- |
| `settings.json` | Language and column widths |
| `cache.json` | Public links for a later retest |
| `results.txt` | Currently passing links, one per line |
| `results.json` | Passing links, source, timings and test metadata |

Exports are replaced after each completed/stopped run and emptied by **Clear
results**. Deleting rows updates the exports too. **Remove failed** applies to
all results, including rows hidden by a filter. Deletion is disabled during a
scan and does not remove links from the source cache; a future discovery can
find them again. The cache is not treated as a list of working proxies. Temporary
worker files are removed after a run. For a custom data location, set
`PROXYFINDER_DATA_DIR` before launch.

There is no telemetry or account sign-in. Network requests go to GitHub, Telegram, configured public HTTPS lists and to the selected proxy endpoints. Local, private and other non-public
IP targets are excluded. Proxy links may contain private credentials if you
paste your own links; keep `data/` out of your repository. It is already ignored
by `.gitignore`.

## Run from source

Use Windows x64 and Python 3.10 or newer (the provided build was tested with
Python 3.11). From the repository root in PowerShell:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python run.py
```

No system-wide package installation is needed. The source app writes its local
state to the repository's ignored `data/` directory.

## Build the Windows EXE

```powershell
python -m pip install -r requirements-build.txt
.\scripts\build.ps1 -Mode onedir
.\scripts\build.ps1 -Mode onefile
```

The standalone output is `dist/TGProxy.exe`. The one-folder build
is useful for debugging; distribute its whole directory together. The
single-file build extracts its runtime temporarily, so its first start can be
slower. Builds are not digitally signed by this project.

To prepare a GitHub release, push **the source tree**, then attach the EXE under
**Releases → Draft a new release**. Do not commit the executable, downloaded
runtime, build output, or `data/`. The workflow artifact is also suitable for
attaching to a release.

## Tests

```powershell
$env:PYTHONPATH = 'src'
python -m unittest discover -s tests -p 'test_*.py'
python tests/ui_checks.py
```

The offline tests cover parser validation, public-address restrictions, TCP
retries, FakeTLS HMAC and response-nonce checks, separate secret testing,
progressive results, deadlines, bilingual layout, whole-row selection, selection
preservation after sorting, status filtering, column resizing, clipboard actions,
deletion confirmation and clearing results. Live availability is intentionally not
a CI requirement.

## Repository layout

```text
assets/                 Application and action icons
docs/                   Screenshots
scripts/build.ps1       Reproducible Windows build entry point
src/proxyfinder/        Interface, discovery, measurements and portable paths
src/mtproxy_checker/    Pinned upstream MTProxy protocol implementation
tests/                  Offline core and desktop regression tests
third_party/            Dependency license notices
run.py                  Source / frozen-process entry point
```

## Troubleshooting

- **No sources received:** check access to `raw.githubusercontent.com` and
  `api.github.com`, then inspect **Download log**.
- **TCP works, real delay fails:** the port may be open while the secret, relay
  route, FakeTLS negotiation or DC 2 path fails. Increase the timeout to 4–6
  seconds and retest that row.
- **Columns are too narrow:** drag their header boundaries. Other columns redistribute so the table continues to fill the window.
- **Changes do not appear:** close older running versions before launching the
  new executable.
- **Cannot save:** move the EXE to a writable folder, or configure
  `PROXYFINDER_DATA_DIR`.

## License and acknowledgments

Project code: [MIT](LICENSE). See [third-party notices](THIRD_PARTY_NOTICES.md)
for Qt/PySide6, cryptography, Python and the vendored
[MTProxy Checker](https://github.com/alimghmi/mtproxychecker).

Protocol reference: [Telegram's authorization-key handshake](https://core.telegram.org/mtproto/auth_key).
This is an independent tool, not an official Telegram application.
