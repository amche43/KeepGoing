# Build and sign KeepGoing

[Home](../README.en.md) · [简体中文](BUILD.md) · [Tests](RC-CHECKS.en.md)

Run commands from the repository root.

## Build on Windows

```powershell
python -m pip install pyinstaller
python -m PyInstaller --onefile --windowed --name KeepGoingDesktop --icon KeepGoing/KeepGoing.ico desktop.py
```

Copy the EXE from dist into the project root. Keep `en.json`, `run.cjs` and the entire `KeepGoing/` directory alongside it. See the test record for commands.

## Portable Windows package

Extract all files and run Start.cmd to use the saved language. The portable build includes the desktop runtime. Python is only needed for source installs and development. Live desktop tasks still require Node.js and Codex CLI. [Source and tests](https://github.com/amche43/KeepGoing)

After replacing the root EXE with a fresh build, run `python -X utf8 tools/package_portable.py`. Windows PowerShell 5.1 must allow local test scripts. The script checks all launchers, extracts the archive and runs both language self-tests before writing a ZIP and SHA-256 checksum in the parent directory.

## Windows x64 installer candidate

After building and copying the EXE, use 64-bit Python 3.12 to run `python -B tools/package_msi.py`. The unsigned MSI targets `%LOCALAPPDATA%\Programs\KeepGoing` for the current user. The Start menu shortcut uses the saved language. Load the KeepGoing subfolder manually for the browser extension. Exit earlier versions first. Separate test products built with the same script passed installation, upgrade, downgrade prevention and removal. The portable build is also available.

## Windows signing

Start with a freshly built EXE in the source root, Windows PowerShell 5.1 and x64 Python 3.12. The script signs a staged EXE, builds the ZIP and MSI, signs the MSI and hashes both final packages. The ZIP itself has no Authenticode signature. Keep private keys in the certificate provider.

- For local tests run `.\tools\sign_windows.ps1 -TestOnly -Thumbprint <test-thumbprint>` with a self-signed CurrentUser My code signing certificate named `CN=KeepGoing RC Test Only`. This mode expects an untrusted root. Never publish these packages as a release.
- For production run `.\tools\sign_windows.ps1 -Thumbprint <thumbprint> -TimestampUrl <HTTPS-URL>` with Windows SDK SignTool on PATH, a trusted CurrentUser My code signing certificate and the provider's RFC 3161 endpoint. The script checks the signer, trust status and timestamp. Production signing has not been exercised.
