"""
Büyüme modülü (fizyolojik katman — basitleştirilmiş).

Orijinal PlantGrowthModel denklemleri korunmuştur:

    dh/dt = r_max · f_T · (w·f_I + (1-w)) · f_CO2 · f_RH · max(0.01, 1 - h/h_max)

- f_T  : sıcaklık yanıtı (trapez: base_temp..opt_min..opt_max..temp_max)
- f_I  : ışık yanıtı, Michaelis-Menten  I/(I+K)
- f_CO2: CO2 gübreleme çarpanı (doğrusal, sınırlı)
- f_RH : nem stresi (VPD vekili)
- lojistik terim: boy tavana yaklaştıkça büyüme yavaşlar

Bu bir *boy* modelidir; biyokütle, karbon dengesi veya organ dağılımı içermez.
Yenilik: her adımda faktörler ayrıca kaydedilir (hangi stresin büyümeyi
sınırladığı görülebilsin diye) ve tüm sabitler ayar dosyasından gelir.
"""

from __future__ import annotations

from typing import Dict

import numpy as np


class GrowthModel:
    def __init__(self, p: Dict[str, float]):
        self.p = p
        self.cumulative_gdd = 0.0

    # ---- yanıt fonksiyonları -------------------------------------------
    def f_temp(self, t: float) -> float:
        p = self.p
        if t < p["base_temp"] or t > p["temp_max"]:
            return 0.0
        if p["temp_opt_min"] <= t <= p["temp_opt_max"]:
            return 1.0
        if t < p["temp_opt_min"]:
            return (t - p["base_temp"]) / (p["temp_opt_min"] - p["base_temp"])
        return (p["temp_max"] - t) / (p["temp_max"] - p["temp_opt_max"])

    def f_light(self, par: float) -> float:
        if par <= 0:
            return 0.0
        return par / (par + self.p["light_half_saturation"])

    def f_co2(self, co2: float) -> float:
        p = self.p
        if co2 <= p["co2_floor_ppm"]:
            return p["co2_floor_factor"]
        return float(np.clip(1.0 + p["co2_gain"] * (co2 - p["co2_ref"]) / p["co2_span"],
                             p["co2_factor_min"], p["co2_factor_max"]))

    def f_humidity(self, rh: float) -> float:
        p = self.p
        lo, hi, floor = p["humidity_opt_min"], p["humidity_opt_max"], p["humidity_factor_floor"]
        if lo <= rh <= hi:
            return 1.0
        if rh < lo:
            return float(np.clip(rh / lo, floor, 1.0))
        return float(np.clip((100.0 - rh) / (100.0 - hi), floor, 1.0))

    # ---- tek adım --------------------------------------------------------
    def step(self, temp: float, rh: float, co2: float, par: float,
             delta_days: float, height: float) -> Dict[str, float]:
        p = self.p
        self.cumulative_gdd += max(0.0, temp - p["base_temp"]) * delta_days

        ft, fi, fc, fh = self.f_temp(temp), self.f_light(par), self.f_co2(co2), self.f_humidity(rh)
        w = p["light_weight"]
        light_term = w * fi + (1.0 - w)
        env_mult = ft * light_term * fc * fh
        logistic = max(0.01, 1.0 - height / p["max_height"])
        dh = max(0.0, p["base_rate"] * delta_days * env_mult * logistic)

        return {
            "f_temp": ft, "f_light": fi, "light_term": light_term, "f_co2": fc,
            "f_humidity": fh, "env_multiplier": env_mult, "logistic": logistic,
            "growth_cm": dh, "gdd": self.cumulative_gdd,
        }
