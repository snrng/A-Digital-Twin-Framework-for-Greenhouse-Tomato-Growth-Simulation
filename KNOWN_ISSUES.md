# Known issues — review of all versions (22 Oct 2026)

Review of v1.0–v3.1 after the external comments (GPT review of 21 Oct). Each item was checked against the raw data
or the code. **Nothing has been deleted or changed in the existing versions**; every item is marked for the next
version (**v3.2**) or later.

Status: **FIX** = wrong, must be corrected · **IMPROVE** = works, but can be done better · **DOC** = only the
documentation/labels need to change.
Severity: **H** changes a reported result or conclusion · **M** biases or adds noise to results · **L** minor.

## Status after v3.2 (22 Oct 2026)

The review below is kept unchanged. This table records what v3.2 did with each item. Details (files, functions,
reasons, old vs new numbers): [`versions/v3.2/docs/CHANGES_v3.2.md`](versions/v3.2/docs/CHANGES_v3.2.md).

| ID | v3.2 status | What was done |
|---|---|---|
| I-01 | **resolved → exploratory** | Two cohorts, both counter readings, flowers not used; 2022 moved to an exploratory stage (D33). v3.1 2022 numbers labelled invalid. The column meaning is still unconfirmed (ask the authors). |
| I-02 | **resolved** | Block-based gap filling; method per hour (D32). |
| I-03 | **resolved** | Anchored means over the same plants; n and n_measured recorded (D31). |
| I-04 | **resolved** | Station per season; Hoog climatology from 6464 only. |
| I-05 | **resolved** (labels) | "Estimated node count (from truss number)". Calibrating on nodes *and* trusses is unchanged (part of D20). |
| I-06 | **resolved** | Counted trusses (check: RMSE 0.44) and pruning date (3 Apr 2020) used. |
| I-07 | **resolved** (decision unchanged) | Checklist in data_checks §8; only Hoog 2019 PAR Top passes; light stays `reconstructed`. |
| I-08 | **open** | No sensor-to-zone map found for the 2020 zone sensors. |
| I-09 | **resolved** | Sensitivity ±4 initial nodes: stem unaffected, truss RMSE 0.5–1.8. |
| I-10 | documented | Yield marked "not evaluated" with the reason. |
| I-11 | **resolved** | Provenance columns on every observation; data-source table in app and report. |
| I-12 | **resolved** (labels) | Hoog seasons "re-evaluated, not blind"; transfer stated as a hypothesis (D34). |
| I-13 | **resolved** | Rate metrics added; rate NSE ≈ 0 for most variables. |
| I-14 | proposed | New criterion written in the config, not applied. The weakness showed up: the selection flipped to fn_j91 on a near-tie (D36). |
| I-15, I-16 | documented | In MODEL.md and the app text. |
| I-17, I-18 | kept | Assumptions A03–A05, A10. |
| I-19, I-20 | **resolved** | D21 reference corrected; v3.1 2022 numbers labelled invalid in the README. |
| **I-21** | **new, resolved, pending approval** | See section E. |

## A. Data layer (v3.0, v3.1)

