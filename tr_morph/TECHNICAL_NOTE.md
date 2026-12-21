# Teknik not: TR-MORPH v1, Türkçe morfoloji ölçümü

**Tarih:** 2026-12-20 (Faz 1), 2026-12-21 (Faz 2).
**Modeller:** Bilge-9B-base (`80a1afc`), Qwen3-8B-Base (`49e3418`).
**Tam raporlar:** `docs/TR_MORPH_V1_RESULTS.md` (Faz 1), `docs/TR_MORPH_V1_PHASE2_RESULTS.md`
(Faz 2).

## Ne ölçüldü

İki ayrı soru, iki ayrı faz. **Puanları tek bir başarı puanında birleştirilmez.**

| | Faz 1: tokenizer | Faz 2: model |
|---|---|---|
| Soru | Tokenizer'ın bölme noktaları morfem sınırlarına ne kadar uyuyor? | Model, aynı bağlamda kurala uygun biçime kurala aykırı eşinden daha yüksek olasılık veriyor mu? |
| Veri | 2 000 sözcük, 770 aile (+ 270 sözcüklük insan etiketli dış set) | 1 024 minimal çift, 7 kural türü |
| Birincil ölçü | Kategori makro sınır F1 (BF1) | 7 tür makro doğruluk |
| Model yükleniyor mu | Hayır, yalnız `tokenizer.json` | Evet, log-olabilirlik |

Her iki faz da veri görülmeden önce **ön kayda** alındı: metrikler, eşikler, birincil uç nokta
ve analiz kodunun hash'leri (`docs/PREREGISTRATION.md`, `docs/PHASE2_PROTOCOL.md`). Pilot
setler ayrı tutuldu ve ana sonuçlarla birleştirilmedi.

## Altın veri: elle etiketleme olmadan

Türkçe için açık lisanslı, insan tarafından doğrulanmış, yeterli büyüklükte bir yüzey
segmentasyon seti bulamadık. Ana set bu yüzden elle etiketleme olmadan, üç katmanda üretildi:

| Katman | Kaynak | Faz 1 boyutu |
|---|---|---|
| A | Kural tabanlı üretici: kök + ek zinciri, sınırlar yapım gereği bilinir. 250 uydurma kök dahil | 1 650 |
| B | Zemberek ve TRmorph çözümleyicilerinin birebir uyuştuğu gerçek sözcükler (UD ağaç bankalarından) | 350 |
| C | ecerkmen/turkish-tokenization-part1: elle bölünmüş, MIT | 270 |

- Katmanlar ayrı raporlanır.
- Katman B hattının insan etiketli sözcüklere karşı sınır F1'i 0,973 (pilot).
- **Hiçbir dil modeli altın veri kaynağı olarak kullanılmadı.**

## Faz 1 sonuçları

1. **Birincil uç nokta: fark yok.** Kategori makro BF1: Bilge 0,397, Qwen3 0,395. Fark +0,002,
   %95 aralık [−0,023; +0,028]. Birim aile, cluster bootstrap, B = 10 000.
2. **Aynı ortalama, farklı hata profili.**
   - **Bilge** daha az ve daha uzun token üretiyor. Kesinliği yüksek, duyarlılığı düşük
     (BP 0,441 / BR 0,379). Birden çok morfemi tek tokende sık birleştiriyor.
   - **Qwen3** daha çok bölüyor (BP 0,323 / BR 0,544). Morfem başına 1,46 token (Bilge 0,91).
   - Kök bütünlüğünde fark büyük: kökü tek parça kalan sözcük oranı Bilge 0,336, Qwen3 0,105.
3. **Tek morfemli sık sözcükler.** Qwen3 bunların %87'sini bölüyor, Bilge %16'sını.
4. **Bağlam duyarlılığı büyük.** Sözcüğün önünde boşluk yoksa ya da ilk harf büyükse,
   sınırların önemli bir kısmı değişiyor. "Sözcük başında boşluk" varsayımı sonuçların ayrılmaz
   bir parçasıdır.
5. **Doğrulayıcı analiz.** Sözcük F1'inin doğrusal modelinde tokenizer katsayısı 0,000
   [−0,026; +0,026]. Uzunluk ve morfem sayısı ilişkili, tokenizer değil.

Örnek (altın / Bilge / Qwen3):

| Altın | Bilge | Qwen3 |
|---|---|---|
| `coşku-cu-luğ-u-nu` | `coşk\|uc\|uluğunu` | `co\|ş\|k\|uc\|ulu\|ğ\|unu` |
| `adaptasyon-lar-ı` | `adapt\|asyonları` | `adapt\|asy\|on\|ları` |

