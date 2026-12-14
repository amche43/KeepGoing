# KeepGoing 2.0 RC2 verification

On 2026-12-14 both Windows launch languages passed executable startup checks. Desktop window and dialog icons were checked. Each language completed 100 simulated concurrent runs without duplicate sends. Five local chat fixtures and multi-tab locking passed in both languages.

From the project root run these commands. Repeat with --zh. Browser fixtures require playwright-core and a compatible installed browser.

    python -B test_language.py --en
    python -B test_layout.py --en
    python -B test_concurrency.py --en
    node test-sites.cjs --en
    node test-tabs.cjs --en

Live account testing, a 24-hour soak and installer verification remain pending. [Chinese record and earlier results](RC-CHECKS.md)
Disk failure and stale versus current recovery checks passed in both languages. Run python -B test_recovery.py --en and repeat with --zh.
Run python -B test_instance.py --exe for eight concurrent contenders, crash recovery, profile isolation and bilingual restore requests. Omit --exe for source only.
Run python -B test_offline.py --en and repeat with --zh. Scheduled starts, follow-ups and retries passed simulated heartbeat gaps, offline deadlines and manual resumption. No system network changes were made.
