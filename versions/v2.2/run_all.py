"""
Greenhouse Prototype v2.2 — tek komutla bütün adımlar.

    python run_all.py              # bu sürümün bütün adımları
    python run_all.py --list       # adımları listele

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
    return (ROOT / "data" / "raw" / "xylem").exists() and any((ROOT / "data" / "raw" / "xylem").iterdir())


# (ad, komut, ne zaman çalışır)
def steps(a):
    s = []
    s.append(("tests", [PY, "-m", "pytest", "-q"], has("pytest"), "pytest not installed"))
    s.append(("scenario experiments (synthetic)", [PY, "run_experiments.py"], True, ""))
    s.append(("measured-climate example", [PY, "run_experiments.py", "--climate", "examples/climate_example.csv"], True, ""))
    s.append(("Gainesville 1994 consistency check", [PY, "validation/gainesville_1994.py"], True, ""))
    return s


def main():
    ap = argparse.ArgumentParser(description="Greenhouse Prototype v2.2: run every step")
    ap.add_argument("--list", action="store_true")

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
