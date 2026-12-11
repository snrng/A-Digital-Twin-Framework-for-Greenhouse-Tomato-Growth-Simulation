# TOMGRO doğrulama tablosu

Her parametre ve fonksiyon, aşağıdaki üç kaynakla tek tek karşılaştırıldı.

- **J99:** Jones, Kenig & Vallejos (1999). Reduced state-variable tomato growth model. *Trans. ASAE* 42(1):255–265.
- **J91:** Jones, Dayan, Allen, Van Keulen & Challa (1991). A dynamic tomato growth and yield model (TOMGRO). *Trans. ASAE* 34(2):663–672.
- **S16:** Shamshiri ve ark. (2016). Evaluation of the reduced state-variable TOMGRO model using boundary data. ASABE paper 162454205. Yazarlar, Jones'un reduced model Excel dosyasını Simulink'e aktarıp Lake City sonuçlarını birebir tekrarladıklarını yazıyor (s.4–5). Yardımcı fonksiyonların biçimleri için en yakın kaynak budur.

Durum sütunu:
- **✔** kaynakla aynı
- **✎** düzeltildi (ilk sürümde farklıydı)
- **⚠** kaynakta tanımlı değil, varsayım

## Durum denklemleri

| Denklem | Kaynak | Durum | Not |
|---|---|---|---|
| dN/dt = Nm · f_N(T) | J99 eş. 1 | ✎ | f_N **saatlik** hesaplanıp günlük toplanır (J99 s.257). İlk sürüm günlük ortalama sıcaklık kullanıyordu. |
| dLAI/dt = ρδλ(Td)·e^{β(N−Nb)}/(1+e^{β(N−Nb)})·dN/dt | J99 eş. 4 | ✔ | |
| dWf/dt = GRnet·αF·f_F(Td)·(1−e^{−ϑ(N−NFF)})·g(Tday) | J99 eş. 7 | ✔ | |
| dW/dt = min(GRnet − p1ρ dN/dt, dWf/dt + (Vmax − p1)ρ dN/dt) | J99 eş. 9–10 | ✔ | S16 eş. 9 yalnız ilk terimi veriyor; J99 metni ikisinin küçüğünü açıkça söylüyor. |
| dWm/dt = D_F(Td)·(Wf − Wm), N > NFF + κF | J99 eş. 11 | ✔ | |
| GRnet = E·(Pg − Rm)·(1 − f_R(N)) | J99 eş. 5 | ✔ | |
| Pg: saatlik, Acock (1978) kanopi denklemi | J99 s.258, J91 eş. 16–17 | ✔ | İlk sürümdeki "günlük ortalama = orijinal" ifadesi yanlıştı; yayın saatlik hesaplıyor. |
| Rm = ∫ Q10^{(T−20)/10}·rm·(W − Wm) dt | J99 eş. 6 | ✔ | |

## Parametreler

| Parametre | Değer | Kaynak | Durum | İlk sürüm |
|---|---|---|---|---|
| Nm | 0.5 düğüm/gün | J99 s.260 | ✔ | |
| ρ | 3.1 bitki/m² | J99 Tablo 2 (Gainesville 1993) | ✔ | |
| δ | 0.038 | J99 Tablo 4 | ✔ | |
| β | 0.169 | J99 Tablo 4 | ✔ | |
| Nb | 16 | J99 Tablo 4 | ✔ | |
| LAImax | 4.0 | J99 s.260 (Lake City) | ✔ | |
| Vmax | 8.0 g/düğüm | J99 Tablo 4 (**yalnız Avignon**) | ⚠ | Gainesville için tahmin edilmemiş |
| p1 | 2.0 | J99 s.260 | ✔ | |
| NFF | 22 | J99 Tablo 4 | ✔ | |
| κF | 5 | J99 Tablo 4 | ✔ | |
| αF | 0.80 | J99 Tablo 4 | ✔ | |
| ϑ (nu) | 0.135 | J99 Tablo 4 | ✔ | |
| T_crit | 24.4 °C | J99 Tablo 4 | ✔ | |
| D_Fmax | **0.08** | J99 Tablo 4 (Gainesville) | ✎ | 0.04 (Lake City değeriydi) |
| τ | 0.0693 | J91 Tablo 1 | ✔ | |
| D | 2.593 | J91 Tablo 1 | ✔ | |
| K | 0.58 | J91 Tablo 1 | ✔ | |
| m | 0.1 | J91 Tablo 1 | ✔ | |
| Q10 | 1.4 | J91 Tablo 1 | ✔ | |
| rm | 0.016 | J99 s.260 | ✔ | |
| E | **0.70** | J91 Tablo 1 | ✎ | 0.717 (resmi olmayan koddan) |
| Başlangıç N, LAI, W | **6, 0.006, 0.28** | J99 Tablo 2 (Gainesville 1993) | ✎ | 6, 0.06, 5 |

## Yardımcı fonksiyonlar

