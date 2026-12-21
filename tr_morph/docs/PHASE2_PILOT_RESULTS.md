# TR-MORPH Faz 2 — Pilot sonuçları

Tarih: 2026-12-20 · Koşu: 03:05–04:48 (gece penceresi) · Hassasiyet: BF16 gövde + FP32 lm_head
Modeller: Bilge-9B-base@80a1afc, Qwen3-8B-Base@49e3418 · Set: `phase2_pilot.json`
(G1 140 çift, G2 40 madde, 134 aile; SHA-256 9c0bef2232d33221…)

> **Pilot sonuçları hipotez sınaması değildir.** `PHASE2_PROTOCOL.md` §6 gereği pilot doğrulukları
> hiçbir eşiği ya da madde seçimini değiştirmez. Birincil sonuç yalnız ana setten okunur.
> n=20/tür olduğundan aralıklar çok geniştir.

## 1. Pilot geçme ölçütleri (§6, önceden kayıtlı)

| # | Ölçüt | Sonuç | Durum |
|---|---|---|---|
| 1 | Her türde ≥ 15 geçerli madde | 7 türün hepsinde 20 | ✅ |
| 2 | Belirlenimcilik (20 madde × 2 biçim yeniden koşu, \|ΔLL\| ≤ 1e-4) | maks \|ΔLL\| = 0 (iki model) | ✅ |
| 3 | FP32 marj işareti uyumu ≥ %98 (50 çift × 2 çerçeve) | Bilge 100/100, Qwen3 100/100 | ✅ |
| 4 | üretim servisi sağlık ucu medyanı ≤ 2 × taban; OOM yok | Taban 46,3 ms; adımlarda 48–49 ms; OOM/watchdog yok | ✅ |
| 5 | Ana koşu süresi ≤ 8 saat (pilottan kestirim) | **≈ 10,5 saat** | ❌ |

**Süre kestirimi** (adım günlüklerindeki ilerleme satırlarından; ana set G1 1024, G2 300):

| Model | G1 (sn/madde) | G2 (sn/madde) | Ana koşu kestirimi |
|---|---|---|---|
| Bilge | 8,0 | 16,8 | ≈ 3,7 saat |
| Qwen3 | 17,4 | 19,8 | ≈ 6,7 saat |
| Toplam (+10 dk üretim servisi taban ölçümü) | | | **≈ 10,5 saat** |

Ölçüt 5 sağlanmadığı için ana koşu **başlatılmadı** ve ana set henüz dondurulmadı. Gece
yetkisindeki kural buydu: kestirim 8 saati aşarsa ana koşu başlamaz. Tek başına her model
8 saatin altında kalıyor. Bu yüzden ana koşu iki ayrı gece penceresine bölünebilir
(her gece bir model; `phase2_run.sh main bilge` / `main qwen3`). Bu bir **kullanıcı kararıdır**
(§6 adım 2.6–2.7) ve eşik değişikliği değildir: ölçüt pencere başına süreyi korur.

## 2. Kod ve veri bütünlüğü

- Ek 3'teki 11 betik hash'i koşu sonrasında yeniden hesaplandı; hepsi aynı.
- Ana aday set SHA-256 öneki `3b29518fffba55e5`, Ek 3 ile aynı.
- Satır dosyaları (kapalı veri dizininde; repoya girmez), SHA-256 önekleri:
  `rows_bilge` 6fbb8c957c563849 · `rows_qwen3` 3df7471b5aef1a4a ·
  `rows_bilge_fp32` 6d98ff62d91014fc · `rows_qwen3_fp32` 25465c7bc15d8633.