## Faz 2 sonuçları

Her madde bir minimal çifttir: aynı cümle çerçevesinde (`Metinde {w} sözcüğü geçiyor.`) kurala
uygun biçim ile tek bir kuralı ihlal eden eşi. Model doğru biçime daha yüksek log-olabilirlik
verirse madde doğru sayılır.

1. **Birincil uç nokta: iki model de şansın çok üstünde, aralarında fark yok.** Bilge 0,789
   [0,763; 0,813], Qwen3 0,782 [0,755; 0,807]. Eşli fark +0,007 [−0,028; +0,041].
2. **Tür profilleri farklı** (ikincil, düzeltmesiz):

| Tür | Bilge | Qwen3 | Fark |
|---|---|---|---|
| Ünlü uyumu (kalın-ince) | 0,933 | 0,960 | −0,027 [−0,080; +0,026] |
| Ünlü uyumu (düz-yuvarlak) | 0,967 | 0,980 | −0,013 [−0,051; +0,023] |
| Ünsüz benzeşmesi | 0,820 | 0,753 | +0,067 [−0,027; +0,163] |
| Kök sonu yumuşaması | 0,633 | 0,587 | +0,047 [−0,068; +0,160] |
| Kaynaştırma harfi | 0,667 | **0,900** | −0,233 [−0,324; −0,144] |
| Ünlü düşmesi | **0,806** | 0,500 | +0,306 [+0,172; +0,439] |
| Ek sırası | 0,693 | **0,793** | −0,100 [−0,181; −0,019] |

3. **Gerçek ve uydurma kökler.** Bilge'nin doğruluğu gerçek köklerde uydurma köklerden 0,082
   [0,030; 0,134] yüksek. Qwen3'te bu fark 0,022 [−0,024; 0,070].
   - Bilge'nin tercihi bilinen köklerde daha güçlü. Bu ezberle **uyumludur**, ama eğitim
     verisine erişim olmadığı için kanıt sayılmaz.
4. **Sıralama ölçüm seçimine duyarlı.**
   - Yalın sözcük çerçevesinde Bilge önde (+0,090).
   - Token başına normalize log-olabilirlikte Qwen3 önde (−0,096).
   - Bayt başına normalizasyonda fark yok.
   - Birincil uç nokta bu yüzden önceden sabitlendi. Tek bir "kazanan" ilan etmek için yeterli
     dayanak yok.
5. **Faz 1 ile ilişki zayıf.** Tokenizer'ın morfem sınırına uyumu ile modelin kurala uygun
   biçimi tercih etmesi arasında bu veride belirgin bir bağ görünmüyor.

**Hassasiyet:** BF16 gövde + FP32 lm_head + FP32 `log_softmax`. Bunun nedeni Bilge'nin BF16
çıkış katmanı sorunu (`../lmhead/TECHNICAL_NOTE.md`). Pilotta tamamen FP32 modelle 100/100 marj
işareti uyumu görüldü.

## Sınırlılıklar

- **Altın veri bir kurala göredir.** Kaynaştırma harfinin hangi eke bağlandığı gibi kararlar
  sonuçları etkiler. Alternatif bölmeler ayrıca raporlandı.
- **Katman A biçimlerinin %67'si Vikipedi'de geçmiyor.** Dilbilgisel ama seyrek ya da yapay
  görünebilirler.
- **Katman B seçim yanlısıdır.** İki çözümleyicinin uyuştuğu sözcükler muhtemelen daha kolaydır.
- **Olasılık ≠ kullanım.** Faz 2, üretimde doğru kullanımın ya da anlamanın kanıtı değildir.
- **Tek çerçeve.** Faz 2'nin birincil sonucu tek bir sabit cümle çerçevesine dayanıyor.
- **Anadili kontrolü yapay zekâ destekli.** Faz 2'deki 100 çiftlik anadili kontrolü çoğunlukla
  anadili konuşucusu tarafından yapıldı. Yer yer bir yapay zekâ aracından yardım alındı; hangi
  maddelerde alındığı kayıtlı değil. Uyum 0,97 çıktı. Bu değer araçsız bir kontrolden yüksek
  olabilir. Hiçbir tür çıkarılmadığı için birincil sonuç bu değere bağlı değil.
- **Çoklu karşılaştırma.** Tür düzeyindeki farklar düzeltmesiz verildi.
- **Tek sunucu, iki tokenizer ve model revizyonu.**

## Yeniden üretim

Veri setleri kapalı, ama açık kaynaklardan deterministik olarak yeniden üretilebilir. Adımlar
`README.md`'de.
