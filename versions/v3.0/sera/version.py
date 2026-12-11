"""
Sürüm bilgisi ve deney kimliği (v2.2).

Her çalıştırmanın bir "run_id"si vardır: ayarların + senaryoların + (varsa) iklim dosyasının
SHA-256 özetinin ilk 10 karakteri. Rapor, grafik ve indirilen dosyalar bu kimliği taşır;
ayarlar değişince kimlik değişir ve eski rapor geçersiz sayılır.
"""

from __future__ import annotations

import hashlib
import json
import platform
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

VERSION = "3.0.0"
VERSION_LABEL = "v3.0"
APP_NAME = "Greenhouse Prototype"
FULL_NAME = f"{APP_NAME} {VERSION_LABEL}"


def _canonical(obj: Any) -> str:
    return json.dumps(obj, sort_keys=True, ensure_ascii=False, default=str, separators=(",", ":"))


def run_id(cfg: Dict, scenarios: List[Dict], climate_sha256: Optional[str] = None) -> str:
    """Aynı ayar + aynı senaryolar + aynı iklim dosyası → aynı kimlik."""
    # Dosya yolu/adı kimliğe girmez (makineden makineye değişir); dosyanın içeriği SHA-256 ile girer.
    cfg_id = {k: v for k, v in cfg.items() if k != "climate"}
    cfg_id["climate"] = {k: v for k, v in cfg.get("climate", {}).items() if k != "file"}
    payload = {"version": VERSION, "cfg": cfg_id, "scenarios": scenarios, "climate_file": climate_sha256}
    return hashlib.sha256(_canonical(payload).encode("utf-8")).hexdigest()[:10]


def file_tag(name: str, rid: str, ext: str) -> str:
    """İndirilen dosya adı: sürüm ve run_id içerir (ör. daily_v2.2_3fa91c02be.csv)."""
    return f"{name}_{VERSION_LABEL}_{rid}.{ext}"


def stamp(rid: str) -> str:
    """Grafiklerin altına yazılan kısa kimlik."""
    return f"{FULL_NAME} · run {rid}"


def manifest(cfg: Dict, scenarios: List[Dict], rid: str, climate_info: Optional[Dict] = None) -> Dict:
    try:
        import matplotlib
        import numpy
        import pandas
        libs = {"numpy": numpy.__version__, "pandas": pandas.__version__, "matplotlib": matplotlib.__version__}
    except Exception:  # pragma: no cover
        libs = {}
    return {
        "app": APP_NAME,
        "version": VERSION,
        "run_id": rid,
        "created_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),   # ISO 8601
        "python": platform.python_version(),
        "libraries": libs,
        "climate_source": cfg.get("climate", {}).get("source", "synthetic"),
        "climate_file": climate_info,
        "day_period": cfg.get("day_period", {}),
        "supplemental_lighting": "not modelled (see README, 'Supplemental lighting')",
        "scenarios": [{"key": s["key"], "label": s.get("label", s["key"])} for s in scenarios],
        "units": {"total_par": "µmol m-2 s-1", "dli": "mol m-2 d-1", "temperature": "°C", "co2": "ppm",
                  "W, Wf, Wm": "g dry matter m-2", "LAI": "m2 leaf m-2 ground", "height": "cm"},
    }
