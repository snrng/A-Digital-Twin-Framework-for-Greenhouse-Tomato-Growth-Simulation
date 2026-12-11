"""
Modeli Hoogstraten 2020 ölçümlerine kalibre eder ve sonucu config/calibrated.toml'a yazar.

    python tools/calibrate.py

Sıra (her adımda 1–2 parametre): düğüm hızı Nm → yaprak alanı (δ, LAImax) → boğum arası (ℓmax, a50)
→ ilk salkım düğümü n1. 2021 verisi KULLANILMAZ (bağımsız test).
"""

import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from sera.config import load_config  # noqa: E402
from sera.evaluation import calibrate, evaluate_all, params_to_toml  # noqa: E402
from sera.version import FULL_NAME  # noqa: E402

if __name__ == "__main__":
    cfg = load_config()
    params = calibrate(cfg, "xylem2020")
    header = (f"{FULL_NAME} — parameters calibrated on Hoogstraten 2020 (tools/calibrate.py)\n"
              f"Created {datetime.now(timezone.utc):%Y-%m-%dT%H:%M:%SZ}. Do not edit by hand; re-run the tool.\n"
              "2021 data were not used.")
    (ROOT / "config" / "calibrated.toml").write_text(params_to_toml(params, header), encoding="utf-8")
    res = evaluate_all(cfg, params)
    for key, r in res.items():
        for tag in ("default", "calibrated"):
            print(f"\n{key} — {tag}")
            print(r[tag]["metrics"].round(3).to_string(index=False))
