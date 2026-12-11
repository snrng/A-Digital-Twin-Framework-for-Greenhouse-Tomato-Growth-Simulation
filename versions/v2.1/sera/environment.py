"""
Sera iklimi üreteci (girdi katmanı).

Orijinal repodaki GreenhouseEnvironment'in birebir taşınmış hâlidir; tek fark,
parametrelerin ayar dosyasından/senaryodan gelmesidir. Gürültü sırası korunduğu
için aynı tohumla orijinal kodla aynı sayıları üretir.
"""

from __future__ import annotations

from datetime import datetime, timedelta
from typing import Dict

import numpy as np
import pandas as pd


class GreenhouseEnvironment:
    def __init__(self, base_temp: float, temp_amplitude: float, base_humidity: float,
                 base_co2: float, max_par: float):
        self.base_temp = base_temp
        self.temp_amplitude = temp_amplitude
        self.base_humidity = base_humidity
        self.base_co2 = base_co2
        self.max_par = max_par

    @classmethod
    def from_dict(cls, d: Dict[str, float]) -> "GreenhouseEnvironment":
        return cls(d["base_temp"], d["temp_amplitude"], d["base_humidity"], d["base_co2"], d["max_par"])

    def reading(self, dt: datetime, noise_level: float, rng: np.random.Generator,
                zero_night_par: bool = True) -> Dict[str, float]:
        hour = dt.hour + dt.minute / 60.0

        # PAR ışığı: gece 0, öğlen tepe
        if 6.0 <= hour <= 18.0:
            par_base = self.max_par * np.sin(np.pi * (hour - 6.0) / 12.0) ** 1.5
        else:
            par_base = 0.0

        # Sıcaklık: tepe ~14:00
        temp_base = self.base_temp + self.temp_amplitude * np.sin(2.0 * np.pi * (hour - 8.0) / 24.0)

        # Nem: sıcaklıkla ters ilişkili
        humidity_base = self.base_humidity - (temp_base - self.base_temp) * 2.2

        # CO2: gündüz fotosentezle azalır, gece birikir
        if 6.0 <= hour <= 18.0:
            co2_base = self.base_co2 - 150.0 * np.sin(np.pi * (hour - 6.0) / 12.0)
        else:
            co2_base = self.base_co2 + 50.0

        temp = float(temp_base + rng.normal(0, noise_level * 1.5))
        humidity = float(np.clip(humidity_base + rng.normal(0, noise_level * 3.0), 30.0, 95.0))
        co2 = float(np.clip(co2_base + rng.normal(0, noise_level * 20.0), 350.0, 1500.0))
        light_noise = rng.normal(0, noise_level * 25.0)  # gürültü her adımda çekilir (tohum sırası korunur)
        if zero_night_par and par_base <= 0.0:
            light = 0.0  # v2: gece PAR'ı tam sıfır; gündüz tanımı gürültüden etkilenmez
        else:
            light = float(np.clip(par_base + light_noise, 0.0, 1200.0))

        return {
            "temperature": round(temp, 2),
            "humidity": round(humidity, 2),
            "co2": round(co2, 2),
            "light_intensity": round(light, 2),
        }

    def series(self, start: datetime, steps: int, interval_minutes: int,
               noise_level: float, seed: int, zero_night_par: bool = True) -> pd.DataFrame:
        """Tüm simülasyon süresi için saatlik (veya verilen adımda) iklim tablosu.
        zero_night_par=False: orijinal repo davranışı (gece PAR'ına da gürültü) — yalnız v1 regresyonu için."""
        rng = np.random.default_rng(seed)
        rows = []
        for i in range(steps):
            t = start + timedelta(minutes=i * interval_minutes)
            r = self.reading(t, noise_level, rng, zero_night_par)
            r["timestamp"] = t
            rows.append(r)
        return pd.DataFrame(rows)
