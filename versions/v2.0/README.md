# Sera Prototipi v2 — reduced TOMGRO + domates L-system

Sentetik sera iklimi → **reduced TOMGRO** (Jones, Kenig & Vallejos 1999) → **domates L-system**.

- v1'deki tek boy denkleminin yerinde, sera domatesi için yazılmış 5 durumlu bir büyüme modeli var.
- Genel fraktal L-system'in yerinde, organ yaşları derece-gün ile ilerleyen bir domates mimarisi var.
- Parametreler ve denklemler üç kaynakla tek tek karşılaştırıldı; ayrıntısı **`DOGRULAMA.md`** dosyasında.

---

## Hızlı başlangıç

```bash
cd greenhouse_thesis/versions/v2.0
python -m venv .venv
# Windows: .venv\Scripts\activate      macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt

streamlit run app.py                     # arayüz -> http://localhost:8501
python run_experiments.py                # results/ altına CSV + PNG + rapor_v2.html
python validation/gainesville_1994.py    # Jones (1999) Şekil 1 ile yaklaşık karşılaştırma
python -m pytest -q                      # 61 test
```

- **Gereksinim:** Python 3.9+ (3.11+ önerilir); numpy, pandas, matplotlib, streamlit.
- **Yedek plan:** `results/rapor_v2.html` kurulum gerektirmeden her tarayıcıda açılır.

---

## Model

### Büyüme — `sera/tomgro.py`

**Kaynak kısaltmaları:**
- **J99:** Jones, Kenig & Vallejos (1999)
- **J91:** Jones ve ark. (1991)
- **S16:** Shamshiri ve ark. (2016). Jones'un reduced model Excel dosyasının Simulink'e aktarımı.

```
dN/dt   = Nm · f_N(T)              f_N saatlik hesaplanıp günlük toplanır          J99 eş. 1
dLAI/dt = ρ·δ·λ(Td) · e^{β(N−Nb)} / (1 + e^{β(N−Nb)}) · dN/dt   (LAI ≤ LAImax)  J99 eş. 4
dWf/dt  = GRnet · αF · f_F(Td) · (1 − e^{−ϑ(N−NFF)}) · g(Tday)    (N > NFF)     J99 eş. 7
dW/dt   = min( GRnet − p1·ρ·dN/dt , dWf/dt + (Vmax − p1)·ρ·dN/dt )             J99 eş. 9–10
dWm/dt  = D_F(Td) · (Wf − Wm)                                     (N > NFF+κF)  J99 eş. 11
GRnet   = E · (Pg − Rm) · (1 − f_R(N))                                          J99 eş. 5
Pg      = Σ_saat (D/24) · LFmax·PGRED(T)/K · ln( ((1−m)LFmax + Qe(T)·K·I) /
                                                  ((1−m)LFmax + Qe(T)·K·I·e^{−K·LAI}) ),  LFmax = τ·CO2   J91 eş. 16–17
Rm      = Σ_saat (1/24) · Q10^((T−20)/10) · rm · (W − Wm)                       J99 eş. 6
```

**Yardımcı fonksiyonlar:**

| Fonksiyon | Biçim | Kaynak |
|---|---|---|
| f_N(T) | max(0, min(1, 0.25 + 0.025T, 2.5 − 0.05T)) | S16 eş. 2 |
| PGRED(T) | J91 Tablo 3; 28 → 35 °C arasında 1'den 0'a | J91 |
| Qe(T) | 0.084·(1 − 0.143·e^{0.0295(T−23)}) | S16 eş. 4 |
| f_R(N) | max(0.02, 0.18 − 0.0032N) | S16 eş. 8 |
| f_F(Td) | max(0, min(1, 0.0625(Td − Tmin))) | S16 eş. 11; Tmin kaynakta yok, 8 °C varsayıldı |
| g(Tday) | max(0.09, min(1, 1 − 0.154(Tday − T_crit))) | J99 eş. 8, S16 eş. 12 |
| D_F(Td) | D_Fmax·max(0, min(1, 0.0714(Td − 9))) | S16 eş. 14 |
| λ(Td) | 1 | Hiçbir kaynakta tanımlı değil; varsayım |

- **Parametreler:** Jones (1999) Gainesville seti (Tablo 4); fotosentez sabitleri Jones (1991) Tablo 1.
- **Güvenlik sınırları:** Uygulamaya özgü, kaynaklarda yok: dW/dt ≥ dWf/dt, LAI ≤ LAImax, Wm ≤ Wf.

### Yapı — `sera/structure.py`

