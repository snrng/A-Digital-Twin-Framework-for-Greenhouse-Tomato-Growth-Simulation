# Part B — Research for the next model versions (v5.x): checklist

Project: greenhouse tomato growth (reduced TOMGRO + L-system) → 3D plant → MuJoCo. Created 2 Dec 2026.
Scope: what the **mid-report Part B** must contain, and the research tasks behind it. **No code changes** belong here;
v4.0 is frozen (fixes only). Implementation starts in v5.0.

Legend: `[x]` done and checked (2 Dec 2026) · `[ ]` to do · **D** = from data · **L** = from literature ·
**A** = assumption (must be labelled in the report) · **M** = from your own calibrated model.

---

## 0. Rules for writing Part B

- [ ] Use the words *found, available, planned, will be tested*. Never *implemented, shows, validated* in Part B.
- [ ] Every number in Part B has a source tag: **D** (file + "unprocessed, descriptive"), **L** (paper + figure/table),
      **M** (v3.2/v4.0 output) or **A** (stated assumption).
- [ ] Keep Part B separate from Part A (v1–v4 results) and from the cultivar section.
- [ ] Do not reproduce figures from papers (copyright); cite them ("see Fig. 6 in Bastien et al. 2013").
- [ ] End Part B with the v5.x version plan (section 9) and the open questions for the advisor (section 10).

---

## 1. Gap analysis — why v4.0 is not enough (write this first)

| # | Gap in v4.0 | Consequence | Section |
|---|---|---|---|
| G1 | TOMGRO gives W, Wf, Wm per m² only; no mass per organ | MuJoCo plant has no weight → cannot droop; CO₂/light invisible in 3D | 2 |
| G2 | Leaves never expand with age (KNOWN_ISSUES I-23) | Largest leaves at the top of the plant | 3 |
| G3 | Stem radius, angles, petiole/truss lengths are illustrative | Geometry not data-based | 4 |
| G4 | Plant is static; no posture control | No drooping, no gravitropism | 5, 6 |
| G5 | Fruit spheres have fixed count and size | Fruit not linked to model fruit mass | 2.4 |

- [ ] Write one short paragraph per gap (what, why it matters for a robotics simulation, which section solves it).
- [ ] State what is **out of scope**: turgor / plant water status (decided 2 Dec 2026: dropped — reduced TOMGRO has
      no water balance and does not use humidity), runtime growth inside MuJoCo, robot interaction.

---

## 2. Organ masses (target version v5.0)

### 2.1 Literature
- [x] **L** Heuvelink (1996), TOMSIM partitioning: dry matter distributed by organ **sink strength** = potential growth
      rate; individual trusses distinguished; truss sink strength a function of development stage; truss development
      rate depends on temperature only. (Heuvelink 1996, *Annals of Botany* 77:71–80.)
- [x] **L** Heuvelink & Bertin (1994): TOMSIM and TOMGRO both distribute dry matter by relative sink strengths →
      the approach is compatible with your TOMGRO. (*J. Hort. Sci.* 69(5):885–903.)
- [x] **L** Heuvelink (1996) thesis: at the end of most experiments 54–60 % of dry matter went to fruits; leaf : stem
      dry weight ≈ 7 : 3 (use only as a plausibility check).
- [ ] Read the TOMSIM vegetative-unit definition (one vegetative unit = 3 leaves + stem between trusses) and the
      potential truss growth curve; write down the equations you would use.
- [ ] Decide: TOMSIM curve **or** an empirical fruit-growth curve fitted to `Fruit_2020` (2.3). Note the choice as a
      decision.

### 2.2 How it fits the current model (design, no code)
- [ ] TOMGRO keeps computing totals (W, Wf, Wm per m²) — **unchanged**, so v3.2 calibration stays valid.
- [ ] Each day: split the growth of Wf over trusses by age-dependent sink strength; split vegetative growth over
      leaves and stem segments. The L-system already stores the thermal age of every truss and leaf (**M**).
- [ ] Closure rule (to test in v5.0): Σ organ dry mass × ρ = TOMGRO total, every day (same idea as ρ·ΣA = LAI).
- [ ] Fresh mass for MuJoCo = dry mass / dry-matter fraction (fruit and leaf separately, 2.3).

### 2.3 Your own data — check before use
Dataset X = *Model prediction of xylem water potential in growing tomato plant…* (Šalagovič et al., Mendeley).
Dataset H = *Microclimate monitoring in commercial tomato greenhouse production…* (Šalagovič et al., Mendeley).

