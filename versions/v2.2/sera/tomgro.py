"""
Büyüme modülü — reduced TOMGRO.

Kaynaklar (ayrıntılı eşleme: VALIDATION.md)
    J99 = Jones, Kenig & Vallejos (1999), Trans. ASAE 42(1):255–265   — durum denklemleri, parametreler
    J91 = Jones ve ark. (1991), Trans. ASAE 34(2):663–672             — fotosentez, PGRED tablosu
    S16 = Shamshiri ve ark. (2016), ASABE 162454205                   — Jones'un Excel modelindeki
                                                                       yardımcı fonksiyon biçimleri

Durumlar: N [düğüm/bitki], LAI [m²/m²], W, Wf, Wm [g kuru madde/m²]

Durum denklemleri (J99 eş. 1, 4, 7, 9–11)
    dN/dt   = Nm · f_N(T)                                   f_N saatlik hesaplanıp günlük toplanır
    dLAI/dt = ρ·δ·λ(Td) · e^{β(N−Nb)} / (1 + e^{β(N−Nb)}) · dN/dt            (LAI ≤ LAImax)
    dWf/dt  = GRnet · αF · f_F(Td) · (1 − e^{−ϑ(N−NFF)}) · g(Tday)            (N > NFF)
    dW/dt   = min( GRnet − p1·ρ·dN/dt ,  dWf/dt + (Vmax − p1)·ρ·dN/dt )      (p1 = 0, LAI < LAImax)
    dWm/dt  = D_F(Td) · (Wf − Wm)                                            (N > NFF + κF)

Karbon (J99 eş. 5–6, J91 eş. 16–17; saatlik hesap, günlük toplam)
    GRnet = E · (Pg − Rm) · (1 − f_R(N))          (negatifse 0)
    Pg    = Σ_h (D/24) · LFmax·PGRED(T)/K · ln( ((1−m)LFmax + Qe·K·I) / ((1−m)LFmax + Qe·K·I·e^{−K·LAI}) )
    LFmax = τ · CO2
    Rm    = Σ_h (1/24) · Q10^{(T−20)/10} · rm · (W − Wm)
    D = 2.593: 1 µmol/m²/s × 86 400 s × 30 g/mol = 2.592 g CH2O/m²/gün → saatlik toplamda D/24.

Yardımcı fonksiyonlar
    f_N(T)   S16 eş. 2: max(0, min(1, 0.25 + 0.025T, 2.5 − 0.05T))   (veya J91 Tablo 3)
    PGRED(T) J91 Tablo 3, doğrusal ara değer
    Qe(T)    S16 eş. 4: 0.084·(1 − 0.143·e^{0.0295(T−23)})          (veya J91 sabiti 0.0645)
    λ(Td)    kaynaklarda tanımlı değil → 1 (VARSAYIM)
    f_R(N)   S16 eş. 8: max(0.02, 0.18 − 0.0032N)
    f_F(Td)  S16 eş. 11: max(0, min(1, 0.0625(Td − Tmin)))         Tmin kaynakta yok (VARSAYIM 8 °C)
    g(Tday)  J99 eş. 8 + S16 eş. 12: max(0.09, min(1, 1 − 0.154(Tday − Tcrit)))
    D_F(Td)  S16 eş. 14: DFmax · max(0, min(1, 0.0714(Td − 9)))     DFmax J99 Tablo 4

Uygulama notları:
    - GRnet J99'daki gibi negatif olabilir (clip_negative_growth = false). true → J91'deki gibi 0'da kesilir.
    - dWf yalnız pozitif net büyümeden beslenir (J99 negatif GRnet durumunu tanımlamıyor).
    - dW/dt için alt sınır YOK; bitkisel kütle (W − Wf) eksiye düşerse "veg_mass_negative" bayrağı kalkar.
    - LAI, LAImax'ı aşmayacak şekilde kesilir (J99 eş. 4'ün ayrık adımdaki karşılığı).
"""

from __future__ import annotations

from dataclasses import asdict, dataclass
from typing import Dict

import numpy as np