```
Modüller : A (apeks), I(k,a) boğum arası, L(k,a) yaprak, T(j,a,wf,wm) salkım     a: yaş (°C·gün)
p1       : tüm yaşlar her gün ΔTT = max(0, Td − 10 °C) kadar artar
p2       : floor(N) arttıkça  A → I(n,0) L(n,0) [T(j,0,0,0)]? A
           salkım: n == n1 (8) veya (n − n1) mod s (3) == 0
Organ    : φ(a) = 1/(1+e^{−(a−a50)/s});  ℓ_I = ℓmax·φ(a);  A_L = c·φ(a)
LAI      : c = LAI / (ρ · Σ φ(a_k))   → yapıdaki yaprak alanı × ρ = TOMGRO LAI
Boy      : H = Σ ℓ_I(a_k)              → boy artık modelin çıktısı
Meyve    : Wf/ρ yaşa göre salkımlara; Wm/ρ en alttaki salkımdan doldurulur (görsel kural)
```

Yeni organların ne zaman oluşacağını TOMGRO'daki N belirler; bağlantı tek yönlüdür.

---

## Doğrulama

**1. Kaynaklarla satır satır karşılaştırma** (`DOGRULAMA.md`). İlk sürümde şunlar yanlıştı ve düzeltildi:
- D_Fmax (0.04 → 0.08)
- E (0.717 → 0.70)
- Başlangıç LAI ve W (0.06 / 5 → 0.006 / 0.28)
- f_N'nin saatlik hesaplanması
- PGRED (28 °C üstü düşüş)
- f_R
- g tabanı (0.09)
- Qe(T)

**2. Jones (1999) Gainesville 1994 deneyinin yaklaşık yeniden üretimi** (`validation/gainesville_1994.py`). İklim, makaledeki özetlerden kuruldu.

| İşlem | LAI | W | Wf | Wm |
|---|---:|---:|---:|---:|
| Serin | −3 % | +6 % | +3 % | −9 % |
| Ilık | +18 % | +23 % | +9 % | +6 % |
| Sıcak | +53 % | +2 % | −59 % | −56 % |

- Fark, makaledeki simüle eğriyle karşılaştırmadır.
- Serin işlemde dört değişken de ±%10 içinde; testlerde kalıcı olarak duruyor.
- Sıcaklık arttıkça LAI fazla tahmin ediliyor. Bu, tanımı bulunmayan λ(Td) ile tutarlı.

---

## Sonuçlar (varsayılan: 120 gün, tohum 42, sentetik iklim)

| Senaryo | N | W (g/m²) | W farkı | Wm (g/m²) | Wm farkı | Taze verim (kg/m²) | Boy (cm) | v1 boy farkı |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Referans (22 °C, 850 PAR, 800 ppm) | 54 | 1066 | — | 428 | — | 7.8 | 406 | — |
| Serin (16 °C) | 45 | 904 | −15 % | 128 | −70 % | 2.3 | 323 | −15 % |
| Sıcak (28 °C) | 58 | 347 | −67 % | 47 | −89 % | 0.9 | 447 | −17 % |
| Düşük ışık (425 PAR) | 54 | 605 | −43 % | 244 | −43 % | 4.4 | 406 | −4 % |
| Yüksek ışık (1100 PAR) | 54 | 1289 | +21 % | 517 | +21 % | 9.4 | 406 | +2 % |
| Sıcak + düşük ışık | 58 | 190 | −82 % | 26 | −94 % | 0.5 | 447 | −20 % |
| CO₂ 400 ppm | 54 | 870 | −18 % | 353 | −18 % | 6.4 | 406 | −11 % |
| CO₂ 1000 ppm | 54 | 1133 | +6 % | 453 | +6 % | 8.2 | 406 | +5 % |

- **Sıcak senaryo:** Büyük kaybın iki kaynağı var. Biri J91'deki PGRED tablosu: fotosentez 28 °C'den 35 °C'ye doğru 1'den 0'a iniyor ve bu senaryoda öğle sıcaklığı 34 °C. Diğeri meyve dökümü g. Bu, kaynağın davranışıdır; gerçek seradaki tepkiyle karşılaştırılmadı.
- **Fotosentez hesabı:** Günlük ortalama ışıkla hesap (yayında yok, karşılaştırma için) referans W'yi %25 fazla tahmin ediyor (1330 ve 1066 g/m²), çünkü ışık yanıtı doğrusal değil.

---

## v1'den v2'ye ne değişti?

