# QNX SchedScope

**Catch the bugs that make a QNX system stop being real-time — before they ship.**

QNX SchedScope is a host-based developer tool for **QNX 8.0 (QNX Everywhere)**
projects. It statically scans C/C++ source targeting QNX Neutrino and QNX IFS
buildfiles (`.build`) for twelve classic real-time pitfalls, explains *why*
each one breaks determinism on QNX specifically, and gives a concrete fix.
Zero dependencies (Python 3.9+ standard library), runs on Linux/macOS/Windows,
and drops into CI with JSON output and severity-based exit codes.

## Why

QNX guarantees *when* code runs — until a mutex without priority inheritance,
a `printf` inside an ISR, or a missing `[+script]` in the IFS buildfile quietly
voids that guarantee. These bugs pass functional tests and fail in the field:
a robot arm jitters, a medical monitor misses a deadline, a vehicle ECU hangs
on boot. SchedScope turns hard-won QNX review knowledge into an automated gate.

## Rules

| Rule | Severity | Pitfall |
|---|---|---|
| QNX001 | error | Mutex without `PTHREAD_PRIO_INHERIT` (priority inversion) |
| QNX002 | error | Blocking call inside an interrupt handler |
| QNX003 | warning | stdio in a `SCHED_FIFO` realtime path |
| QNX004 | warning | `malloc`/`free` after realtime threads start |
| QNX005 | warning | Busy-wait loop starving lower-priority threads |
| QNX006 | warning | `pthread_create` without explicit sched policy/priority |
| QNX007 | info | `MsgReceive` with no watchdog timeout |
| QNX008 | error | IFS startup script missing `[+script]` |
| QNX009 | error | Duplicate destination in IFS buildfile |
| QNX010 | warning | IFS executable entry without `+x` |
| QNX011 | warning | `CLOCK_REALTIME` for interval timing |
| QNX012 | warning | `InterruptAttach` without `InterruptUnmask` |

## Quick start

```bash
git clone <this-repo> && cd qnx-schedscope
PYTHONPATH=src python3 -m qnx_schedscope examples/bad_rt    # 14 findings, score 23/100, exit 1
PYTHONPATH=src python3 -m qnx_schedscope examples/good_rt   # clean, score 100/100, exit 0
PYTHONPATH=src python3 -m qnx_schedscope path/to/project --format json
PYTHONPATH=src python3 -m qnx_schedscope path/to/project --format html -o report.html
PYTHONPATH=src python3 -m qnx_schedscope path/to/project --fail-on warning   # stricter CI gate
```

Or install: `pip install .` then run `qnx-schedscope <path>`.

## QNX 8.0 targeting / evidence of QNX use

- **Category:** Developer Tooling & Host Tools (host-based tool that analyzes
  software targeting QNX 8.0, per the hackathon rules).
- **Target:** QNX SDP 8.0 / QNX Everywhere projects; analyzed artifacts are
  QNX Neutrino C code (`sys/neutrino.h`, `InterruptAttach`, `MsgReceive`,
  `SCHED_FIFO`, priority inheritance) and QNX IFS buildfiles consumed by
  `mkifs` (`[+script]`, `[perms=+x]`, `.bootstrap`).
- **Toolchain:** Python 3.9+ on the host; no target hardware required.
  The sample projects in `examples/` are written against QNX 8.0 APIs and
  buildfile syntax and are the demo inputs.
- Every rule encodes QNX-specific semantics (pulse/message passing, ISR event
  model, IFS image layout) — this is not a generic C linter with QNX in the name.

## Tests

```bash
python3 tests/test_schedscope.py   # 7 tests, no pytest required
```

## Roadmap

- Parse `common.mk` / recursive makefiles for wrong `CPU`/`VARIANT` combos
- ELF inspection of QNX binaries (interpreter, `PT_GNU_STACK`, stripped symbols)
- SARIF output for GitHub code scanning; VS Code extension

## License

MIT — see `LICENSE`.
