"""Ayar dosyasını okur ve senaryo parametrelerini birleştirir."""

from __future__ import annotations

import copy
from pathlib import Path
from typing import Any, Dict, List, Optional

try:  # Python 3.11+
    import tomllib as _toml
except ModuleNotFoundError:  # Python 3.8-3.10: pip install tomli
    import tomli as _toml  # type: ignore

PROJECT_DIR = Path(__file__).resolve().parent.parent
DEFAULT_CONFIG_PATH = PROJECT_DIR / "config" / "default.toml"


def load_config(path: Optional[Path] = None) -> Dict[str, Any]:
    """TOML ayar dosyasını sözlük olarak döndürür."""
    path = Path(path) if path else DEFAULT_CONFIG_PATH
    with open(path, "rb") as fh:
        cfg = _toml.load(fh)
    _validate(cfg)
    return cfg


def _validate(cfg: Dict[str, Any]) -> None:
    for section in ("simulation", "environment", "growth", "structure"):
        if section not in cfg:
            raise ValueError(f"Config file is missing the [{section}] section")
    s = cfg["structure"]
    if len(s["height_anchors"]) != len(s["stage_anchors"]):
        raise ValueError("height_anchors and stage_anchors must have the same length")
    if any(b < a for a, b in zip(s["height_anchors"], s["height_anchors"][1:])):
        raise ValueError("height_anchors must be increasing")
    keys = [sc["key"] for sc in cfg.get("scenarios", [])]
    if len(keys) != len(set(keys)):
        raise ValueError("Scenario keys must be unique")


def scenario_list(cfg: Dict[str, Any]) -> List[Dict[str, Any]]:
    return list(cfg.get("scenarios", []))


def environment_for(cfg: Dict[str, Any], scenario: Dict[str, Any]) -> Dict[str, float]:
    """Baz [environment] değerlerine senaryonun üzerine yazdığı değerleri uygular."""
    env = copy.deepcopy(cfg["environment"])
    for k in env:
        if k in scenario:
            env[k] = float(scenario[k])
    return env
