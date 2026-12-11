# Data — v2.2

v2.2 has no measured plant data. It accepts a **measured hourly climate file**:

| Column | Unit | Required |
|---|---|---|
| `timestamp` | ISO 8601 local time, e.g. `2020-03-01T13:00:00` | yes |
| `temperature_C` | °C | yes |
| `total_par_umol_m2_s` | µmol m⁻² s⁻¹ at plant level | yes |
| `co2_ppm` | ppm | no (constant `co2_default_ppm`, labelled as set-point) |
| `humidity_pct` | % | no |

Processing (`sera/climate_io.py`): duplicates removed; negative PAR set to 0; finer steps averaged to the simulation
step; coarser data rejected; gaps ≤ 3 steps filled linearly, longer gaps rejected; trimmed to whole days.
`examples/climate_example.csv` is 30 days of the synthetic baseline in this format.