| Fonksiyon | Kullanılan biçim | Kaynak | Durum | İlk sürüm |
|---|---|---|---|---|
| f_N(T) | max(0, min(1, 0.25 + 0.025T, 2.5 − 0.05T)) | S16 eş. 2 | ✎ | 12–28 °C arası doğrusal, 12 °C altı 0. J91 Tablo 3 seçenek olarak duruyor (`fN_source`). |
| PGRED(T) | J91 Tablo 3: 0→0, 9→0.67, 12→1, 28→1, 35→0 (doğrusal ara değer) | J91 Tablo 3 | ✎ | 35 °C'ye kadar 1'di. **28 °C üstünde fotosentez hızla düşer.** |
| Qe(T) | 0.084·(1 − 0.143·e^{0.0295(T−23)}) | S16 eş. 4 | ✎ | Sabit 0.0645 (J91). Sabit değer seçenek olarak duruyor (`qe_source`). |
| λ(Td) | 1 | — | ⚠ | J99 eş. 4'te var ama **hiçbir kaynakta tanımlı değil.** Aşağıdaki karşılaştırma bunun etkisini gösteriyor. |
| f_R(N) | max(0.02, 0.18 − 0.0032N) | S16 eş. 8 | ✎ | max(0.07, 0.2034 − 0.0046N) |
| f_F(Td) | max(0, min(1, 0.0625(Td − Tmin))) | S16 eş. 11 | ⚠ | Biçim doğru; **Tmin değeri verilmemiş**, 8 °C varsayıldı. |
| g(Tday) | max(0.09, min(1, 1 − 0.154(Tday − T_crit))) | J99 eş. 8 + S16 eş. 12 | ✎ | 0.09 tabanı yoktu. |
| D_F(Td) | D_Fmax·max(0, min(1, 0.0714(Td − 9))) | S16 eş. 14 (orada D_Fmax = 0.04 = Lake City) | ✔ | |
| Tday | gündüz saatlerinin ortalama sıcaklığı | J99 Tablo 1 | ✔ | |

## Yaklaşık yeniden üretim: Gainesville 1994 (J99 Şekil 1)

Makalede saatlik iklim yok; yalnız özetler var: ortalama ve gündüz sıcaklıkları, ortalama ışınım, başlangıç değerleri. Saatlik iklim bu özetlerden kuruldu. Varsayımlar `validation/gainesville_1994.py` içinde.

Karşılaştırma değerleri J99 Şekil 1'deki simüle eğrilerden gözle okundu; okuma hatası yaklaşık ±%10.

| İşlem | Değişken | Bu model | J99 simülasyon | J99 gözlem | Fark |
|---|---|---:|---:|---:|---:|
| Serin | LAI | 2.71 | 2.8 | 2.8 | −3 % |
| Serin | W (g/m²) | 445 | 420 | 355 | +6 % |
| Serin | Wf | 117 | 113 | 113 | +3 % |
| Serin | Wm | 60 | 66 | 76 | −9 % |
| Ilık | LAI | 2.82 | 2.4 | 2.1 | +18 % |
| Ilık | W | 454 | 370 | 340 | +23 % |
| Ilık | Wf | 90 | 83 | 83 | +9 % |
| Ilık | Wm | 48 | 45 | 53 | +6 % |
| Sıcak | LAI | 2.83 | 1.85 | 2.05 | +53 % |
| Sıcak | W | 244 | 240 | 240 | +2 % |
| Sıcak | Wf | 8 | 20 | 12 | −59 % |
| Sıcak | Wm | 4 | 10 | 4 | −56 % |

**Yorum:**

- **Serin işlem:** dört değişken de makale simülasyonunun ±%10'u içinde. Bu, denklemlerin ve doğrulanan parametrelerin doğru uygulandığını gösteriyor. Testlerde `test_gainesville_1994_cool_treatment` olarak duruyor.
- **LAI:** sıcaklık arttıkça fazla tahmin ediliyor. J99, yüksek sıcaklığın yaprak genişlemesini düğüm oluşumundan daha çok baskıladığını ve bunun için λ(Td) eklendiğini yazıyor. λ'nın biçimi bilinmediği için burada 1 alındı. Fark buradan geliyor olmalı.
- **Sıcak işlemde meyve:** iki model de meyvenin neredeyse tamamen düştüğünü gösteriyor; mutlak değerler çok küçük. Fark, iklimi sabit gündüz sıcaklığıyla kurmaktan da kaynaklanabilir.

## Kalan açıklar

1. **λ(Td):** Kaynak Kenig & Jones (1997), TOMGRO V3.0 BARD raporu IS-1995-91RC (ch. II-5). Erişilebilirse eklenmeli.
2. **f_F'deki Tmin:** Aynı rapor veya Jones'un Excel dosyası.
3. **Vmax:** Gainesville için tahmin edilmemiş; Avignon değeri kullanılıyor.
4. **Lake City iklimi:** S16 (s.8–9), J99'daki Lake City iklim verisinin bir fonksiyonla üretilmiş gibi göründüğünü bildiriyor. Lake City sonuçlarını doğrulama ölçütü olarak kullanırken bu dikkate alınmalı.
