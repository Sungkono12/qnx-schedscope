# Demo video script (<3:00, screen recording, no music)

0:00-0:20  Title + problem: "QNX guarantees when code runs. Three small
           mistakes void that guarantee. SchedScope catches them in CI."
0:20-1:10  Run on examples/bad_rt: 14 findings, score 23/100. Zoom QNX002
           (printf in ISR) and QNX001 (no priority inheritance); read fixes.
1:10-1:50  Show system.build findings QNX008/009/010: boot-hang class bugs
           invisible in C code review.
1:50-2:30  Run on examples/good_rt: clean 100/100, exit 0. Show JSON output
           and --fail-on warning CI gate.
2:30-3:00  Rules table in README + roadmap. End card: repo URL.
