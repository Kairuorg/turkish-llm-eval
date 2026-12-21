# Teknik not: Bilge-9B-base'de BF16 çıkış katmanı hassasiyeti

**Tarih:** 2026-12 (ölçümler 2026-12-12 ile 2026-12-15 arası).
**Modeller:** Bilge-9B-base (`80a1afc`), Qwen3-8B-Base (`49e3418`).
**Ortam:** Tek bir x86 CPU sunucusu, GPU yok, deney başına 6 iş parçacığı. transformers 5.5.4,
torch 2.11.0 (CPU), llama.cpp `5303dd9c`.

## Özet

1. **llama.cpp GGUF BF16 doğru çalışıyor.** İki model de 39/39 promptta HF FP32 referansıyla
   aynı top-1 tokenı verdi. Ortalama KL Bilge 2,2e-5, Qwen3 3,9e-5.
2. **Bilge'nin HF transformers BF16 yolu olağan dışı gürültülü.** Ortalama KL Bilge 0,0221,
   Qwen3 6,3e-4.
3. **Neden: büyük ortak logit kayması ve BF16 çıktı yuvarlaması.** Bilge'nin logitleri
   pozisyon başına ~212 (ortanca) birimlik ortak bir kayma taşıyor. Softmax bu kaymaya
   duyarsızdır. Ama [128, 256) aralığında BF16'nın çözünürlüğü 1,0 olduğundan, logitler BF16'ya
   yuvarlanınca dağılım bozuluyor.
4. **Çözüm: çıkış kafasını düzeltmek.** FP32 lm_head KL'yi 136,6 kat azaltıyor. Ek bellek
   istemeyen bir seçenek de var: ağırlık satırları ortalamadan arındırılmış (merkezlenmiş) BF16
   kafa.
5. **llama.cpp'de ek önlem gerekmiyor.** llama.cpp lm_head çıktısını F32 tamponda tutuyor.

## 1. Mekanizma

### Kayma

- Pozisyon başına logit ortalaması ortancası **211,7** (P05–P95: 168,7–223,4). Pozisyon içi
  standart sapma yalnız ~3,7.
- Kayma, son gizli durum ile ortalama lm_head satırının iç çarpımından geliyor
  (`h · w̄`, logit ortalamasıyla korelasyon 1,0000; ‖w̄‖ = 3,75).
- Kayma tek bir kanaldan gelmiyor, birçok kanala yayılmış. Bu bir ortanca katkı ayrıştırmasıdır;
  kanal ablasyonu yapılmadı.
- Qwen3'te aynı kayma ~2,3 birim.

### Yuvarlama

- Düzgün dağılımlı yuvarlama hatasının standart sapması aralık/√12'dir. Bu, [128, 256) aralığında
  ≈ 0,289 eder.
- Bilge'de ölçülen merkezlenmiş Δlogit σ'sı: **0,2887**. Öngörü ile ölçümün pozisyonlar arası
  korelasyonu 0,99996.

### Tek etken izolasyonu (H2)

Model bir kez yüklendi. FP32 ve BF16 gövde geçişlerinden son normlu gizli durumlar alındı.
Çıkış katmanı sonra çevrimdışı olarak, her seferinde tek bir etkeni değiştiren varyantlarla
yeniden hesaplandı. Referans: float64. Bilge, 39 prompt, 3962 pozisyonun tamamı:

| Kod | Değişen tek şey | KL ort. | Top-1 değişimi |
|---|---|---|---|
| V0 | FP32 matris çarpımı | 1,4e-10 | 0 |
| V1 | Ağırlık BF16 | 1,4e-10 | 0 |
| V2 | Girdi BF16 | 9,8e-6 | 5 |
| **V3** | **Yalnız çıktı BF16** | **0,0213** | **478** |
| V4 | Çıktı BF16, kayma düşülerek | 2,8e-4 | 61 |
| V5 | Gerçek CPU BF16 `F.linear` | 0,0213 | 477 |
| V6 | Simülasyon: FP32 biriktir, BF16 yuvarla | 0,0213 | 477 |
| V8 | Gövde BF16, lm_head FP32 | 1,6e-4 | 27 |
| V9 | HF BF16 uçtan uca | 0,0221 | 461 |

Sonuçlar:
- **Ağırlık hassasiyeti etkisiz** (V1 = V0).
- **Biriktirme hassasiyeti etkisiz.** CPU operatörü FP32'de biriktiriyor (V5 = V6).
- **Çıktı yuvarlaması tek başına uçtan uca sapmayı açıklıyor.** V3'ün KL'si V9'unkinin %96,5'i
  kadar. Bu iki ayrı deneyin oranıdır, toplamsal bir pay değildir. Kayma düşülünce KL 76 kat
  azalıyor (V3/V4).
- **Qwen3'te mekanizma aynı, etkisi küçük.** σ öngörüsü yine tutuyor (0,00665 / 0,00664), ama
  kayma küçük olduğu için sapma da küçük.

### Top-1 değişimleri çoğunlukla beraberlik

- Bilge'nin HF BF16'daki 461 top-1 değişiminin **459'unda**, referansın ilk iki adayı BF16
  logitlerinde eşit çıkıyor. Kesin sıra değişimi yaklaşık 2/3962.
- Qwen3'te 121 değişimin 106'sı beraberlik.
- Açgözlü üretimde beraberlik gerçek bir çıktı farkı yaratır. Ama hangi tokenın seçileceği
  uygulamanın beraberlik kuralına bağlıdır (ör. `argmax` ile `argsort` farklı sonuç verebilir).
- Bu yüzden HF BF16 karşılaştırmalarında top-1 yerine **KL** kullanın, ya da beraberlikleri ayrı
  sayın. KL değerleri beraberlikten etkilenmez.

