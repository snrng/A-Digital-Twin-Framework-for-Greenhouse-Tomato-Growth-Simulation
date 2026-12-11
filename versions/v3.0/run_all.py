"""
Greenhouse Prototype v3.0 — tek komutla bütün adımlar.

    python run_all.py              # bu sürümün bütün adımları
    python run_all.py --list       # adımları listele
    python run_all.py --rebuild-data --recalibrate   # ham veriden yeniden üret + yeniden kalibre et

Her adım ayrı bir süreçte çalışır; biri başarısız olursa sonraki adımlar yine denenir ve sonunda özet yazılır.
"""

import argparse
import importlib.util
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent
PY = sys.executable


def has(module: str) -> bool:
    return importlib.util.find_spec(module) is not None


def raw_data_present() -> bool:
    sys.path.insert(0, str(ROOT))
    from sera.paths import raw_present
    return raw_present()


# (ad, komut, ne zaman çalışır)
def steps(a):
    s = []
    s.append(("verify raw data", [PY, "tools/download_data.py", "--verify"], raw_data_present(), "no raw data in raw_data/ (optional)"))
    s.append(("build processed data", [PY, "tools/build_data.py"], a.rebuild_data and raw_data_present(), "use --rebuild-data (needs raw data)"))
    s.append(("data checks", [PY, "tools/data_checks.py"], raw_data_present(), "needs raw data"))
    s.append(("calibration on 2020", [PY, "tools/calibrate.py"], a.recalibrate and has("scipy"), "use --recalibrate (needs scipy)"))
    s.append(("evaluation 2020 / 2021", [PY, "run_experiments.py", "--evaluate"], True, ""))
    s.append(("scenario experiments", [PY, "run_experiments.py"], True, ""))
    s.append(("Gainesville 1994 consistency check", [PY, "validation/gainesville_1994.py"], True, ""))
    s.append(("tests", [PY, "-m", "pytest", "-q"], has("pytest"), "pytest not installed"))
    return s


def main():
    ap = argparse.ArgumentParser(description="Greenhouse Prototype v3.0: run every step")
    ap.add_argument("--list", action="store_true")
    ap.add_argument("--rebuild-data", action="store_true", help="rebuild data/processed from the raw data")
    ap.add_argument("--recalibrate", action="store_true", help="fit the 2020 calibration again")
    a = ap.parse_args()
    plan = steps(a)
    if a.list:
        for name, cmd, ok, why in plan:
            print(f"{'run ' if ok else 'skip'}  {name:<34} {' '.join(cmd[1:]) if ok else why}")
        return
    results = []
    for name, cmd, ok, why in plan:
        if not ok:
            results.append((name, "skipped", why))
            continue
        print(f"\n=== {name}: {' '.join(cmd[1:])}", flush=True)
        t = time.time()
        r = subprocess.run(cmd, cwd=ROOT)
        results.append((name, "ok" if r.returncode == 0 else f"FAILED ({r.returncode})", f"{time.time() - t:.0f} s"))
    print("\n=== Summary")
    for name, status, info in results:
        print(f"  {name:<34} {status:<12} {info}")
    sys.exit(0 if all(st in ("ok", "skipped") for _, st, _ in results) else 1)


if __name__ == "__main__":
    main()
