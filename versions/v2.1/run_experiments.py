"""
Komut satırından tüm senaryoları çalıştırır ve sonuçları results/ klasörüne yazar.

    python run_experiments.py                       # varsayılan ayarlar
    python run_experiments.py --days 90             # süreyi değiştir
    python run_experiments.py --scenarios baseline hot cool
    python run_experiments.py --config config/benim_ayarim.toml --out results/deney2
"""

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from sera.config import load_config  # noqa: E402
from sera.report import SUMMARY_COLS, export_all, pretty  # noqa: E402
from sera.simulation import run_all  # noqa: E402


def main() -> None:
    ap = argparse.ArgumentParser(description="Greenhouse prototype v2 scenario experiments")
    ap.add_argument("--config", type=Path, default=None)
    ap.add_argument("--days", type=int, default=None)
    ap.add_argument("--seed", type=int, default=None)
    ap.add_argument("--scenarios", nargs="*", default=None, help="scenario keys")
    ap.add_argument("--out", type=Path, default=Path(__file__).resolve().parent / "results")
    a = ap.parse_args()

    cfg = load_config(a.config)
    if a.days:
        cfg["simulation"]["days"] = a.days
    if a.seed is not None:
        cfg["simulation"]["seed"] = a.seed

    res = run_all(cfg, keys=a.scenarios)
    paths = export_all(cfg, res, a.out)
    print(pretty(res["summary"], SUMMARY_COLS).to_string(index=False))
    print(f"\nResults: {a.out.resolve()}")
    print(f"Report:   {paths['report'].resolve()}")


if __name__ == "__main__":
    main()