| | File | Content (from Info sheets) | Quick look, unprocessed (2 Dec 2026) | Use |
|---|---|---|---|---|
| [x] | X `Plant/2020/LA_2019.xlsx` | per leaf: length, width, area (cm²), fresh mass (g); side, plant, leaf no. | 446 leaves, 20 plants, 3 dates (1 Mar, 13 Jul, 17 Jul 2019); 339 with mass; median ≈ 0.045 g fresh/cm² | leaf fresh mass from area; leaf-size profile (section 3) |
| [x] | X `Plant/2021/LA_2021.xlsx` | per leaf: fresh, dry weight, area (m²) | 51 leaves, 13 plants, days 46–85; area/dry mass median ≈ 0.039 m² g⁻¹; dry matter ≈ 8.4 % | leaf dry matter fraction, SLA |
| [x] | X `Plant/2021/Leaves_2021.xlsx`, `Stem_2021.xlsx` | destructive leaf and stem fresh/dry weight | days 46–120, 3–4 plants/date; **noisy** (leaf mass peak at day 71) | leaf : stem split (only after cleaning) |
| [x] | X `Plant/2020/Fruit_2020.xlsx` | fruit diameter, fresh, dry weight vs days after anthesis (DAA) | DAA 14–72, ~24 fruits/date; dry/fresh median 0.054 (n = 166) | fruit growth curve; fruit size from age; checks your 0.055 |
| [x] | H `PlantData/Yield_2018.xlsx`, `Yield_2019.xlsx` | fresh weight and fruit count of every harvested truss | 2018: 3461 trusses, 4.8 fruits/truss, ≈ 140 g/fruit; 2019: ≈ 158 g/fruit | fruits per truss; harvest truss mass (check) |
| [ ] | H `PlantData/Quality_2020.xlsx` | individual fruit weight per truss | not opened | fruit mass distribution |

- [ ] For each file: confirm units, plant IDs, dates, which season/greenhouse, cultivar from the metadata/paper.
- [ ] `Fruit_2020`: check the DW / FW columns (stored as fractions or %?) and Zone 1 vs 2.
- [ ] `Leaves/Stem_2021`: find out why leaf mass drops after day 71 (pruning? subset of leaves?) before using it.
- [ ] Count **plants** and **organs** separately in every table (repeated leaves of one plant ≠ independent plants).
- [ ] Record each decision (keep/exclude/clean) in a data-decision list, like `docs/DECISIONS.md`.

### 2.4 Fruit geometry (fixes gap G5)
- [ ] Fruit diameter vs DAA from `Fruit_2020` (**D**) → sphere size from truss age, instead of the fixed 2.5 cm (**A**).
- [ ] Fruits per truss: mean ≈ 4.8 from `Yield` (**D**) instead of the fixed 4 (**A**).
- [ ] Truss age in DAA needs a link from the L-system thermal age (**M**) → anthesis; write the assumption down.

### 2.5 Assumptions that will remain (list them in the report)
- [ ] Leaf and stem dry-matter fractions (from small samples, young plants).
- [ ] Sink-strength curve parameters (TOMSIM literature, not fitted to Hoogstraten).
- [ ] Data from Leuven / Hoogstraten seasons applied to the 2020 model plant.

### 2.6 How v5.0 will be checked (write as plan)
- [ ] Closure: Σ organ masses = TOMGRO totals (exact, automated test).
- [ ] v3.2 metrics unchanged (nodes, stem, trusses, LAI) — automated tests.
- [ ] Plausibility: fruit share of total dry mass vs 54–60 % (Heuvelink); harvested truss mass vs `Yield` (**D**).

---

## 3. Leaf expansion — KNOWN_ISSUES I-23 (target v5.1)

- [x] **D** `LA_2019`: mean leaf area by leaf number rises from ≈ 0.017 m² (leaf 1) to a plateau ≈ 0.1 m² from leaf
      8–10 on (all three dates) — unprocessed, descriptive.
- [ ] **Confirm the leaf numbering direction** (is leaf 1 the youngest/top?) in the paper or with the authors. The
      Info sheet only says "leaf number". Everything in this section depends on it.
- [x] **M** v4.0 plateau check: after the I-22 fix the model plant has 13–14 leaves of ≈ 0.1 m² — similar order of
      magnitude (descriptive cross-check, not validation).
- [ ] Choose the expansion function: logistic in thermal age, like the internodes (`internode_a50`, `internode_s`).
- [ ] Constraint to keep: ρ · Σ leaf area = TOMGRO LAI every day (same rule as now).
- [ ] Check plan: fitted curve vs `LA_2019` profile (D); v3.2 metrics unchanged (tests).
- [ ] Optional: `Length`, `Width` in `LA_2019` → leaf length/width ratio for the 3D leaf shape (replaces the
      illustrative aspect 0.3).

---

## 4. Geometry parameters from data (can go with v5.0/v5.1)