# ---------------------------------------------------------------------------
# Yardımcı fonksiyonlar (numpy dizileriyle de çalışır)
# ---------------------------------------------------------------------------
def f_N(T, f: Dict) -> np.ndarray:
    T = np.asarray(T, dtype=float)
    if f.get("fN_source", "reduced_spreadsheet") == "tomgro_1991":
        return np.interp(T, f["fN_table_T"], f["fN_table_v"])
    v = np.minimum(1.0, np.minimum(f["fN_a"] + f["fN_b"] * T, f["fN_c"] - f["fN_d"] * T))
    return np.clip(v, 0.0, None)


def pgred(T, f: Dict) -> np.ndarray:
    return np.interp(np.asarray(T, dtype=float), f["pgred_table_T"], f["pgred_table_v"])


def quantum_efficiency(T, p: Dict) -> np.ndarray:
    f = p["functions"]
    T = np.asarray(T, dtype=float)
    if f.get("qe_source", "temperature") == "constant":
        return np.full_like(T, p["Qe"])
    return f["qe_a"] * (1.0 - f["qe_b"] * np.exp(f["qe_c"] * (T - f["qe_t0"])))


def lam(Td, f: Dict) -> float:
    return float(f["lambda_const"])


def f_R(N, f: Dict) -> float:
    return float(max(f["fR_min"], f["fR_a"] - f["fR_b"] * N))


def f_F(Td, f: Dict) -> float:
    return float(np.clip(f["fF_slope"] * (Td - f["fF_tmin"]), 0.0, 1.0))


def D_F(Td, p: Dict) -> float:
    f = p["functions"]
    return float(p["DFmax"] * np.clip(f["DF_slope"] * (Td - f["DF_t0"]), 0.0, 1.0))


def g_abort(Tday, Tcrit: float, f: Dict) -> float:
    return float(max(f["g_floor"], min(1.0, 1.0 - f["g_slope"] * (Tday - Tcrit))))


def canopy_pg_rate(I, T, C, LAI: float, p: Dict) -> np.ndarray:
    """J91 eş. 16: anlık brüt kanopi fotosentezi, 'gün boyu sabit kalsaydı' biriminde (g CH2O/m²/gün)."""
    I = np.asarray(I, dtype=float)
    T = np.asarray(T, dtype=float)
    LFmax = p["tau"] * np.asarray(C, dtype=float)
    a = (1.0 - p["m"]) * LFmax
    K = p["K"]
    Qe = quantum_efficiency(T, p)
    ratio = (a + Qe * K * I) / (a + Qe * K * I * np.exp(-K * LAI))
    return p["D"] * LFmax * pgred(T, p["functions"]) / K * np.log(ratio)


# ---------------------------------------------------------------------------
# Durum ve günlük adım
# ---------------------------------------------------------------------------
@dataclass
class TomgroState:
    N: float
    LAI: float
    W: float
    Wf: float
    Wm: float

    @classmethod
    def initial(cls, p: Dict) -> "TomgroState":
        i = p["init"]
        return cls(float(i["N"]), float(i["LAI"]), float(i["W"]), float(i["Wf"]), float(i["Wm"]))

    def as_dict(self) -> Dict[str, float]:
        return asdict(self)


def daily_climate_summary(I, T, C, interval_minutes: float, day_par_threshold: float = 0.0,
                          day_mask=None) -> Dict[str, float]:
    """Td = günün tüm kayıtlarının ortalaması; Tday = gündüz dönemindeki kayıtların ortalaması
    (J99 Tablo 1: 'average temperature during daytime hours').
    v2.2: gündüz dönemi dışarıdan verilebilir (day_mask; bkz. sera/climate_io.day_period_mask).
    Verilmezse eski tanım: gündüz = PAR > day_par_threshold."""
    I, T, C = (np.asarray(x, dtype=float) for x in (I, T, C))
    light = np.asarray(day_mask, dtype=bool) if day_mask is not None else I > day_par_threshold
    return {
        "Td": float(T.mean()),
        "Tday": float(T[light].mean()) if light.any() else float(T.mean()),
        "dli_mol_m2_d": float(I.sum() * interval_minutes * 60.0 / 1e6),
        "co2_mean": float(C.mean()),
        "par_mean": float(I.mean()),
    }


