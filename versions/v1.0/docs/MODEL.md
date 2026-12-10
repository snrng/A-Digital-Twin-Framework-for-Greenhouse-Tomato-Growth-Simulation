# Model description — v1.0

Data flow (one way): **synthetic climate → height growth → L-system structure**.

## 1. Climate (`sera/environment.py`)

Hourly synthetic series (from the original repository; same random-number order, so the original numbers are
reproduced with the same seed):

| Variable | Form |
|---|---|
| PAR (µmol m⁻² s⁻¹) | `max_par · sin(π(h − 6)/12)^1.5` between 06:00 and 18:00, else 0; + noise (also at night) |
| Temperature (°C) | `base_temp + amplitude · sin(2π(h − 8)/24)` + noise |
| Humidity (%) | `base_humidity − 2.2 (T − base_temp)` + noise, clipped 30–95 |
| CO₂ (ppm) | daytime `base_co2 − 150 sin(π(h − 6)/12)`, night `base_co2 + 50`; + noise |

## 2. Height growth (`sera/growth.py`)

```
dh/dt = r_max · f_T(T) · (w·f_I(I) + (1 − w)) · f_CO2(C) · f_RH(RH) · max(0.01, 1 − h/h_max)
```

| Factor | Form | Default parameters |
|---|---|---|
| f_T | trapezoid: 0 below T_base and above T_max, 1 between T_opt,min and T_opt,max | 10, 18, 26, 38 °C |
| f_I | Michaelis–Menten I/(I + K) | K = 350 µmol m⁻² s⁻¹ |
| light term | w·f_I + (1 − w) | w = 0.6 (growth continues at 40 % at night) |
| f_CO2 | 1 + 0.35 (C − 400)/600, clipped 0.5–1.4; 0.2 below 200 ppm | |
| f_RH | 1 inside 60–80 %, falls linearly outside, floor 0.3 | |
| logistic | max(0.01, 1 − h/h_max) | h_max = 200 cm |
| r_max | potential growth | 2.8 cm/day; h₀ = 5 cm |

Every factor is logged hourly so that the limiting factor can be identified.

## 3. Structure (`sera/structure.py`)

- L-system: axiom `X`, rules `X → F[+X][-X]FX`, `F → FF`, branching angle 25°.
- **Continuous stage** s = piecewise-linear function of height (anchors 0, 20, 60, 120, 200 cm → 0–4).
- The string is expanded ⌈s⌉ times; each symbol remembers its generation k. Segment length × maturity
  m = clip(s − (k − 1), 0, 1), so the newest generation grows in gradually.
- The geometry is scaled so that its top equals the simulated height (cm).
- Leaf colour shows the mean environmental multiplier of the last 3 days (visual indicator only).

## 4. What the model is not

A height model: no biomass, carbon balance or organ partitioning; the structure does not affect growth; the climate
is synthetic; nothing is validated against measurements.