- İnsan kontrolü (100 çift, §Ek 2 #7) **henüz yapılmadı**. Aşağıdaki tablolar hiçbir türü dışlamadan
  hesaplandı. Kontrolde %80 altında kalan tür olursa ana sonuçta birincil uç noktadan çıkarılır.

## 3. Pilot tabloları (betimsel)

Üretim: `phase2_report.py` → `phase2_results_md.py` (sayılar elle girilmedi).


### G1: minimal çift doğruluğu (F1 çerçevesi, ham LL, aile bootstrap'ı)

|  | bilge | qwen3 | Fark (bilge − qwen3) |
|---|---|---|---|
| **Makro (birincil)** | 0,743 [0,672; 0,808] | 0,779 [0,713; 0,840] | -0,036 [-0,119; 0,047] |
| Ünlü uyumu (kalın-ince) (UU, n=20) | 0,950 [0,842; 1,000] | 0,950 [0,826; 1,000] | 0,000 [-0,143; 0,154] |
| Ünlü uyumu (düz-yuvarlak) (YU, n=20) | 0,850 [0,667; 1,000] | 0,950 [0,818; 1,000] | -0,100 [-0,250; 0,000] |
| Ünsüz benzeşmesi (SB, n=20) | 0,950 [0,824; 1,000] | 0,800 [0,632; 0,950] | 0,150 [0,000; 0,304] |
| Kök sonu yumuşaması (YM, n=20) | 0,300 [0,111; 0,529] | 0,550 [0,333; 0,778] | -0,250 [-0,467; 0,000] |
| Kaynaştırma harfi (KH, n=20) | 0,650 [0,400; 0,864] | 0,950 [0,826; 1,000] | -0,300 [-0,545; -0,105] |
| Ünlü düşmesi (UD, n=20) | 0,800 [0,571; 1,000] | 0,500 [0,294; 0,704] | 0,300 [-0,056; 0,636] |
| Ek sırası (ES, n=20) | 0,700 [0,474; 0,895] | 0,750 [0,538; 0,933] | -0,050 [-0,278; 0,174] |
| Gerçek kök (6 tür makro) | 0,783 [0,686; 0,870] | 0,833 [0,739; 0,918] | -0,050 [-0,139; 0,036] |
| Uydurma kök (6 tür makro) | 0,683 [0,585; 0,782] | 0,817 [0,713; 0,911] | -0,133 [-0,250; -0,015] |
| Gerçek − uydurma | 0,100 [-0,040; 0,234] | 0,017 [-0,114; 0,148] | 0,083 [-0,064; 0,231] |

### Duyarlılık: çerçeve ve normalizasyon (makro)

| Çerçeve / skor | bilge | qwen3 | Fark |
|---|---|---|---|
| F1_raw | 0,743 [0,672; 0,808] | 0,779 [0,713; 0,840] | -0,036 [-0,119; 0,047] |
| F2_raw | 0,850 [0,797; 0,898] | 0,657 [0,584; 0,730] | 0,193 [0,106; 0,277] |
| F1_per_byte | 0,771 [0,702; 0,837] | 0,771 [0,704; 0,831] | 0,000 [-0,081; 0,084] |
| F1_per_tok | 0,543 [0,458; 0,625] | 0,693 [0,612; 0,769] | -0,150 [-0,268; -0,033] |

### Marj ve token sayısı (F1)

| Tür | Marj medyanı [Ç1; Ç3] bilge | Eşit token doğruluğu bilge | Marj medyanı [Ç1; Ç3] qwen3 | Eşit token doğruluğu qwen3 |
|---|---|---|---|---|
| UU | 4,55 [2,61; 6,72] | 0,909 (n=11) | 3,79 [2,60; 5,56] | 0,941 (n=17) |
| YU | 6,80 [3,06; 8,26] | 0,857 (n=14) | 5,19 [1,26; 6,58] | 0,909 (n=11) |
| SB | 4,59 [2,52; 6,63] | 0,900 (n=10) | 2,27 [0,81; 3,91] | 0,857 (n=14) |
| YM | -1,19 [-2,86; 0,25] | 0,267 (n=15) | 0,67 [-1,42; 1,61] | 0,429 (n=7) |
| KH | 3,08 [-0,26; 6,36] | 0,500 (n=14) | 5,71 [2,89; 7,45] | 0,933 (n=15) |
| UD | 3,26 [0,69; 3,72] | 0,812 (n=16) | 0,12 [-2,07; 3,42] | 0,529 (n=17) |
| ES | 4,80 [-1,01; 6,58] | 0,556 (n=9) | 4,39 [0,46; 6,53] | 0,727 (n=11) |

|  | bilge | qwen3 |
|---|---|---|
| Eşit token makro | 0,686 | 0,761 |
| Spearman(marj, Δtoken) | -0,528 | -0,292 |

### G2: few-shot tamamlama (model içi, betimsel)

| Model | Kök | n | Tam eşleşme [Wilson %95] |
|---|---|---|---|
| bilge | real | 20 | 0,350 [0,181; 0,567] |
| bilge | nonce | 20 | 0,200 [0,081; 0,416] |
| bilge | all | 40 | 0,275 [0,161; 0,428] |
| qwen3 | real | 20 | 0,150 [0,052; 0,360] |
| qwen3 | nonce | 20 | 0,150 [0,052; 0,360] |
| qwen3 | all | 40 | 0,150 [0,071; 0,291] |

### Kontroller

| Model | Yeniden koşu maks |ΔLL| | Geçti |
|---|---|---|
| bilge | 0,000000 | True |
| qwen3 | 0,000000 | True |

| Model | n | FP32 marj işareti uyumu | maks |Δmarj| | Geçti |
|---|---|---|---|---|
| bilge | 100 | 1,000 | 0,2661 | True |
| qwen3 | 100 | 1,000 | 0,6679 | True |

### Faz 1 ile ilişki (yalnız betimsel)

| Model | Çift sonucu | n | Doğru biçimin ort. BF1 (Faz 1, C4) |
|---|---|---|---|
| bilge | pair_correct | 104 | 0,360 |
| bilge | pair_not_correct | 36 | 0,241 |
| qwen3 | pair_correct | 109 | 0,317 |
| qwen3 | pair_not_correct | 31 | 0,368 |

## 4. Pilottan notlar (yorum değil, ana koşuda izlenecekler)

- **Çerçeve duyarlılığı büyük.** F1'de fark −0,036, F2'de +0,193; per-token normalizasyonda
  −0,150. Birincil uç nokta önceden F1 ham LL olarak sabitlendi; diğerleri yalnız duyarlılık
  satırıdır.
- **Marj ile Δtoken ilişkisi** Bilge'de güçlü (Spearman −0,53). Bilge'de doğru biçim daha
  az tokenla yazılabildiğinde ham LL avantajı büyüyor. Ana raporda eşit-token alt kümesi bu
  yüzden ayrıca verilecek (önceden planlandığı gibi).
- **YM** (kök sonu yumuşaması) iki modelde de en zayıf tür; Bilge'de nokta tahmini 0,30
  (0,5'in altında, aralık [0,11; 0,53]). Uydurma YM kökleri k-sonlu; bu, ihlal biçiminin
  (doğru *…ğı* yerine *…kı*) uydurma sözcükte modelce "daha olası" görünmesine yol açabilir. Tür tanımı değişmez; ana raporda gerçek/uydurma
  ayrımıyla birlikte verilecek.
- **G2** iki modelde de düşük (Bilge 0,28, Qwen3 0,15). Kural gereği modeller arası
  kıyaslanmaz.
