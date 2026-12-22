# TR-60 v2: Türkçe yetkinlik testi (özet sonuçlar)

Bilge-9B-base 60 maddenin 55'ini, Qwen3-8B-Base 51'ini doğru yaptı. Fark en çok deyimlerde
(9/10'a karşı 6/10). Set tek yazarlı, 60 maddelik bir pilot. Kategori başına 10 madde olduğu için
güven aralıkları geniş ve örtüşüyor; iki model arasında genel üstünlük ya da anlamlılık iddiası
yok.

**Set kapalı.** Madde metinleri bu depoda yok (gerekçe: ana `README.md`, "Neler bu depoda değil").
Burada yalnız toplu sonuçlar var: bu sayfa ve `tr60_v2_summary.json`.

## Sonuçlar

Set sürümü 2.0.0, koşu tarihi 2026-12-22. Köşeli parantez: Wilson %95 güven aralığı.

| Kategori | Bilge-9B-base | Qwen3-8B-Base |
|---|---|---|
| Türkçe dil bilgisi | 10/10 [0,72–1,00] | 10/10 [0,72–1,00] |
| Anlamsal kavrayış | 9/10 [0,60–0,98] | 8/10 [0,49–0,94] |
| Deyimler ve kültürel bağlam | 9/10 [0,60–0,98] | 6/10 [0,31–0,83] |
| Mantıksal akıl yürütme | 8/10 [0,49–0,94] | 8/10 [0,49–0,94] |
| Aritmetik | 10/10 [0,72–1,00] | 10/10 [0,72–1,00] |
| Olgusal bilgi | 9/10 [0,60–0,98] | 9/10 [0,60–0,98] |
| **Toplam** | **55/60 [0,82–0,96]** | **51/60 [0,74–0,92]** |

Madde düzeyinde uyum: 49 maddeyi ikisi de bildi, 6'sını yalnız Bilge, 2'sini yalnız Qwen3;
3'ünü ikisi de bilemedi.

## Yöntem

- **Altı kategori, her birinde 10 madde.** Her madde iki yöntemden biriyle puanlanır.
- **Seçenek olasılığı (LL), 29 madde.** Bağlamın ardından her seçeneğin toplam log-olasılığı
  hesaplanır; en yüksek olan modelin cevabıdır. HF transformers, BF16 gövde + FP32 çıkış kafası
  (gerekçe: `../lmhead/TECHNICAL_NOTE.md`). Her model tam FP32 ile de koşuldu; herhangi bir
  maddede seçim değişirse o modelin LL sonuçları FP32'den alınır (kural koşudan önce yazıldı).
  Bilge 27/29, Qwen3 24/29.
- **Metin tamamlama, 31 madde.** llama.cpp BF16 GGUF, açgözlü (greedy) çözümleme, kurala bağlı
  cevap çıkarma. Bilge 28/31, Qwen3 27/31. Belirsiz ya da puanlanamayan çıktı olmadı.
- **Öz-test.** Her modelde ana koşudan önce, TR-60 dışı sahte maddelerle: birleşik geçiş ile
  KV önbellekli geçiş arasındaki fark ≤ 0,05 nat olmalı, aynı girdi aynı sonucu vermeli.

## Protokolden sapma

Qwen3'ün BF16 öz-testinde iki hesap yolu arasındaki fark bir sahte maddede 0,0765 nat çıktı
(sınır 0,05) ve koşu durdu. Aynı öz-test tam FP32'de hatasız geçti; fark BF16 yuvarlamasından,
uygulama hatası değil. Qwen3'ün TR-60 verisi görülmeden önce, Qwen3'ün LL sonuçlarının yalnız
tam FP32 koşusundan alınmasına karar verildi. Bu yüzden Qwen3 için BF16–FP32 karşılaştırması
yok. Bilge'de BF16 ve FP32 aynı seçimleri verdi.

## Sınırlılıklar

- **Küçük, tek yazarlı pilot set.** 60 madde, kategori başına 10. Kategori farkları tek tek
  maddelere dayanıyor.
- **Kapalı set.** Sonuçlar dışarıdan madde düzeyinde doğrulanamaz.
- **İki yöntem karışık.** LL ve tamamlama maddeleri aynı toplamda sayılıyor; yöntemlere göre
  ayrım yukarıda verildi.
- **Tek donanım.** CPU sunucusu, deney başına 6 iş parçacığı (ana `README.md`, "Sınırlılıklar").
