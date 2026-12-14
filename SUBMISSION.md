# Devpost submission — QNX Global Hackathon

- **Hackathon:** https://qnx.devpost.com/ (BlackBerry QNX, administered by Devpost)
- **Deadline:** 15 Dec 2026, 2:00 PM ET = **Wed 16 Dec 2026, 02:00 WIB**
- **Category:** Developer Tooling & Host Tools
- **Bonus entered:** Best Codelab / Tutorial ($3,500) — codelab URL = `docs/CODELAB.md` in repo (use GitHub blob/Pages URL after push)

## Project name
QNX SchedScope

## Tagline
Catch the bugs that make a QNX system stop being real-time — before they ship.

## Description (paste into Devpost)
QNX guarantees when code runs — until a mutex without priority inheritance, a
printf inside an interrupt handler, or a missing [+script] in the IFS
buildfile quietly voids that guarantee. These bugs pass functional tests and
fail in the field.

QNX SchedScope is a host-based developer tool for QNX 8.0 projects. It
statically scans C/C++ source targeting QNX Neutrino and QNX IFS buildfiles
for twelve classic real-time pitfalls (QNX001–QNX012): priority inversion,
blocking calls in ISRs, stdio and malloc in SCHED_FIFO paths, busy-wait loops,
threads without explicit scheduling, MsgReceive without a watchdog,
CLOCK_REALTIME interval timing, InterruptAttach without InterruptUnmask, and
IFS buildfile errors (missing [+script], duplicate destinations, missing +x).
Every finding explains why it breaks determinism on QNX specifically and gives
a concrete fix. Output is human text, JSON for CI, or a self-contained HTML
report, with a 0–100 real-time hygiene score and severity-based exit codes.

Evidence of QNX use: the analyzer encodes QNX-specific semantics — the ISR
sigevent model, pulse/message passing, priority inheritance, and mkifs
buildfile syntax. Sample projects in examples/ are written against QNX 8.0
APIs (sys/neutrino.h, InterruptAttach, MsgReceive) and IFS buildfile format;
the deliberately broken example scores 23/100 with 14 findings, the clean
example scores 100/100.

## Built with
Python 3 (standard library only), QNX SDP 8.0 APIs/buildfile format as analysis target.

## Build / run instructions (QNX version, target, toolchain)
- QNX version targeted: QNX 8.0 (QNX Everywhere). Target: host tool for
  Windows/macOS/Linux analyzing QNX 8.0 software (no target hardware needed).
- Toolchain: Python 3.9+.
- Run: `PYTHONPATH=src python3 -m qnx_schedscope examples/bad_rt`
- Tests: `python3 tests/test_schedscope.py` (7 tests)

## Links to fill before submit
- Public repo URL: <push this repo to GitHub, MIT LICENSE at root>
- YouTube demo (<3 min, public): <record per DEMO-SCRIPT.md>
- Codelab URL: <repo>/blob/main/docs/CODELAB.md

## AI disclosure
Built with AI assistance (code, tests, docs); all rules verified against QNX
documentation concepts and exercised by the included test suite.
