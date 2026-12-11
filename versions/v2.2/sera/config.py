"""Ayar dosyasını okur, doğrular ve senaryo parametrelerini birleştirir."""

from __future__ import annotations

import copy
from pathlib import Path
from typing import Any, Dict, List, Optional

try:  # Python 3.11+
    import tomllib as _toml
except ModuleNotFoundError:  # Python 3.9-3.10: pip install tomli
    import tomli as _toml  # type: ignore

PROJECT_DIR = Path(__file__).resolve().parent.parent
DEFAULT_CONFIG_PATH = PROJECT_DIR / "config" / "default.toml"

REQUIRED = ("simulation", "environment", "tomgro", "structure", "output")


def load_config(path: Optional[Path] = None) -> Dict[str, Any]:
    path = Path(path) if path else DEFAULT_CONFIG_PATH
    with open(path, "rb") as fh:
        cfg = _toml.load(fh)
    validate(cfg)
    return cfg


DEFAULTS = {   # v2.1 ayar dosyalarıyla uyum: eksikse bu değerler kullanılır (v2.1 davranışı)
    "climate": {"source": "synthetic", "file": "", "co2_default_ppm": 800.0, "max_gap_steps": 3},
    "day_period": {"definition": "solar", "par_threshold": 0.0, "start_hour": 6, "end_hour": 18},
}


def validate(cfg: Dict[str, Any]) -> None:
    for sec, d in DEFAULTS.items():
        cfg.setdefault(sec, {})
        for k, v in d.items():
            cfg[sec].setdefault(k, v)
    if cfg["climate"]["source"] not in ("synthetic", "file"):
        raise ValueError("climate.source must be 'synthetic' or 'file'")
    dp = cfg["day_period"]
    if dp["definition"] not in ("solar", "fixed_hours"):
        raise ValueError("day_period.definition must be 'solar' or 'fixed_hours'")
    if dp["definition"] == "fixed_hours":
        if not (0 <= dp["start_hour"] < 24 and 0 <= dp["end_hour"] < 24) or dp["start_hour"] == dp["end_hour"]:
            raise ValueError("day_period: start_hour and end_hour must be in [0, 24) and differ")
    for section in REQUIRED:
        if section not in cfg:
            raise ValueError(f"Config file is missing the [{section}] section")
    for sub in ("init", "functions"):
        if sub not in cfg["tomgro"]:
            raise ValueError(f"Config file is missing the [tomgro.{sub}] section")
    if cfg["tomgro"].get("photosynthesis_integration", "hourly") not in ("hourly", "daily_mean"):
        raise ValueError("photosynthesis_integration must be 'hourly' or 'daily_mean'")
    s = cfg["structure"]
    if s["first_truss_node"] < 1 or s["leaves_per_truss"] < 1:
        raise ValueError("first_truss_node and leaves_per_truss must be at least 1")
    if 24 * 60 % cfg["simulation"]["interval_minutes"] != 0:
        raise ValueError("interval_minutes must divide a day evenly")
    keys = [sc["key"] for sc in cfg.get("scenarios", [])]
    if len(keys) != len(set(keys)):
        raise ValueError("Scenario keys must be unique")


def scenario_list(cfg: Dict[str, Any]) -> List[Dict[str, Any]]:
    return list(cfg.get("scenarios", []))


def environment_for(cfg: Dict[str, Any], scenario: Dict[str, Any]) -> Dict[str, float]:
    env = copy.deepcopy(cfg["environment"])
    for k in env:
        if k in scenario:
            env[k] = float(scenario[k])
    return env


def legacy_config(cfg: Dict[str, Any]) -> Dict[str, Any]:
    """v1 modülleri için v1 biçiminde ayar sözlüğü."""
    return {
        "simulation": copy.deepcopy(cfg["simulation"]),
        "environment": copy.deepcopy(cfg["environment"]),
        "growth": copy.deepcopy(cfg["legacy"]["growth"]),
        "structure": copy.deepcopy(cfg["legacy"]["structure"]),
        "scenarios": copy.deepcopy(cfg.get("scenarios", [])),
    }


# ---------------------------------------------------------------------------
# TOML yazımı (tomllib yalnızca okur). Yalnızca bu projede kullanılan türler:
# sayı, bool, metin, sayı/metin listesi, iç içe tablo ve tablo dizisi ([[scenarios]]).
# ---------------------------------------------------------------------------
def _val(v: Any) -> str:
    if isinstance(v, bool):
        return "true" if v else "false"
    if isinstance(v, (int, float)):
        return repr(float(v)) if isinstance(v, float) else str(v)
    if isinstance(v, str):
        return '"' + v.replace("\\", "\\\\").replace('"', '\\"') + '"'
    if isinstance(v, (list, tuple)):
        return "[" + ", ".join(_val(x) for x in v) + "]"
    raise TypeError(f"Cannot write {type(v).__name__} to TOML")


def _table(lines: List[str], name: str, d: Dict[str, Any]) -> None:
    scalars = {k: v for k, v in d.items() if not isinstance(v, dict) and not _is_aot(v)}
    if name:
        lines.append(f"\n[{name}]")
    for k, v in scalars.items():
        lines.append(f"{k} = {_val(v)}")
    for k, v in d.items():
        if isinstance(v, dict):
            _table(lines, f"{name}.{k}" if name else k, v)
    for k, v in d.items():
        if _is_aot(v):
            for item in v:
                lines.append(f"\n[[{name + '.' if name else ''}{k}]]")
                for kk, vv in item.items():
                    lines.append(f"{kk} = {_val(vv)}")


def _is_aot(v: Any) -> bool:
    return isinstance(v, list) and len(v) > 0 and all(isinstance(x, dict) for x in v)


def dump_toml(cfg: Dict[str, Any], header: str = "") -> str:
    """Ayar sözlüğünü TOML metnine çevirir; load_config ile geri okunduğunda aynı sözlüğü verir."""
    lines: List[str] = [f"# {h}" for h in header.splitlines()] if header else []
    _table(lines, "", cfg)
    return "\n".join(lines).lstrip("\n") + "\n"


def loads_config(text: str) -> Dict[str, Any]:
    cfg = _toml.loads(text)
    validate(cfg)
    return cfg