| | v1 | v2 |
|---|---|---|
| Büyüme | Tek boy denklemi, `0.6·f_I + 0.4` ışık terimi (gece de büyüme) | reduced TOMGRO, 5 durum; gece fotosentez 0 |
| Işık / CO₂ etkisi | Boyda −4 % / −11 % | Biyokütlede −43 % / −18 % |
| Yapı | Genel fraktal (`X → F[+X][-X]FX`), boydan evre | Domates: tek gövde, 130° fillotaksi, ilk salkım 8. düğüm, sonra her 3 yaprakta bir |
| Organ gelişimi | Kuşak olgunluğu hilesi | Her organın derece-gün yaşı ve lojistik büyüme fonksiyonu |
| Boy | Girdi | Çıktı (boğum aralarının toplamı) |
| Yaprak alanı | Görsel | Yapı × ρ = TOMGRO LAI (testle garanti) |
| Meyve | Yok | Salkımlar, olgunlaşma alttan yukarı |
| Senaryolar | 6 | 8 (+ CO₂ 400 / 1000 ppm) |

v1 kodu `sera/legacy/` altında duruyor; "v1 ve v2" sekmesi ve v1 regresyon testleri onu kullanır.

---

## Bilinen sınırlılıklar

- **λ(Td) ve f_F'deki Tmin kaynaklarda yok.** Sıcak koşullarda LAI fazla tahmin ediliyor. Kaynağı Kenig & Jones (1997), TOMGRO V3.0 BARD raporu IS-1995-91RC.
- **Parametreler Gainesville seti.** Jones (1999), meyve parametrelerinin çeşit ve yönetime göre değiştiğini gösteriyor; Lake City ve Avignon setleri farklı. Sizin seranız için kalibrasyon yapılmadı.
- **Işık ve CO₂ yapıyı değiştirmez.** Düğüm ve LAI gelişimi yalnızca sıcaklığa bağlı.
- **Bağlantı tek yönlü;** meyvenin salkımlara dağıtımı görsel; organ büyüme parametreleri (a50, s, n_keep) tahmini.
- **İklim sentetik.** Taze verim 0.055 kuru madde oranı varsayımıyla.

## Sonraki sürümler

1. **v3:** Vanthoor tipi karbonhidrat tamponu, meyve gelişim evreleri → salkımlar, LAI yaprak karbonundan.
2. **v4:** FSPM: katmanlı ışık → yaprak başına fotosentez → organlara dağıtım.
3. **v5:** gerçek veri (Hoogstraten) ve kalibrasyon.

---

## Proje yapısı

```
config/default.toml       tüm parametreler (kaynaklarıyla), senaryolar, v1 parametreleri
DOGRULAMA.md              kaynak–parametre–fonksiyon eşleme tablosu
validation/               Jones (1999) Gainesville 1994 yaklaşık yeniden üretimi
sera/environment.py       saatlik sentetik sera iklimi
sera/tomgro.py            reduced TOMGRO
sera/structure.py         domates L-system + çizim
sera/simulation.py        senaryolar, tablolar, v1 ve v2 karşılaştırması
sera/plotting.py          grafikler
sera/report.py            CSV, PNG, HTML rapor
sera/legacy/              v1 boy modeli ve fraktal yapı
app.py                    Streamlit arayüzü
run_experiments.py        komut satırı
tests/                    61 test
```

Kaynak kod tabanı: *A Digital Twin Prototype for Greenhouse Crop Growth* (MIT, `LICENSE_ORIGINAL_REPO`).

### Kaynaklar

- Jones, J.W., Kenig, A., Vallejos, C.E. (1999). Reduced state-variable tomato growth model. *Trans. ASAE* 42(1):255–265.
- Jones, J.W., Dayan, E., Allen, L.H., Van Keulen, H., Challa, H. (1991). A dynamic tomato growth and yield model (TOMGRO). *Trans. ASAE* 34(2):663–672.
- Shamshiri, R. ve ark. (2016). Evaluation of the reduced state-variable TOMGRO model using boundary data. ASABE Paper 162454205.
- Prusinkiewicz, P. ve ark. (2018). Modeling Plant Development with L-Systems. *Mathematical Modelling in Plant Biology*, böl. 8.
- de Visser, P.H.B. ve ark. (2014). Optimizing illumination in the greenhouse using a 3D model of tomato and a ray tracer. *Front. Plant Sci.* 5:48.

> **Historical snapshot — see `VERSION_NOTE.md`.**

---

## Version kit

| Item | Purpose |
|---|---|
| `run_all.py` | every step of this version in one command (`--list` to see them) |
| `docs/MODEL.md` | model equations and parameters |
| `docs/DECISIONS.md` | decision log: what was decided, alternatives, reason, evidence |
| `docs/ASSUMPTIONS.md` | assumptions register: value, basis, what it affects and does not affect |
| `docs/REPRODUCE.md` | from a clean computer to the expected numbers |
| `CHANGELOG.md` | history of all versions up to this one |
| `CITATION.cff`, `pyproject.toml` | citation and package metadata |
