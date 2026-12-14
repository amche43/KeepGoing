# KeepGoing 2.0 RC2 verification

On 2026-12-14 both Windows launch languages passed executable startup checks. Desktop window and dialog icons were checked. Each language completed 100 simulated concurrent runs without duplicate sends. Five local chat fixtures and multi-tab locking passed in both languages.

From the project root run these commands. Repeat with --zh. Browser fixtures require playwright-core and a compatible installed browser.

    python -B tests/test_language.py --en
    python -B tests/test_layout.py --en
    python -B tests/test_concurrency.py --en
    node tests/test-sites.cjs --en
    node tests/test-tabs.cjs --en

Live account testing and a 24-hour soak remain pending. See the installer lifecycle results below. [Chinese record and earlier results](RC-CHECKS.md)
Disk failure and stale versus current recovery checks passed in both languages. Run python -B tests/test_recovery.py --en and repeat with --zh.
Run python -B tests/test_instance.py --exe for eight concurrent contenders, crash recovery, profile isolation and bilingual restore requests. Omit --exe for source only.
Run python -B tests/test_offline.py --en and repeat with --zh. Scheduled starts, follow-ups and retries passed simulated heartbeat gaps, offline deadlines and manual resumption. No system network changes were made.

## Soak and installer checks

Run `python -B tests/test_soak.py --minutes 1440 --interval 60 --report soak.csv --en` with a fresh report name. Keep Windows awake. Each minute the same desktop process runs a two-turn mock job and retains completed jobs. Python working set, handles and CPU exclude Node children. A two-minute smoke test at five-second intervals completed 24 jobs and 48 mock turns, ending at 54.8 MiB and 490 handles. No 24-hour result yet.
Windows Installer administrative extraction produced 25 byte-identical files. Both language self-tests passed. The release product ID was not registered.

## Installer lifecycle

On Windows x64 Python 3.12, `python -B tests/test_msi.py --run` installs, upgrades and removes temporary per-user products with random names. Both use the RC2 binary with distinct launcher markers and MSI versions 1.99.1 and 1.99.2. Shortcut creation, launcher replacement, old product removal, downgrade rejection, cleanup and unmanaged file preservation passed. Running-app upgrades and migration from historical builds remain untested.
