"""QNX SchedScope — static analysis for QNX 8.0 real-time pitfalls.

Host-based developer tool (Linux/macOS/Windows, stdlib only) that scans
C/C++ source targeting QNX Neutrino and QNX IFS buildfiles for the
classic ways a real-time system silently stops being real-time:

  QNX001  mutex created without PTHREAD_PRIO_INHERIT (priority inversion)
  QNX002  blocking / non-deterministic call inside an interrupt handler
  QNX003  printf-family / stdio in a SCHED_FIFO realtime thread path
  QNX004  malloc/free after realtime threads start (unbounded latency)
  QNX005  busy-wait loop with no sched_yield / delay / blocking call
  QNX006  thread created without explicit scheduling policy/priority
  QNX007  pulse/message receive with no timeout in a watchdog role
  QNX008  IFS buildfile: startup script missing [+script] attribute
  QNX009  IFS buildfile: duplicate destination path
  QNX010  IFS buildfile: binary included without executable permission
  QNX011  clock_gettime(CLOCK_REALTIME) used for interval timing
  QNX012  InterruptAttach without InterruptUnmask pairing (stuck IRQ)

Each finding carries severity, file, line, the QNX-specific rationale and
a concrete fix. Output: human text, JSON (CI), or a self-contained HTML
report. Exit code 1 when findings at/above --fail-on severity exist.
"""
from __future__ import annotations

import argparse
import html
import json
import os
import re
import sys
from dataclasses import asdict, dataclass

SEVERITIES = {"info": 0, "warning": 1, "error": 2}


@dataclass
class Finding:
    rule: str
    severity: str
    path: str
    line: int
    message: str
    fix: str


RULES = {
    "QNX001": ("error", "Mutex without PTHREAD_PRIO_INHERIT risks unbounded priority inversion on QNX.",
               "pthread_mutexattr_setprotocol(&attr, PTHREAD_PRIO_INHERIT) before pthread_mutex_init."),
    "QNX002": ("error", "Blocking call inside an interrupt handler; QNX ISRs must only return an event.",
               "Return a sigevent (SIGEV_INTR / pulse) and do the work in a thread."),
    "QNX003": ("warning", "stdio (printf family) can block on the console driver and destroy FIFO latency.",
               "Log via a lock-free ring buffer drained by a low-priority thread, or slog2."),
    "QNX004": ("warning", "malloc/free after realtime start can take a lock and page-fault; latency is unbounded.",
               "Pre-allocate pools at init; use fixed-size blocks in the realtime path."),
    "QNX005": ("warning", "Busy-wait loop starves lower-priority threads on QNX priority scheduling.",
               "Block on MsgReceivePulse / sem_wait, or delay() / sched_yield()."),
    "QNX006": ("warning", "pthread_create without explicit sched policy/priority inherits creator settings.",
               "pthread_attr_setschedpolicy(SCHED_FIFO) + setschedparam() + PTHREAD_EXPLICIT_SCHED."),
    "QNX007": ("info", "MsgReceive with no timeout: a dead sender hangs this thread forever.",
               "Use MsgReceivePulse with a timer_create watchdog pulse, or MsgTimeout()."),
    "QNX008": ("error", "IFS buildfile startup script lacks [+script]; mkifs will embed it as data, boot will hang.",
               "Mark the startup script line with [+script]."),
    "QNX009": ("error", "Duplicate destination path in IFS buildfile; later entry silently overwrites earlier.",
               "Remove or rename one of the duplicate destinations."),
    "QNX010": ("warning", "IFS entry for an executable path without +x permission attribute.",
               "Add [perms=+x] (or uid/gid/perms) to the buildfile entry."),
    "QNX011": ("warning", "CLOCK_REALTIME can jump (NTP/admin); interval math on QNX should use CLOCK_MONOTONIC.",
               "clock_gettime(CLOCK_MONOTONIC, ...) for durations and deadlines."),
    "QNX012": ("warning", "InterruptAttach seen but no InterruptUnmask in file; IRQ may stay masked after first hit.",
               "Call InterruptUnmask(irq, id) after handling, or use InterruptAttachEvent."),
}