## 2. Düzeltme seçenekleri ve maliyetleri

HF tarafında üç çıkış kafası aynı BF16 gövdeyi paylaştı (39 prompt, son pozisyon):

| Model | Kafa | KL medyan | top-1 eşit | Ek bellek | Yalnız kafa süresi |
|---|---|---|---|---|---|
| Bilge | BF16 (HF varsayılanı) | 0,029 | 36/39 | — | ~32 ms |
| Bilge | FP32 (BF16 ağırlığın birebir yukarı dönüşümü) | 2,0e-4 | 38/39 | +1,18 GB | ~45 ms |
| Bilge | Merkezlenmiş BF16 (`W − ortalama satır`, yeniden yuvarlanmış) | 4,4e-4 | 38/39 | yok | ~32 ms |
| Qwen3 | BF16 | 7,1e-4 | 39/39 | — | ~32 ms |
| Qwen3 | FP32 | 1,9e-4 | 39/39 | +1,24 GB | ~40 ms |

- Merkezlenmiş kafa softmax'i değiştirmez, çünkü her logitten aynı sabiti çıkarır. Ama kaymayı
  ağırlıktan kaldırdığı için yuvarlama hatasını küçültür.
- BF16 kafa satırındaki top-1 sayıları beraberlik kuralına bağlı olabilir. Bu koşunun logitleri
  kaydedilmedi.
- **llama.cpp'de:** GGUF BF16 zaten HF FP32'ye çok yakın. F32 çıkış tensörü KL'yi yaklaşık yarıya
  indiriyor, ama token başına üretim süresini %2–9 artırıyor. Pratik bir doğruluk kazancı yok.

**Servis için anlamı:**
- llama.cpp GGUF BF16 ile servis edilirse ek önlem gerekmiyor.
- HF transformers BF16 ile servis edilirse Bilge için merkezlenmiş ya da FP32 çıkış kafası
  öneriyoruz.

## 3. İlgili bulgular

- **llama.cpp sayısal davranışı.**
  - BF16 GGUF'ta lm_head çıktısı F32, biriktirme FP32. Hassasiyet kaybı yalnız girdide
    (aktivasyon BF16'ya yuvarlanıyor) ve ağırlığın saklanmasında.
  - `-t 1` ve `-t 6` logitleri bit düzeyinde aynı.
  - Gömme kipi tuzağı: `llama-debug --embedding` ubatch'i 512'ye indiriyor. 512 tokendan uzun
    promptlarda süreç çöktü. `-b 1024 -ub 1024` ile çözüldü.
- **Q8_0 kuantizasyonu.**
  - Önceden sabitlenmiş katı doğrulama kuralını (her promptta top-1 eşit, KL ≤ 0,01) iki model
    de geçemedi: Bilge 38/39, Qwen3 37/39 top-1.
  - Kanıtlar bunun bir dönüşüm hatası olmadığını, beklenen kuantizasyon kaybı olduğunu
    gösteriyor. Ağırlıklar bağımsız yeniden kuantizasyonla eşleşiyor. Değişimler, ilk iki adayın
    neredeyse eşit olduğu düz dağılımlarda.
  - Çevrimdışı emülasyona göre lm_head BF16 bırakılırsa (`--leave-output-tensor` benzeri),
    Q8_0 KL'si Bilge'de ~%76, Qwen3'te ~%46 azalıyor. Gerçek bir GGUF ile doğrulanmadı.
- **Tokenizer.**
  - Bilge, Türkçede Qwen3'ten %45,7 daha az token üretiyor (100 TR/EN cümle çifti). İngilizcede
    fark %4,3.
  - Aynı metinde Qwen3 ~2 kat token ürettiği için Bilge'nin ilk token süresi ~%45 kısa. Token
    başına hızlar yakın.
  - Tokenların morfem sınırlarıyla uyumu için bkz. `../tr_morph/TECHNICAL_NOTE.md`.
- **Bilge ön-tokenizer desteği** (`tokenizer.ggml.pre = "bilge"`) llama.cpp'ye `5303dd9c`
  commit'iyle (PR #34408) girdi. Bundan eski upstream sürümlerde bu destek yok.

## 4. Sınırlılıklar

- Doğrulama 39 prompt üzerinde. Güven aralıkları (prompt düzeyinde cluster bootstrap) bu setin
  dışına genellenmez.
- Tek sunucu, tek donanım (GPU yok, AVX512 var, AVX512_BF16 yok). GPU'da BF16 matris çarpımı
  çıktısı farklı yuvarlanabilir; bu ölçülmedi.
- HF kafa seçeneklerinin üretim süresine etkisi küçük örneklemde (model başına 6 eşli istek)
  gürültü içinde kaldı.
- Kaymanın kaynağı olan kanallar için nedensellik testi (ablasyon) yapılmadı.

## 5. Kod

`scripts/` altında; ayrıntı `README.md`'de.

| Betik | Ne yapar |
|---|---|
| `hf_precision.py` | HF BF16 ile FP32 arasındaki sapmanın katman bazında tanılaması |
| `lmhead_isolate.py` | H2 tek etken izolasyonu (V0–V9) |
| `hf_head_perf.py` | BF16 / FP32 / merkezlenmiş kafa: doğruluk, bellek, süre |
| `stats_reanalysis.py` | Prompt düzeyinde cluster bootstrap yeniden analizi |
| `q2_isolate_v2.py` | Q8_0 kaybının lm_head ağırlık ve aktivasyon payına ayrıştırılması (çevrimdışı) |
| `tokenizer_compare.py` | TR/EN paralel metinde token verimliliği |
