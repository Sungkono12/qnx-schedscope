# Codelab: Make your QNX 8.0 project real-time-safe in 10 minutes

*Tutorial entry for the QNX Global Hackathon "Best Codelab / Tutorial" bonus.
Host this file (e.g. GitHub Pages / repo blob URL) and paste the URL into the
Devpost codelab field.*

## What you will learn
How priority inversion, blocking ISRs, and IFS buildfile mistakes silently
break QNX determinism — and how to catch all three automatically in CI.

## Step 1 — Get the tool (1 min)
```bash
git clone <repo-url> qnx-schedscope && cd qnx-schedscope
PYTHONPATH=src python3 -m qnx_schedscope examples/bad_rt
```
You should see 14 findings and a real-time hygiene score of 23/100.

## Step 2 — Read the worst bug first (3 min)
`QNX002` flags `printf` inside the interrupt handler in
`examples/bad_rt/controller.c`. On QNX an ISR may only return a `sigevent`;
anything that can block (stdio, malloc, MsgSend) can deadlock the interrupt
thread. Fix: return a pulse event and do the work in a normal thread —
compare `examples/good_rt/controller.c`.

## Step 3 — Priority inversion (3 min)
`QNX001`: the mutex is created with default attributes. A low-priority thread
holding it can block your `SCHED_FIFO` control thread indefinitely. Fix with
`pthread_mutexattr_setprotocol(&attr, PTHREAD_PRIO_INHERIT)` — QNX then boosts
the holder until it releases the lock.

## Step 4 — The boot-hang nobody sees in code review (2 min)
`QNX008`/`QNX009`/`QNX010` scan the IFS buildfile: a startup script without
`[+script]` is embedded as data and the image hangs on boot; a duplicate
destination silently overwrites; a binary without `+x` cannot exec. None of
these are visible in the C source.

## Step 5 — Gate your CI (1 min)
```bash
PYTHONPATH=src python3 -m qnx_schedscope src/ --format json --fail-on warning
```
Non-zero exit fails the build. Run it on `examples/good_rt` to see the clean
100/100 baseline.

## Takeaway
Real-time correctness on QNX is a property of the whole system — threads,
ISRs, IPC timeouts and the boot image. SchedScope checks all four in one pass.