| ID | Sev. | Status | Issue | Evidence | Affects | Proposed action |
|---|---|---|---|---|---|---|
| I-01 | H | FIX | **2022 observations are processed wrongly.** (1) Days 0–32 and days 47–60 are two *different* groups of 8 plants (A1, A5, B5… vs A3, A8, B3…), not one group with a re-marked stem segment. (2) `Plant/2022/Info.xlsx` defines "New leaves" and "New stem" as growth *since the last measurement*, but the code treats them as counters since day 0; the data fit neither reading cleanly (A1 "New stem" 10 → 43 → 115 cm). (3) "Flowers" = number of flowers, not trusses, so new nodes ≠ new leaves + new flowers. (4) Day 0 = 7 Jan 2022 is an assumption. | raw file; `Info.xlsx` rows 13–15 | v3.1 final-test numbers for 2022; D24, A19, A20 | Treat 2022 as **exploratory** (separate from the main results, with this reason); add a `cohort_id`; resolve the column meaning (test both readings, ask the authors). Keep the v3.1 2022 numbers in the reports, labelled "invalid — see I-01". |
| I-02 | M | FIX | **Temperature gap filling does more than documented.** `interpolate(limit=6, limit_direction="both")` fills 6 h from each side, so a 12 h gap is filled completely and longer gaps get 12 h of linear values. Hoog 2019: the gap is 144 h; 12 h were filled linearly and 132 h from neighbouring days, while the report suggests otherwise. | `sera/datasets/common.py: hourly_temperature`; quality.json hoog2019 | hoog2019 (small), hoog2018/xylem2020 (none or tiny) | Find gap blocks first; fill only blocks ≤ 6 h linearly; longer blocks with the neighbour-day method or exclude; record the method for every filled hour; show the 144 h gap in the report. |
| I-03 | M | FIX | **Means are taken over changing sets of plants.** Hoog 2018 stem length: n jumps between 17 and 102 from week to week (different subsets measured). 2021: 60 → 54 plants (destructive sampling); trusses on 13 Aug from 6 plants. 2020: 12 → 11 plants. The model is anchored at the start mean of *all* plants, then compared with means of other subsets. | `obs_hoog2018.csv` column n | stem-length and truss metrics, all seasons (Hoog 2018 most) | Compute each plant's change since the start, then average (or use plants measured on every date); weight dates by n. |
| I-04 | M | FIX / DOC | **RMI stations are mislabelled and mixed.** 2020 radiation is station 6464 (near Hoogstraten); 2021 and 2022 are 6447 (Uccle, ~20 km from Leuven). quality.json says "station 6464" for all. The Hoog radiation climatology mixes both stations. | RMI files, sheet "Info" and column `code` | light input labels; Hoog climatology (structure-only seasons) | Record the station per season; build the Hoog climatology from 6464 only or state the mix. |
| I-05 | M | DOC + IMPROVE | **2020 node numbers are derived (4 × truss + 10) but shown as "Nodes on main stem".** Calibrating Nm on nodes and n1 on trusses uses the same information twice. | app, plots, metrics tables | 2020 calibration fit (looks better than it is) | Rename to "Estimated node count (from truss number)"; calibrate on one of the two; use the independent 2020 counts in I-06 as a check. |
| I-06 | L | IMPROVE | **Unused information in `LAI_2020.xlsx`:** a "Prunning" flag (3 Apr 2020: pruning that week → explains the LAI drop from 5.3 to 4.2) and counted leaves and trusses on 4 dates (independent of the derived node numbers). | raw file | interpretation of 2020 LAI; independent truss check | Read these columns; mark the pruning date in LAI plots; compare counted trusses with the model. |
| I-07 | M | DOC + IMPROVE | **Inside light sensors were dismissed with a fixed "r < 0.9 = unreliable" wording.** Correlation is only an indicator. Units were not settled (2021 "TotalIradiation_top" reaches 1337, which is implausible as W m⁻² inside a greenhouse; "PAR_top" reaches only 212). | `tools/data_checks.py` §1 text; README | light-source decision (D15) | Reword; add an explicit light option `reconstructed` vs `measured` with a checklist (unit, sensor height, coverage, outliers, night values vs lamps); keep `reconstructed` until a channel passes. |
| I-08 | L | IMPROVE | **2020 had two temperature zones (~1 °C apart; 0.54 m stem difference in Šalagovič et al. 2025).** The model uses the central station for both zones and pools the plants. | paper §3.1; zone sensors exist (`hoog/Environment/T&RH/2020/G*.csv`) | 2020 calibration | Run the two zones separately with their own sensors. |
| I-09 | L | DOC | Assumptions without a check: Hoog initial nodes = 4 × truss + 10 (taken from the 2020 file); 2022 day 0. | — | Hoog/2022 start state | Keep in ASSUMPTIONS; add a sensitivity run. |
| I-10 | L | IMPROVE | Hoog yield per m² = mean cumulative yield per stem × 3.33 stems m⁻² (final density; extra stems start later). Not used yet. | `sera/datasets/hoog.py: _yield` | future yield validation | Revisit before any yield comparison; never call yield "validated". |
| I-11 | L | IMPROVE | Add provenance fields to every processed observation: source file, source column, measured/derived, unit, reference date, cohort, evaluation status, exclusion reason (leave unknown fields empty with a reason). | — | traceability | As proposed in the GPT review; also a "data sources" table per season in the app and report. |

## B. Evaluation method (v3.0, v3.1)

| ID | Sev. | Status | Issue | Affects | Proposed action |
|---|---|---|---|---|---|
| I-12 | H | DOC | **The final-test seasons are no longer blind.** Fixing I-01–I-03 changes how these seasons are processed after their results were seen. Without 2022 (I-01), the conclusion "the calibration does not transfer to another greenhouse" rests on 2021 alone (4–7 dates). | v3.1 conclusion | Label the re-run seasons "re-evaluated after data corrections, not blind"; state the conclusion as a hypothesis supported by 2021; do not tune the model on them again. |
| I-13 | M | IMPROVE | **NSE / R² / explained variance on cumulative curves (nodes, stem length) are inflated** by the trend (0.99 is easy). This also applies to the comparison with the paper's numbers. | all metric tables | Add metrics on increments (weekly growth rates) and on forecast errors after a given date. |
| I-14 | M | IMPROVE / DOC | **Selection score (D27):** relative RMSE is dominated by trusses (small mean in 2021), and the 13 Aug date (n = 6) weighs as much as dates with n = 57. The v3.1 selection stays as it was (rules were fixed). | v3.1 selection | Define a better criterion *before* the next selection: per-variable tables, normalise by the measured SD, weight by n. |
| I-15 | L | DOC | **L-system LAI option (v3.1) is a simplified version of the published rule:** no "top crop wire" condition, no leaf senescence, all new area goes to the youngest leaf. Its rejection says little about the idea itself. | D28 interpretation | Write "the simplified rule did not fit 2020 LAI"; improve the rule before testing again (leaf-number target, senescence). |
| I-16 | L | DOC | **The Šalagovič option uses their f_N only for nodes.** In the paper the same function also drives stem elongation; here internode growth stays on thermal time (Td − 10 °C). The equation form was read from a PDF with broken layout; its plateau (19.7–28 °C) matches the paper's text. | fn_sal results | State this; check eq. 2 visually in the paper. |

