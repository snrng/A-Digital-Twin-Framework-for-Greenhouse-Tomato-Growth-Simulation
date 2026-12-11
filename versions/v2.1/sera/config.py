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


def validate(cfg: Dict[str, Any]) -> None:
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