- [x] **D** Stem diameter, X `Growth_2020`: 392 values, median ≈ 10.4 mm (v4.0 uses 12 mm, **A**).
- [x] **D** X `Plant_2023/2024`: diameter in the middle / at the bottom of the leafy part; stem length per 5 leaves;
      stem length; number of leaves (few dates, comma-separated values in cells — needs parsing).
- [ ] Replace the illustrative stem radius by the data value; note season/greenhouse difference.
- [ ] **TomatoWUR** (cultivar section): internode diameter, leaf angle, phyllotactic angle (described in the
      publication; **not downloaded / not verified**). If accessible: leaf angles → check of the settled posture (6.5).

---

## 5. Gravitropism — AC model (target v5.3, stretch goal)

### 5.1 Literature (read and noted)
- [x] **L** Bastien, Bohr, Moulia & Douady (2013), *PNAS* 110(2):755–760 — AC model:
      ∂C/∂t = −β·A − γ·C (graviception β, proprioception γ; A = local angle to vertical, C = curvature).
      Convergence length L_c = γ/β; bending number **B = L_gz / L_c** controls the response (mode 0: does not reach
      vertical; mode 1: overshoots once; mode 2: S-shape). Transitions at B ≈ 2.8 and 3.9 (model).
- [x] **L** Supporting information: tilting experiments (organ clamped horizontal, in the dark); 5 replicates per
      species except wheat (30) and Arabidopsis (15); B from L_gz (growth-zone length) and L_c (exponential fit
      of the final shape).
- [x] **L** Tomato stem: **only B and mode**, shown as points in Fig. 6 (no table). Read from the figure:
      **B ≈ 3.3–4.7, mode 1** (n = 5). β and γ fitted separately only for Arabidopsis, wheat, poplar.
- [x] **L** Bastien, Douady & Moulia (2014), *Front. Plant Sci.* 5:136 — AC model with elongation growth
      (relevant: your internodes elongate).
- [x] **L** Bastien, Douady & Moulia (2015), *PLoS Comput. Biol.* 11(2):e1004037 — adds phototropism (optional).
- [x] No dataset linked to the paper or its supporting information.

### 5.2 Parameters (write as a table in the report)
| Quantity | Value / source | Tag |
|---|---|---|
| B | ≈ 3.3–4.7 (Fig. 6, read from the figure) | **L** |
| L_gz | top internodes still elongating (logistic internode curve, calibrated 2020) | **M** |
| γ (or straightening time) | not available for tomato → assumption + sensitivity (e.g. ~1 day vs ~3 days) | **A** |
| β | = B · γ / L_gz | derived |

- [ ] Compute L_gz from the v3.2/v4.0 internode curve (which internodes have φ(age) clearly below 1).
- [ ] Define the sensitivity range for γ before implementing.

### 5.3 Data actions
- [ ] Email the authors (R. Bastien, B. Moulia, INRAE) asking for the tomato tilting data (B, M per plant; kinematics
      if available). Mention it is for a bachelor project and will be cited.
- [ ] Optional (advisor decision): own tilting test — a few young tomato plants, tilted horizontal in the dark,
      photo every 30–60 min for ~24 h; L_gz and L_c from the final shape (SI sections S2.2–S2.5).

### 5.4 Scope statements for the report
- [ ] The paper tested **young free-standing** stems; the high-wire main stem is held by twine → apply to the young
      top (and possibly petioles/trusses), not presented as validated for the whole crop.
- [ ] **Gravitropism ≠ drooping**: gravitropism = active bending through growth (rest shape updated daily, Python);
      drooping = passive bending under weight (MuJoCo physics, section 6).

---

## 6. Mechanics in MuJoCo (target v5.2)

- [ ] Structure: main stem = chain of bodies; petioles and trusses = child bodies on **hinge** joints (1 rotation:
      up/down). Ball joints only if hinges cannot reproduce measured posture (3× more parameters).
- [ ] Joint parameters: MuJoCo `stiffness`, `damping`, `springref` (rest angle). Source: literature if found;
      otherwise **A**, with sensitivity.
- [ ] **Twine support**: connect the stem top to a wire above the row (otherwise a 3 m jointed stem collapses).
- [ ] Masses from section 2 (fresh mass); collision on only where needed later (robot).
- [ ] Daily procedure: build the plant for day *d* (`MjSpec` can edit and recompile a model), copy the previous joint
      angles, run with high damping until static, keep the settled pose.
- [ ] Limitation to state: elastic joints spring back; real organs keep part of the bending (growth fixes curvature).
- [ ] Check plan: settled leaf angles vs TomatoWUR leaf angles (if available) — first real geometric evaluation.
- [ ] Expected result to describe: with masses, CO₂/light change fruit load → visible drooping (closes the v4.0
      "CO₂ invisible" limitation).