BLOCKING_IN_ISR = re.compile(r"\b(printf|fprintf|malloc|free|MsgSend|MsgReceive|sem_wait|pthread_mutex_lock|delay|sleep|usleep|open|read|write)\s*\(")
ISR_DEF = re.compile(r"(?:const\s+)?struct\s+sigevent\s*\*\s*(\w+)\s*\([^)]*\)\s*\{")
FUNC_DEF = re.compile(r"^\s*(?:static\s+)?(?:void|int|void\s*\*)\s+(\w+)\s*\([^;]*\)\s*\{?\s*$")
RT_HINT = re.compile(r"SCHED_FIFO|SCHED_RR|pthread_setschedparam|sched_setscheduler")
MUTEX_INIT = re.compile(r"pthread_mutex_init\s*\(")
PRIO_INHERIT = re.compile(r"PTHREAD_PRIO_INHERIT|pthread_mutexattr_setprotocol")
STDIO = re.compile(r"\b(printf|fprintf|sprintf|puts|putchar)\s*\(")
ALLOC = re.compile(r"\b(malloc|calloc|realloc|free)\s*\(")
BUSY = re.compile(r"\bwhile\s*\(\s*(1|true|!?\s*\w+)\s*\)\s*\{?")
YIELD = re.compile(r"sched_yield|delay\s*\(|MsgReceive|sem_wait|pthread_cond_wait|nanosleep|InterruptWait")
PTHREAD_CREATE = re.compile(r"pthread_create\s*\(")
EXPLICIT_SCHED = re.compile(r"PTHREAD_EXPLICIT_SCHED|pthread_attr_setschedpolicy")
MSG_RECEIVE = re.compile(r"\bMsgReceive\s*\(")
TIMEOUT = re.compile(r"MsgTimeout|timer_create|SIGEV_PULSE")
REALTIME_CLOCK = re.compile(r"clock_gettime\s*\(\s*CLOCK_REALTIME")
IRQ_ATTACH = re.compile(r"InterruptAttach\s*\(")
IRQ_UNMASK = re.compile(r"InterruptUnmask|InterruptAttachEvent")


def _finding(rule, path, line, extra=""):
    sev, msg, fix = RULES[rule]
    return Finding(rule, sev, path, line, msg + (f" ({extra})" if extra else ""), fix)


def _strip_comments(text):
    text = re.sub(r"/\*.*?\*/", lambda m: "\n" * m.group(0).count("\n"), text, flags=re.S)
    return re.sub(r"//[^\n]*", "", text)


def analyze_c(path, text):
    clean = _strip_comments(text)
    lines = clean.splitlines()
    findings = []
    has_prio_inherit = bool(PRIO_INHERIT.search(clean))
    has_rt = bool(RT_HINT.search(clean))
    has_explicit = bool(EXPLICIT_SCHED.search(clean))
    has_timeout = bool(TIMEOUT.search(clean))
    in_isr = False
    brace_depth = 0
    isr_depth = None
    rt_started_line = None

    for i, line in enumerate(lines, 1):
        if RT_HINT.search(line) and rt_started_line is None:
            rt_started_line = i
        if ISR_DEF.search(line):
            in_isr, isr_depth = True, brace_depth
        if in_isr and BLOCKING_IN_ISR.search(line) and not ISR_DEF.search(line):
            findings.append(_finding("QNX002", path, i, BLOCKING_IN_ISR.search(line).group(1)))
        brace_depth += line.count("{") - line.count("}")
        if in_isr and isr_depth is not None and brace_depth <= isr_depth and "}" in line:
            in_isr, isr_depth = False, None

        if MUTEX_INIT.search(line) and not has_prio_inherit:
            findings.append(_finding("QNX001", path, i))
        if has_rt and STDIO.search(line) and not in_isr:
            findings.append(_finding("QNX003", path, i, STDIO.search(line).group(1)))
        if rt_started_line is not None and i > rt_started_line and ALLOC.search(line):
            findings.append(_finding("QNX004", path, i, ALLOC.search(line).group(1)))
        if PTHREAD_CREATE.search(line) and not has_explicit:
            findings.append(_finding("QNX006", path, i))
        if MSG_RECEIVE.search(line) and not has_timeout:
            findings.append(_finding("QNX007", path, i))
        if REALTIME_CLOCK.search(line):
            findings.append(_finding("QNX011", path, i))

    # busy-wait: loop header whose next 6 lines contain no blocking/yield call
    for i, line in enumerate(lines, 1):
        if BUSY.search(line) and "while" in line:
            window = "\n".join(lines[i - 1:i + 6])
            if not YIELD.search(window) and "{" in window:
                findings.append(_finding("QNX005", path, i))
    if IRQ_ATTACH.search(clean) and not IRQ_UNMASK.search(clean):
        for i, line in enumerate(lines, 1):
            if IRQ_ATTACH.search(line):
                findings.append(_finding("QNX012", path, i))
    return findings


