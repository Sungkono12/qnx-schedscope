import json, os, subprocess, sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
from qnx_schedscope import analyze_c, analyze_buildfile, analyze_path, score, main

BAD = open(os.path.join(os.path.dirname(__file__), "..", "examples/bad_rt/controller.c")).read()
GOOD = open(os.path.join(os.path.dirname(__file__), "..", "examples/good_rt/controller.c")).read()
BAD_BUILD = open(os.path.join(os.path.dirname(__file__), "..", "examples/bad_rt/system.build")).read()
GOOD_BUILD = open(os.path.join(os.path.dirname(__file__), "..", "examples/good_rt/system.build")).read()

def rules(findings): return {f.rule for f in findings}

def test_bad_c_flags_core_rules():
    r = rules(analyze_c("controller.c", BAD))
    assert {"QNX001","QNX002","QNX003","QNX004","QNX005","QNX006","QNX007","QNX011","QNX012"} <= r

def test_good_c_is_clean():
    assert analyze_c("controller.c", GOOD) == []

def test_bad_buildfile():
    r = rules(analyze_buildfile("system.build", BAD_BUILD))
    assert {"QNX008","QNX009","QNX010"} <= r

def test_good_buildfile_is_clean():
    assert analyze_buildfile("system.build", GOOD_BUILD) == []

def test_score_bounds():
    assert score([]) == 100
    assert 0 <= score(analyze_c("c.c", BAD)) < 60

def test_cli_exit_codes():
    here = os.path.dirname(__file__)
    assert main([os.path.join(here, "..", "examples/good_rt")]) == 0
    assert main([os.path.join(here, "..", "examples/bad_rt")]) == 1

def test_json_report():
    here = os.path.dirname(__file__)
    main([os.path.join(here, "..", "examples/bad_rt"), "--format", "json"])

if __name__ == "__main__":
    for name, fn in sorted(list(globals().items())):
        if name.startswith("test_"):
            fn(); print("PASS", name)
    print("ALL TESTS PASSED")