---

## 7. Environmental coupling (decision record)

- [x] Daily update of structure (as now); photosynthesis stays hourly inside TOMGRO.
- [x] Temperature drives structure (nodes, internodes, trusses) — unchanged.
- [x] Light and CO₂ act through mass only (via section 2).
- [x] Turgor / water status **dropped** from the final-project scope (no water balance in reduced TOMGRO). Water
      potential and transpiration data exist in dataset X (2022–2024) — mention as future possibility only.
- [ ] One-way coupling: growth → masses → posture. No feedback from MuJoCo to growth (state why: keeps the v3.2
      calibration valid).

---

## 8. Cultivar question (your own section — keep separate)

- [ ] Do not mix with Part B results. Hoogstraten 2018–2020 = one cultivar (Merlice on Maxifort), not multi-cultivar.
- [ ] Leuven seasons: cultivar not confirmed in the files checked — mark "unconfirmed".
- [ ] For TomatoWUR / WUR dwarf / FSPM paper: separate "described in publication" from "checked in downloaded files".

---

## 9. v5.x version plan (put this table in the report)

| Version | Change | Main source | Acceptance checks |
|---|---|---|---|
| v5.0 | Organ masses (dry + fresh), fruit size and count from data | TOMSIM (L) + X/H data (D) | Σ organs = TOMGRO totals; v3.2 metrics unchanged; fruit share plausible |
| v5.1 | Leaf expansion with age (I-23); data-based stem diameter, leaf shape | `LA_2019`, `Growth_2020` (D) | ρ·ΣA = LAI; profile vs `LA_2019`; v3.2 metrics unchanged |
| v5.2 | Jointed plant, twine support, passive drooping | MuJoCo joints (A/L) | static settle; no collapse; leaf angles vs TomatoWUR if available |
| v5.3 | Gravitropism (AC model) in the young top | Bastien et al. 2013/2014 (L), L_gz (M), γ (A) | mode-1 behaviour for B ≈ 3.3–4.7 in a virtual tilt test; sensitivity to γ |

- [ ] Each version: copy the previous folder, one change, tests, CHANGELOG, pause for review (your rule).
- [ ] Order may change after the research (e.g. v5.1 before v5.0) — record the reason.

---

## 10. Open questions for the advisor

- [ ] Is gravitropism the main goal, or is "posture of leaves and trusses" (drooping + recovery) enough?
- [ ] Is a small tilting experiment possible (plants, dark room, camera)?
- [ ] Which data to prioritise: TomatoWUR angles, or the authors' tomato tilting data?
- [ ] Is MuJoCo (instead of Gazebo) acceptable for the final project? (Confirmed: suggested, not required.)
- [ ] Should the final project include a greenhouse scene with several plants (v4.0 live greenhouse as basis)?

---

## 11. References for Part B (check each in the original before citing)

- Bastien R., Bohr T., Moulia B., Douady S. (2013). Unifying model of shoot gravitropism reveals proprioception as a
  central feature of posture control in plants. *PNAS* 110(2):755–760. (+ Supporting Information)
- Bastien R., Douady S., Moulia B. (2014). A unifying modeling of plant shoot gravitropism with an explicit account of
  the effects of growth. *Front. Plant Sci.* 5:136. doi:10.3389/fpls.2014.00136
- Bastien R., Douady S., Moulia B. (2015). A unified model of shoot tropism in plants: photo-, gravi- and
  propio-ception. *PLoS Comput. Biol.* 11(2):e1004037. doi:10.1371/journal.pcbi.1004037
- Heuvelink E. (1996). Dry matter partitioning in tomato: validation of a dynamic simulation model.
  *Annals of Botany* 77(1):71–80.
- Heuvelink E. (1996). *Tomato growth and yield: quantitative analysis and synthesis.* PhD thesis, Wageningen.
- Heuvelink E., Bertin N. (1994). Dry-matter partitioning in a tomato crop: comparison of two simulation models.
  *J. Hort. Sci.* 69(5):885–903.
- Jones J.W., Kenig A., Vallejos C.E. (1999). Reduced state-variable tomato growth model. *Trans. ASAE* 42(1):255–265.
- Šalagovič et al. — dataset X (xylem water potential) and dataset H (microclimate monitoring), Mendeley Data;
  Frontiers in Horticulture doi:10.3389/fhort.2024.1425285 (Hoogstraten: Merlice on Maxifort).
- MuJoCo (Google DeepMind), version 4.1.0 used in v4.0.
- Optional background: Sarlikioti et al. (2011) tomato FSPM and light (*Annals of Botany*); Chen et al. (2014) dynamic
  tomato FSPM under temperature regimes.
