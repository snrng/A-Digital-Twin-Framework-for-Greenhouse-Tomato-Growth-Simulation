# v2.0 — historical snapshot

This folder is the first TOMGRO version exactly as it was before the external review, kept so that the review
fixes can be checked. **Use v2.1 or later for results.** Its user interface is in Turkish (the English-UI rule was
introduced afterwards).

Problems in this version, all fixed in v2.1 (`../v2.1/`, CHANGELOG):

1. Random noise made night PAR > 0, so about 49 % of night hours counted as daytime (Tday about 2 °C too low).
2. The L-system string was only displayed; the geometry was computed directly.
3. Trusses were added on leaf nodes (8, 11, 14, …) instead of occupying their own nodes (8, 12, 16, …).
4. `dW = max(dW, dWf)` and GRnet ≥ 0 hid respiration losses.
5. Leaves were pruned to a fixed number from day 33, while the model's leaf loss starts only at LAImax.
6. The comparison with the paper was presented as validation.
