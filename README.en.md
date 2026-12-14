# <img src="KeepGoing/icon48.png" width="36" alt=""> KeepGoing

[简体中文](README.md) · **English**　｜　Windows · Chrome · Edge　｜　**2.0 RC2**

KeepGoing waits for an AI reply, then sends the next instruction in your queue. You can choose alerts only, review each turn or pause before selected steps.

![Desktop app running the offline demo](screens/full-en.png)

## Try it offline

**Windows bundle** — Extract the entire archive. Run `Start-EN.cmd` and select **Offline demo**. Try pausing and switching views without signing in or using model credits. Review active tasks and exit previous versions before upgrading. Standard RC2 packages are unsigned. TEST-ONLY packages use an untrusted local certificate. Do not add it to your trust store.

**GitHub source** — Download and extract the source ZIP. The repository does not include an EXE. With Windows, Python 3.10+ and Tk installed, run the following in the project folder.

```powershell
python -m pip install -r requirements.txt
python -X utf8 desktop.py --en
```

**Language** — Select **EN** or **中文** in the desktop toolbar and restart normally. The `Start-EN.cmd` and `Start-ZH.cmd` launchers override the language for one session. Saved personal prompts retain their original wording.

## Choose how to work

| Interface | Setup |
| --- | --- |
| Windows desktop | Install Node.js 22+ and sign in to Codex CLI. Select a trusted Git folder. Start with **Observe** for a single read-only request. This uses model credits. |
| Chrome or Edge | Enable Developer mode in the browser's extensions manager. Load the unpacked **KeepGoing subfolder** and refresh an existing chat. Start with **Notify once**. |
| Paired mode | Copy the pairing code from the desktop and verify it in the extension popup. Pair again after restarting the desktop. Independent browser tasks continue when the desktop closes. |

The extension follows the browser language by default. Use **EN / 中文** in the toolbar popup to change it. Check active tasks before refreshing chat tabs. Each language has separate web follow-up preferences. ChatGPT, Claude, Gemini, DeepSeek and Grok have been tested on local fixtures. Live account verification remains pending.

## Example: verify a fix

Enter “Run the existing tests. Report failure evidence without editing files.” Open **Queue** and load **Repair example**.

1. A final **[PASS]** skips remaining repair steps and goes to the summary.
2. **[FAIL]** selects the next repair attempt. The example pauses before each repair. To allow edits, select Managed before launch and confirm the workspace.
3. Ambiguous results, exhausted attempts or additional permission requests stop the queue. Review the underlying test evidence before accepting the model's assessment.

Desktop tasks support one-time scheduling, up to five repair attempts and optional checkpoints. Browser queues run in order and support reply rules. Seven workflows cover development, bug fixes, code review, research, writing, regression testing and release review.

## Keep progress visible

![Mini window](screens/mini-en.png)　![Floating bar](screens/float-en.png)

- **Ctrl+M** toggles Mini. **Ctrl+J** toggles the floating bar. Use the circle button to collapse it into a dot. Hover to expand or right-click for the full window.
- **Ctrl+Alt+F8** triggers emergency stop. If the shortcut is unavailable, use the desktop button. This cancels local schedules and follow-ups, attempts to terminate local processes and signals paired active tabs. Offline pages may miss the command. Existing edits and submitted requests cannot be undone.
- Search notifications and history, filter by outcome and export the filtered history to CSV. Set quiet hours and retention under **Settings → Alerts and data**.

## Reliability and privacy

- Quota and context limits stop follow-ups. KeepGoing cannot read your remaining balance. Optional retries only apply to read-only CLI requests explicitly rejected for rate limiting before execution. Review uncertain results before resuming.
- One tab at a time can send follow-ups for the same chat on the same site and browser profile. Pausing keeps the lock. Separate devices, profiles and browsers are independent.
- Settings live under `%LOCALAPPDATA%\KeepGoing`. Local templates and optional checkpoints are plain text and may contain prompts, paths and session IDs. The extension reads supported chat pages. Your chosen AI service receives actual prompts. Keep credentials and pairing codes private.
- Manual update checks contact GitHub's stable release endpoint. This candidate is a source commit, separate from stable releases.

[Quick start](QUICKSTART.en.md) · [Extension guide](KeepGoing/USAGE.en.md) · [Template example](example.en.json) · [Test record](RC-CHECKS.en.md) · [Report an issue](https://github.com/amche43/KeepGoing/issues)

## Build on Windows

```powershell
python -m pip install pyinstaller
python -m PyInstaller --onefile --windowed --name KeepGoingDesktop --icon KeepGoing/KeepGoing.ico desktop.py
```

Copy the EXE from dist into the project root. Keep `en.json`, `run.cjs` and the entire `KeepGoing/` directory alongside it. See the test record for commands.

## Portable Windows package

Extract all files and run Start.cmd to use the saved language. The portable build includes the desktop runtime. Python is only needed for source installs and development. Live desktop tasks still require Node.js and Codex CLI. [Source and tests](https://github.com/amche43/KeepGoing)

After replacing the root EXE with a fresh build, run `python -X utf8 package_portable.py`. Windows PowerShell 5.1 must allow local test scripts. The script checks all launchers, extracts the archive and runs both language self-tests before writing a ZIP and SHA-256 checksum in the parent directory.

## Checkpoint write failures

If a tracked queue cannot save its checkpoint before sending, it stops without submitting that turn. Check free space and folder permissions, then review the original conversation. Reopen recovery if the checkpoint changed. This check does not cover untracked tasks.

## Opening KeepGoing twice

Updated desktop builds share one instance per Windows local settings folder. Launching again requests the existing window without changing tasks or language. Exit fully before changing launch languages or updating. Hiding to the tray keeps the app running. Windows releases the lock after a crash. Leave desktop.lock in place. Older builds, separate profiles and independent browser tasks are outside this lock.

## Sleep and offline handling

A desktop heartbeat gap of at least 60 seconds or a backward clock change pauses active non-demo jobs. If Windows reports offline when a scheduled start, follow-up or rate-limit retry is due, the desktop holds that step. Reconnect, review the conversation and resume manually. Reconnecting alone does not resend it. This check excludes manually started first turns. Windows connectivity does not guarantee service availability.

## Windows x64 installer candidate

After building and copying the EXE, use 64-bit Python 3.12 to run `python -B package_msi.py`. The unsigned MSI targets `%LOCALAPPDATA%\Programs\KeepGoing` for the current user. The Start menu shortcut uses the saved language. Load the KeepGoing subfolder manually for the browser extension. Exit earlier versions first. Separate test products built with the same script passed installation, upgrade, downgrade prevention and removal. The portable build is also available.

## Windows signing

Start with a freshly built EXE in the source root, Windows PowerShell 5.1 and x64 Python 3.12. The script signs a staged EXE, builds the ZIP and MSI, signs the MSI and hashes both final packages. The ZIP itself has no Authenticode signature. Keep private keys in the certificate provider.

- For local tests run `.\sign_windows.ps1 -TestOnly -Thumbprint <test-thumbprint>` with a self-signed CurrentUser My code signing certificate named `CN=KeepGoing RC Test Only`. This mode expects an untrusted root. Never publish these packages as a release.
- For production run `.\sign_windows.ps1 -Thumbprint <thumbprint> -TimestampUrl <HTTPS-URL>` with Windows SDK SignTool on PATH, a trusted CurrentUser My code signing certificate and the provider's RFC 3161 endpoint. The script checks the signer, trust status and timestamp. Production signing has not been exercised.
