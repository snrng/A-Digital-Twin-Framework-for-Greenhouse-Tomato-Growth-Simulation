"""
Bütün sezonların model girdilerini ham Mendeley klasörlerinden üretir → data/processed/

    python tools/build_data.py                         # ortak ham veri klasörü (sera/paths.py)
    python tools/build_data.py --xylem <klasör> --hoog <klasör>

Ham veri önce tools/download_data.py ile indirilir (ya da elle raw_data/ altına açılır).
"""

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from sera.config import load_config  # noqa: E402
from sera.datasets.build import build_all  # noqa: E402
from sera.paths import raw_root  # noqa: E402

if __name__ == "__main__":
    cfg = load_config()
    ap = argparse.ArgumentParser(description="Build processed season files from the raw Mendeley data")
    ap.add_argument("--xylem", default=str(raw_root() / "xylem"))
    ap.add_argument("--hoog", default=str(raw_root() / "hoog"))
    a = ap.parse_args()
    rep = build_all(cfg, a.xylem, a.hoog, str(ROOT / cfg["data"]["processed"]))
    print(json.dumps(rep, indent=2, ensure_ascii=False, default=str))
