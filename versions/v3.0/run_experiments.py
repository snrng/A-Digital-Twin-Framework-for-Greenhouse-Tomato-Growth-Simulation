"""
Komut satırından deneyleri çalıştırır; sonuçlar results/v2.2_<run_id>/ klasörüne yazılır.

    python run_experiments.py                                  # sentetik iklim, tüm senaryolar
    python run_experiments.py --scenarios baseline hot cool    # seçili senaryolar
    python run_experiments.py --climate examples/climate_example.csv   # ölçülmüş iklim dosyası
    python run_experiments.py --config results/v2.2_<id>/config_used.toml   # aynı deneyi tekrar üret
"""

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))

from sera.climate_io import ClimateFileError, read_climate_csv  # noqa: E402
from sera.config import load_config  # noqa: E402
from sera.report import SUMMARY_COLS, export_all, pretty  # noqa: E402
from sera.simulation import run_all  # noqa: E402
from sera.version import FULL_NAME  # noqa: E402


def main() -> None:
    ap = argparse.ArgumentParser(description=f"{FULL_NAME} — scenario experiments")
    ap.add_argument("--config", type=Path, default=None)
    ap.add_argument("--days", type=int, default=None, help="synthetic climate only")
    ap.add_argument("--seed", type=int, default=None)
    ap.add_argument("--scenarios", nargs="*", default=None, help="scenario keys (synthetic climate only)")
    ap.add_argument("--climate", type=Path, default=None, help="measured hourly climate CSV (overrides config)")
    ap.add_argument("--out", type=Path, default=ROOT / "results")
    ap.add_argument("--evaluate", action="store_true",
                    help="v3: compare the model with the measured seasons (Hoogstraten 2020, Leuven 2021)")
    a = ap.parse_args()

    if a.evaluate:
        from sera.evaluation import evaluate_all, load_calibrated
        from sera.report import export_evaluation
        cfg = load_config(a.config)
        params = load_calibrated()
        ev = evaluate_all(cfg, params)
        paths = export_evaluation(cfg, ev, params, a.out)
        import pandas as pd
        m = pd.read_csv(paths["metrics"])
        print(m[["season", "parameters", "variable", "n_dates", "RMSE", "bias", "NSE"]].round(3).to_string(index=False))
        print(f"\nResults: {paths['dir'].resolve()}")
        return

    cfg = load_config(a.config)
    if a.days:
        cfg["simulation"]["days"] = a.days
    if a.seed is not None:
        cfg["simulation"]["seed"] = a.seed

    climate = info = None
    path = a.climate or (Path(cfg["climate"]["file"]) if cfg["climate"]["source"] == "file" else None)
    if path is not None:
        if not path.is_absolute() and not path.exists():
            path = ROOT / path
        try:
            climate, info = read_climate_csv(path, cfg["simulation"]["interval_minutes"],
                                             cfg["climate"]["co2_default_ppm"], cfg["climate"]["max_gap_steps"])
        except ClimateFileError as e:
            sys.exit(f"Climate file error: {e}")
        info["name"] = path.name
        cfg["climate"]["file"] = Path(a.climate or cfg["climate"]["file"]).as_posix()

    res = run_all(cfg, keys=a.scenarios, climate=climate, climate_info=info)
    paths = export_all(cfg, res, a.out)
    print(f"{FULL_NAME} · run {res['run_id']}")
    print(pretty(res["summary"], SUMMARY_COLS).to_string(index=False))
    print(f"\nResults: {paths['dir'].resolve()}")
    print(f"Report:  {paths['report'].resolve()}")


if __name__ == "__main__":
    main()
