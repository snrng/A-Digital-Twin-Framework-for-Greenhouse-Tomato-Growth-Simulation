"""
Ham veri klasörünün yeri.

Ham Mendeley verisi (~150 MB) bütün sürümlerin ortak kullandığı TEK bir klasörde durur:
    greenhouse_thesis/raw_data/xylem,  greenhouse_thesis/raw_data/hoog
Sürüm klasörü proje dışına kopyalanırsa, sürümün kendi data/raw/ klasörü kullanılır.
GREENHOUSE_RAW_DATA ortam değişkeni ile başka bir yer de gösterilebilir.
"""

from __future__ import annotations

import os
from pathlib import Path

PROJECT_DIR = Path(__file__).resolve().parent.parent          # sürüm klasörü (ör. versions/v3.1)


def raw_root() -> Path:
    env = os.environ.get("GREENHOUSE_RAW_DATA")
    if env:
        return Path(env)
    shared = PROJECT_DIR.parent.parent / "raw_data"             # versions/<sürüm>/ → proje kökü/raw_data
    if PROJECT_DIR.parent.name == "versions":
        return shared
    return PROJECT_DIR / "data" / "raw"


def raw_present() -> bool:
    x = raw_root() / "xylem"
    return x.is_dir() and any(x.iterdir())