## C. Earlier versions (v1.0–v2.2)

| ID | Sev. | Status | Issue | Proposed action |
|---|---|---|---|---|
| I-17 | L | DOC | Known source gaps stay: λ(Td) = 1, Tmin in f_F = 8 °C, Vmax from Avignon (v2.0+). | Keep in ASSUMPTIONS (A03–A05). |
| I-18 | L | DOC | v2.2 climate files: time-zone information is dropped (wall-clock time used). | Keep (A10). |
| — | — | — | No other errors found in v1.0–v2.2: the v1 regression to the original code, the v2.1 review fixes and the v2.2 input layer were re-checked by their tests. | — |

## D. Documentation consistency

| ID | Sev. | Status | Issue | Proposed action |
|---|---|---|---|---|
| I-19 | L | DOC | D21 in `docs/DECISIONS.md` (v3.1) refers to a test renamed in v3.1 (`test_held_out_seasons_not_evaluated` → `test_final_test_seasons_not_in_default_evaluation`). | Update in v3.2. |
| I-20 | L | DOC | v3.1 README and app texts present the 2022 final-test numbers as valid. | Add "invalid — I-01" next to them in v3.2 (do not remove). |

## E. Found while making v3.2

| ID | Sev. | Status | Issue | Evidence | Affects | Action in v3.2 |
|---|---|---|---|---|---|---|
| I-21 | H | FIX | **Typing errors in "Highest truss".** Hoog 2018: three plants have 70 on the start date (true value ~11), which raised the start mean from 10.6 to 12.4 and the derived initial node number. Hoog 2019: 35 records with a dropped digit (10 → "1", 20/21 → "2"). xylem 2020: one record (21 → "2" → 22 on 17 Jul). Found because the I-03 averaging made the start-date error visible as ±2–3 truss zigzags. | raw files; `tools/data_checks.py` §9 | Hoog truss results (v3.0–v3.1), the 2020 calibration (slightly) and through it the selection | Counter rule (D35, pending approval): values > 3 above both neighbours or > 3 below the plant's earlier maximum are removed; the same records for any tolerance 3–6. Stem elongations > 60 cm after 6-day intervals (3 records, Hoog 2018 row 16) are noted but not removed. |

## Suggested order for v3.2 (as planned before v3.2)

1. I-02, I-03, I-04 (data processing fixes) → rebuild all seasons.
2. I-01 (2022 exploratory) and I-11 (provenance fields, data-source table).
3. I-05, I-07, I-12, I-19, I-20 (labels and wording).
4. I-13 (increment metrics) and I-14 (criterion for any future selection).
5. Later: I-06, I-08, I-15, I-16, I-10.


## F. Found while starting v4.0 (1 Dec 2026)

| ID | Sev. | Status | Issue | Evidence | Affects | Proposed action |
|---|---|---|---|---|---|---|
| I-22 | M | FIX → **resolved in v4.0** (approved 2 Dec 2026; v3.2 unchanged) | **After LAImax the L-system leaf list collapses to one leaf.** In `structure.derive` (lai_mode = "tomgro"), `prune_to_lai` removes the oldest leaf whole, then `leaf_area_step` gives the missing area to the youngest leaf, so area moves from the bottom to the top leaf every day. 2020 (selected model): 27 leaves on 13 Mar → 1 leaf of 1.50 m² from about 16 Apr to the end. | `versions/v4.0/docs/V4_BLOCK1.md`; test `test_after_laimax_the_v32_leaf_rule_is_flagged` | per-leaf areas, leaf count, 2D drawing, all 3D geometry after LAImax. **Not** nodes, trusses, stem length or LAI (v3.2 metrics unchanged). | Prune whole oldest leaves only while the rest still covers the target; take the remaining excess from the oldest leaf (partial senescence). Done in v4.0: `structure.prune_to_lai_partial`, setting `leaf_prune_rule = "partial"` (old rule: `"whole_leaf"`). 2020: 13–14 leaves of ~0.1 m² all season; nodes, trusses, stem length, LAI and all v3.2 metrics unchanged (tests). |
| I-23 | L | IMPROVE (open) | **Youngest leaves are the largest.** The L-system gives each leaf the LAI produced while it is the youngest leaf (MODEL.md, leaf-area table); leaves have no expansion with age, so the top of the plant carries the biggest leaves. Real tomato leaves expand over several weeks, so the top leaves are small. | v4.0 3D plants (MuJoCo, 17 Jul 2020) | per-leaf areas and the 3D/2D drawing; **not** LAI, nodes, trusses, stem | Add leaf expansion by thermal age (e.g. logistic, like internodes) while keeping ρ·ΣA = LAI; check against leaf-size data (e.g. TomatoWUR) before using. Not done for the mid-report. |