def step_day(s: TomgroState, I, T, C, p: Dict, interval_minutes: float, day_mask=None):
    """Bir günlük adım. Girdi: o günün iklim adımları (I: toplam PAR µmol/m²/s, T: °C, C: ppm).
    day_mask: gündüz dönemi (bool dizi, Tday için). None ise gündüz = PAR > day_par_threshold."""
    f = p["functions"]
    I, T, C = (np.asarray(x, dtype=float) for x in (I, T, C))
    clim = daily_climate_summary(I, T, C, interval_minutes, p.get("day_par_threshold", 0.0), day_mask)
    Td, Tday = clim["Td"], clim["Tday"]

    # Karbon: saatlik hesap, günlük toplam (J99 s.258)
    if p.get("photosynthesis_integration", "hourly") == "hourly":
        Pg = float(np.mean(canopy_pg_rate(I, T, C, s.LAI, p)))
        q10 = float(np.mean(p["Q10"] ** ((T - 20.0) / 10.0)))
    else:  # yalnız karşılaştırma için: günlük ortalama girdiler (yayında yok)
        Pg = float(canopy_pg_rate(clim["par_mean"], Td, clim["co2_mean"], s.LAI, p))
        q10 = float(p["Q10"] ** ((Td - 20.0) / 10.0))
    Rm = q10 * p["rm"] * (s.W - s.Wm)
    fR = f_R(s.N, f)
    GR = p["E"] * (Pg - Rm) * (1.0 - fR)            # J99 eş. 5: negatif olabilir (solunum > fotosentez)
    if p.get("clip_negative_growth", False):        # J91 yaklaşımı: arz/talep 0–1 arasında, kütle azalmaz
        GR = max(0.0, GR)

    # Düğüm: J99 eş. 1, saatlik f_N
    if p.get("node_rate_integration", "hourly") == "hourly":
        fN = float(np.mean(f_N(T, f)))
    else:
        fN = float(f_N(Td, f))
    dN = p["Nm"] * fN

    # LAI: J99 eş. 4
    if s.LAI < p["LAImax"]:
        a = np.exp(p["beta"] * (s.N - p["Nb"]))
        dLAI = p["rho"] * p["delta"] * lam(Td, f) * a / (1.0 + a) * dN
    else:
        dLAI = 0.0

    # Meyve: J99 eş. 7
    fF = f_F(Td, f)
    g = g_abort(Tday, p["Tcrit"], f)
    if s.N > p["NFF"]:
        # Meyveye yalnız pozitif net büyümeden pay verilir; GRnet < 0 iken meyve kütlesi azaltılmaz.
        # (J99 bu durumu tanımlamıyor — uygulama tercihi; kayıp eş. 9 ile bitkisel kütleden düşer.)
        dWf = max(0.0, GR) * p["alphaF"] * fF * (1.0 - np.exp(-p["nu"] * (s.N - p["NFF"]))) * g
    else:
        dWf = 0.0

    # Toplam kuru madde: J99 eş. 9–10 (ikisinin küçüğü)
    p1 = p["p1"] if s.LAI >= p["LAImax"] else 0.0
    dW = min(GR - p1 * p["rho"] * dN, dWf + (p["Vmax"] - p1) * p["rho"] * dN)   # J99 eş. 9–10, sınır yok

    # Olgun meyve: J99 eş. 11
    DF = D_F(Td, p)
    dWm = DF * (s.Wf - s.Wm) if s.N > p["NFF"] + p["KF"] else 0.0

    new = TomgroState(
        N=s.N + dN,
        LAI=min(s.LAI + dLAI, p["LAImax"]),
        W=s.W + dW,
        Wf=s.Wf + dWf,
        Wm=min(s.Wm + dWm, s.Wf + dWf),
    )
    light = (np.asarray(day_mask, dtype=bool) if day_mask is not None
             else I > p.get("day_par_threshold", 0.0))
    diag = dict(clim)
    diag["veg_mass_negative"] = bool(new.W - new.Wf < 0)
    diag.update({"Pg": Pg, "Rm": Rm, "GRnet": GR, "dN": dN, "dLAI": dLAI, "dW": dW, "dWf": dWf,
                 "dWm": dWm, "f_N": fN, "pgred_day": float(np.mean(pgred(T[light], f))) if light.any() else 0.0,
                 "f_R": fR, "f_F": fF, "g": g, "D_F": DF})
    return new, diag
