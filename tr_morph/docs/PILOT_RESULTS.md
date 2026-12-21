# TR-MORPH v1: pilot sonuçları (adım 5)

**Tarih:** 2026-12-20.
**Amaç** (`EXPERIMENT_PROTOCOL.md` §7): üreticiyi, çözümleyici hattını, şemayı ve puanlama
kodunu sınamak. **Bu sonuçlar ana sonuç değildir ve ana setle birleştirilmez.** Pilot
sözcükleri ana sette yer almaz.

> **Yorum sınırı.** Tokenizasyon verimliliği morfolojik uyumla eş anlamlı değildir.
> Morfolojik segmentasyon başarısı da modelin morfolojik yetkinliğinin doğrudan kanıtı
> değildir.

**Girdiler:**
- Pilot seti (200 sözcük; katman A 165, B 35) ve katman C (270 sözcük). Hash'ler
  `PREREGISTRATION.md` Ek 3'te.
- Kod: `score_tokenizers.py` ve `trmorph_report.py` (`32a888f`, `d6f1af4`). Bunlar adım 2'de
  dondurulmuş metrik ve istatistik kodunu değiştirmeden çağırır.
- Ham satırlar: `DATA/work/pilot/rows_run1.jsonl` (4 230
  satır). Özet: `pilot/pilot_results.json` (SHA-256 `b664a866…026e`; paylaşım kopyasında yok, pilot sözcüklerini içerir).

## 1. Pilot ölçütleri (önceden sabit)

| Ölçüt | Eşik | Sonuç | Geçti |
|---|---|---|---|
| Katman A geçerlilik oranı, kategori başına | ≥ %90 | %97,3–99,8 (en düşük: ses değişimleri) | ✅ |
| Katman B hattı ile insan (katman C) arasındaki sınır F1'i | ölçülmeli; ana sette ≥ 0,95 | **0,973** (P 0,964, R 0,981); 270 sözcüğün 268'inde hat sonuç verdi; birincil segmentasyon 244'ünde insanla birebir aynı | ✅ (eşik de geçildi) |
| Belirlenim: iki koşu bayt düzeyinde aynı | aynı | aynı (`ce4988ef…ae`) | ✅ |
| Ofset çapraz kontrolü, rastgele 50 sözcük (C2) | 50/50 | Bilge 50/50, Qwen3 50/50 | ✅ |
| Kategori başına sözcük | ≥ 15 | 15–30 | ✅ |

**Sonuç:** Pilot geçti. Metrik ya da kural değişikliği gerekmedi, `v1.1` açılmadı. Hat–insan
F1'i 0,95 eşiğinin üstünde olduğu için katman B, ana sette yalnız betimsel kalmak zorunda
değildir (`EXPERIMENT_PROTOCOL.md` §4.4). Birincil uç nokta yine katman A'dadır.

## 2. Betimsel sayılar (yalnız pilot; C2, `G*`)

| Katman | Tokenizer | n | Kategori makro BF1 | BP | BR | BF1 (mikro) | ESM | TF/morfem | Bölünmeme |
|---|---|---|---|---|---|---|---|---|---|
| A | Bilge | 165 | 0,446 | 0,507 | 0,409 | 0,453 | 0,109 | 0,87 | 0,07 |
| A | Qwen3 | 165 | 0,437 | 0,368 | 0,586 | 0,452 | 0,048 | 1,40 | 0,00 |
| B | Bilge | 35 | 0,519 | 0,560 | 0,424 | 0,483 | 0,514 | 0,88 | 0,34 |
| B | Qwen3 | 35 | 0,346 | 0,200 | 0,412 | 0,269 | 0,057 | 1,52 | 0,03 |
| C | Bilge | 270 | 0,405 | 0,795 | 0,321 | 0,458 | 0,189 | 0,57 | 0,38 |
| C | Qwen3 | 270 | 0,421 | 0,360 | 0,436 | 0,394 | 0,133 | 1,15 | 0,10 |

**Birincil uç noktanın pilottaki kuru provası** (katman A, C2, aile bootstrap'ı, B = 10 000):
kategori makro BF1 farkı Bilge − Qwen3 = **+0,009**, %95 aralık **[−0,058; +0,077]**. Pilotta
78 aile var. Bu sayı hesap hattının çalıştığını gösterir; bir bulgu değildir.

**Gözlemler (betimsel):**
- Bilge daha az ve daha uzun token kullanıyor: daha yüksek kesinlik, daha düşük duyarlılık.
  Qwen3 ise daha çok bölüyor: daha yüksek duyarlılık, daha düşük kesinlik. Kategori makro
  BF1'de bu iki etki birbirini büyük ölçüde götürüyor. Ana rapordaki BP/BR ayrımı bu yüzden
  önemli olacak.
- Bağlam etkisi büyük. C1 ve C3'teki sınırlar, sözcüklerin ancak %20–72'sinde C2 ile aynı.
  C2 ile C4 her sözcükte aynı tokenları veriyor (ikisinde de sözcüğün önünde boşluk var).
- Bayt bölünmesi ve özel token: NFC koşullarında hiç görülmedi (0).
- Bilge NFD girdisinde, sözcüklerin %51–66'sında C2 ile aynı sınırları veriyor (yalnız
  betimsel, Ek 6.2).

## 3. Örnekler (kural: Bilge sözcük F1'i en düşük olanlar, eşitlikte alfabetik)

| Kategori | Altın | Bilge | Qwen3 |
|---|---|---|---|
| complex_chain | `mezra-cık-lar-ım-da` | `mez\|rac\|ık\|larımda` | `mez\|rac\|ıkl\|arı\|md\|a` |
| morphophonemic | `basınc-ı` | `basıncı` | `bas\|ı\|nc\|ı` |
| vowel_harmony | `ahır-lar` | `ah\|ırlar` | `ah\|ırl\|ar` |
| nonce | `harnış-lar-ı` | `har\|n\|ışları` | `h\|arn\|ış\|ları` |

Tam liste (kategori başına 5): `pilot/pilot_results.json` → `examples_tier_A` (paylaşım kopyasında yok).

## 4. Ana sete etkisi

- Ana set adayı (`tr_morph_v1_main.json`, 2 000 sözcük) değişmeden kalıyor.
- Adım 6, ana setin dondurulmasıdır ve **kullanıcı onayı gerektirir**. Onaydan sonra ana set
  aynı kodla puanlanır (adım 7).