IFS_ENTRY = re.compile(r"^\s*(?:\[([^\]]*)\]\s*)?(\S+)\s*=\s*(\S+)")
EXEC_DIRS = ("/bin/", "/sbin/", "/usr/bin/", "/usr/sbin/")


def analyze_buildfile(path, text):
    findings, seen = [], {}
    for i, raw in enumerate(text.splitlines(), 1):
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        m = IFS_ENTRY.match(raw)
        if not m:
            continue
        attrs, dest, _src = m.group(1) or "", m.group(2), m.group(3)
        if dest in seen:
            findings.append(_finding("QNX009", path, i, f"{dest} first on line {seen[dest]}"))
        seen[dest] = i
        if dest.endswith(".sh") or "startup" in dest:
            if "+script" not in attrs:
                findings.append(_finding("QNX008", path, i, dest))
        if any(dest.startswith(d) for d in EXEC_DIRS) and "+x" not in attrs and "perms" not in attrs:
            findings.append(_finding("QNX010", path, i, dest))
    return findings


def analyze_path(root):
    findings = []
    if os.path.isfile(root):
        targets = [root]
    else:
        targets = []
        for dirpath, dirs, files in os.walk(root):
            dirs[:] = [d for d in dirs if d not in {".git", "__pycache__", "node_modules"}]
            for f in sorted(files):
                targets.append(os.path.join(dirpath, f))
    for p in targets:
        ext = os.path.splitext(p)[1].lower()
        try:
            with open(p, encoding="utf-8", errors="ignore") as fh:
                text = fh.read()
        except OSError:
            continue
        if ext in {".c", ".h", ".cpp", ".cc", ".hpp"}:
            findings += analyze_c(p, text)
        elif ext in {".build", ".ifs"} or os.path.basename(p).endswith(".build"):
            findings += analyze_buildfile(p, text)
    return sorted(findings, key=lambda f: (f.path, f.line, f.rule))


def score(findings):
    penalty = sum({"error": 10, "warning": 4, "info": 1}[f.severity] for f in findings)
    return max(0, 100 - penalty)


def render_text(findings):
    if not findings:
        return "QNX SchedScope: no findings. Real-time hygiene score: 100/100\n"
    out = []
    for f in findings:
        out.append(f"{f.path}:{f.line}: [{f.severity.upper()}] {f.rule} {f.message}\n    fix: {f.fix}")
    out.append(f"\n{len(findings)} finding(s). Real-time hygiene score: {score(findings)}/100")
    return "\n".join(out) + "\n"


def render_html(findings):
    rows = "".join(
        f"<tr><td>{html.escape(f.rule)}</td><td>{html.escape(f.severity)}</td>"
        f"<td>{html.escape(f.path)}:{f.line}</td><td>{html.escape(f.message)}</td>"
        f"<td>{html.escape(f.fix)}</td></tr>" for f in findings)
    return ("<!doctype html><meta charset=utf-8><title>QNX SchedScope report</title>"
            "<style>body{font-family:system-ui;margin:2rem}table{border-collapse:collapse}"
            "td,th{border:1px solid #ccc;padding:.4rem .6rem;text-align:left}</style>"
            f"<h1>QNX SchedScope</h1><p>Real-time hygiene score: <b>{score(findings)}/100</b> "
            f"({len(findings)} findings)</p><table><tr><th>Rule</th><th>Severity</th>"
            f"<th>Location</th><th>Problem</th><th>Fix</th></tr>{rows}</table>")


def main(argv=None):
    ap = argparse.ArgumentParser(prog="qnx-schedscope",
                                 description="Static analysis for QNX 8.0 real-time pitfalls (host tool).")
    ap.add_argument("path", help="source file or project directory to scan")
    ap.add_argument("--format", choices=["text", "json", "html"], default="text")
    ap.add_argument("--fail-on", choices=list(SEVERITIES), default="error",
                    help="exit 1 if a finding at/above this severity exists")
    ap.add_argument("-o", "--output", help="write report to file instead of stdout")
    args = ap.parse_args(argv)
    findings = analyze_path(args.path)
    if args.format == "json":
        report = json.dumps({"score": score(findings),
                             "findings": [asdict(f) for f in findings]}, indent=2)
    elif args.format == "html":
        report = render_html(findings)
    else:
        report = render_text(findings)
    if args.output:
        with open(args.output, "w", encoding="utf-8") as fh:
            fh.write(report)
    else:
        sys.stdout.write(report if report.endswith("\n") else report + "\n")
    threshold = SEVERITIES[args.fail_on]
    return 1 if any(SEVERITIES[f.severity] >= threshold for f in findings) else 0


if __name__ == "__main__":
    raise SystemExit(main())
