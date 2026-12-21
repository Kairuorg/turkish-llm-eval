# TR-MORPH v1: sonuçlar (Faz 2, model düzeyinde morfolojik tercih)

**Tarih:** 2026-12-21. **Uygulama planı adımı:** 2.7 (`PHASE2_PROTOCOL.md` §6).
**Ön kayıt:** `PHASE2_PROTOCOL.md` Ek 1–6. Ana set (`phase2_main.json`) Ek 4'te donduruldu ve
Ek 3'teki kodla, model başına bir kez puanlandı. Pilot sonuçları (`PHASE2_PILOT_RESULTS.md`)
bu sonuçlarla birleştirilmez.

> **Yorum kuralları (talepten, değişmez).**
> 1. Faz 1 (tokenizer) ve Faz 2 (model) puanları tek bir başarı puanında birleştirilmez.
> 2. Olasılık düzeyindeki tercih, üretimde doğru kullanımın ya da "anlama"nın kanıtı değildir.
>    Ölçülen tek şey şudur: model, aynı bağlamda kurala uygun biçime kurala aykırı eşinden
>    daha yüksek olasılık veriyor mu?
> 3. Eğitim verisine erişim yok. Hiçbir biçim için "eğitimde görülmedi" denmez. Ezber ile
>    genelleme ayrımı yalnız uydurma köklerle ve dolaylı olarak yapılır.

## Özet

1. **Birincil uç nokta: iki model de şansın belirgin üstünde, aralarında fark yok.**
   G1, F1 çerçevesi, ham LL, 7 tür makro doğruluk: Bilge **0,789** [0,763; 0,813], Qwen3
   **0,782** [0,755; 0,807]. İki aralık da 0,5'in çok üstünde. Eşli fark (Bilge − Qwen3)
   **+0,007 [−0,028; +0,041]** (1 024 çift, 974 aile, B = 10 000). Aralık sıfırı içeriyor ve
   ±0,04'ten büyük bir makro farkı dışlıyor.
2. **Aynı ortalama, farklı tür profili** (ikincil, betimsel):
   - Ünlü uyumu iki modelde de neredeyse tavanda (UU 0,93 / 0,96; YU 0,97 / 0,98).
   - **Kaynaştırma harfinde Qwen3 önde:** 0,900 / 0,667; fark −0,233 [−0,324; −0,144].
   - **Ünlü düşmesinde Bilge önde:** 0,806 / 0,500; fark +0,306 [+0,172; +0,439]. Qwen3 bu
     türde şans düzeyinde. Bu türde ihlalli biçimlerin bir kısmı yaşayan değişkenlerdir
     (Ek 2 madde 5); sonuç bu nedenle temkinle okunmalı.
   - **Ek sırasında Qwen3 önde:** 0,793 / 0,693; fark −0,100 [−0,181; −0,019].
   - Ünsüz benzeşmesi ve kök sonu yumuşamasında aralıklar sıfırı içeriyor. Kök sonu
     yumuşaması Bilge'nin en zayıf, Qwen3'ün ikinci en zayıf türü (0,633 / 0,587); Qwen3'ün
     alt sınırı 0,497.
   - Tür başına 7 karşılaştırma çoklu karşılaştırma düzeltmesi olmadan verilmiştir.
3. **Gerçek − uydurma kök farkı** (anahtar ikincil, 6 tür): Bilge **+0,082 [+0,030; +0,134]**,
   Qwen3 +0,022 [−0,024; +0,070]. Uydurma köklerde Qwen3 daha yüksek (0,818 / 0,744; fark
   −0,073 [−0,122; −0,026]); gerçek köklerde fark yok (−0,013 [−0,059; +0,033]). Bilge'nin
   tercihi bilinen köklerde daha güçlü. Bu ezberle **uyumludur**, ama protokol gereği kanıt
   sayılmaz.
4. **Model sıralaması çerçeveye ve normalizasyona duyarlı.** Yalın sözcük çerçevesinde (F2)
   Bilge önde (+0,090 [+0,056; +0,123]); token başına LL'de Qwen3 önde (−0,096 [−0,138;
   −0,054]); bayt başına LL'de fark yok. Birincil uç nokta önceden F1 ham LL olarak
   sabitlendi. Diğer satırlar, "hangi model daha iyi" sorusunun ölçüm seçimine bağlı
   olduğunu gösteriyor.
5. **Token sayısı karıştırıcısı.** Marj ile Δtoken arasında negatif ilişki var (Spearman
   Bilge −0,30, Qwen3 −0,24): doğru biçim daha az tokenla yazıldığında ham LL avantajı
   büyüyor. Eşit token alt kümesinde makro doğruluk Bilge 0,752, Qwen3 0,780. Bu alt kümeler
   modelden modele farklı maddelerden oluşur; eşli bir karşılaştırma değildir.
6. **G2 (few-shot tamamlama) iki modelde de düşük:** tam eşleşme Bilge 0,197, Qwen3 0,117.
   İstem uzunlukları farklı olduğu için (§2) modeller arasında karşılaştırılmaz.
7. **Faz 1 ile ilişki zayıf ve yalnız betimsel.** Çifti doğru bilinen ve bilinmeyen maddeler
   arasında, doğru biçimin Faz 1 BF1 ortalaması 0,04'ten az farklı. Tokenizer'ın morfem
   sınırına uyumu ile modelin kurala uygun biçimi tercih etmesi arasında bu veride belirgin
   bir bağ görünmüyor. Nedensellik iddiası yok.

## 1. Koşu, kapılar ve bütünlük

| | Bilge | Qwen3 |
|---|---|---|
| Pencere | 2026-12-21 01:10–04:47 (gece) | 2026-12-21 09:01–15:41 (gündüz, Ek 5 sapması) |
| Süre | 13 044 sn (3,6 sa) | 23 980 sn (6,7 sa) |
| Çıkış / OOM / watchdog | 0 / yok / durdurmadı | 0 / yok / durdurmadı |
| üretim servisi sağlık ucu taban → adım medyanı | 46,48 → 48 ms | 46,59 → 48 ms |
| Satır sayısı | 4 438 | 4 438 |
| Satır dosyası SHA-256 öneki | `a4a46a3ddb16a074` | `67ce064b474098d1` |
| Belirlenimcilik (20 madde, maks \|ΔLL\|) | 0 | 0 |

- Ek 3'teki 11 betik hash'i rapordan önce yeniden hesaplandı; hepsi aynı.
- Donmuş ana set SHA-256 `3b29518fffba55e5…`, Ek 3 ve Ek 4 ile aynı.
- Hassasiyet BF16 gövde + FP32 lm_head + FP32 `log_softmax`. FP32 kapısı pilotta geçti
  (100/100 marj işareti uyumu, iki model); ana sette FP32 tekrar koşulmadı.
- Her türde ≥ 15 madde: 6 türde 150, ünlü düşmesinde 124 (Ek 2 madde 5).
- Anadili kontrolü (Ek 5): 97/100; bütün türler ≥ 0,92. **Hiçbir tür birincil uç noktadan
  çıkarılmadı.**
- Satır dosyaları ve madde düzeyi BF1 (`phase2_main_bf1.json`, SHA-256 `1707ec1f473db18c…`)
  kapalı veri dizininde kalır. Depoda yalnız toplu sonuç var:
  `main/phase2_main_report.json`.

## 2. Tablolar

Üretim: `phase2_report.py` → `phase2_results_md.py`. Sayılar elle girilmedi. Köşeli
parantezler %95 aile bootstrap aralığıdır (B = 10 000, tohum 2026); G2'de Wilson aralığı.

<!-- generated by phase2_results_md.py; do not edit by hand -->

### G1: minimal çift doğruluğu (F1 çerçevesi, ham LL, aile bootstrap'ı)

|  | bilge | qwen3 | Fark (bilge − qwen3) |
|---|---|---|---|
| **Makro (birincil)** | 0,789 [0,763; 0,813] | 0,782 [0,755; 0,807] | 0,007 [-0,028; 0,041] |
| Ünlü uyumu (kalın-ince) (UU, n=150) | 0,933 [0,892; 0,970] | 0,960 [0,926; 0,987] | -0,027 [-0,080; 0,026] |
| Ünlü uyumu (düz-yuvarlak) (YU, n=150) | 0,967 [0,935; 0,993] | 0,980 [0,954; 1,000] | -0,013 [-0,051; 0,023] |
| Ünsüz benzeşmesi (SB, n=150) | 0,820 [0,753; 0,883] | 0,753 [0,684; 0,820] | 0,067 [-0,027; 0,163] |
| Kök sonu yumuşaması (YM, n=150) | 0,633 [0,548; 0,715] | 0,587 [0,497; 0,671] | 0,047 [-0,068; 0,160] |
| Kaynaştırma harfi (KH, n=150) | 0,667 [0,586; 0,745] | 0,900 [0,847; 0,948] | -0,233 [-0,324; -0,144] |
| Ünlü düşmesi (UD, n=124) | 0,806 [0,727; 0,882] | 0,500 [0,390; 0,608] | 0,306 [0,172; 0,439] |
| Ek sırası (ES, n=150) | 0,693 [0,622; 0,765] | 0,793 [0,728; 0,854] | -0,100 [-0,181; -0,019] |
| Gerçek kök (6 tür makro) | 0,827 [0,790; 0,863] | 0,840 [0,807; 0,873] | -0,013 [-0,059; 0,033] |
| Uydurma kök (6 tür makro) | 0,744 [0,706; 0,781] | 0,818 [0,784; 0,851] | -0,073 [-0,122; -0,026] |
| Gerçek − uydurma | 0,082 [0,030; 0,134] | 0,022 [-0,024; 0,070] | 0,060 [-0,006; 0,126] |

### Duyarlılık: çerçeve ve normalizasyon (makro)

| Çerçeve / skor | bilge | qwen3 | Fark |
|---|---|---|---|
| F1_raw | 0,789 [0,763; 0,813] | 0,782 [0,755; 0,807] | 0,007 [-0,028; 0,041] |
| F2_raw | 0,819 [0,795; 0,842] | 0,729 [0,702; 0,757] | 0,090 [0,056; 0,123] |
| F1_per_byte | 0,804 [0,779; 0,828] | 0,776 [0,752; 0,799] | 0,029 [-0,004; 0,060] |
| F1_per_tok | 0,573 [0,543; 0,602] | 0,669 [0,641; 0,697] | -0,096 [-0,138; -0,054] |

### Marj ve token sayısı (F1)

| Tür | Marj medyanı [Ç1; Ç3] bilge | Eşit token doğruluğu bilge | Marj medyanı [Ç1; Ç3] qwen3 | Eşit token doğruluğu qwen3 |
|---|---|---|---|---|
| UU | 5,64 [2,56; 8,27] | 0,875 (n=72) | 4,96 [3,11; 7,66] | 0,957 (n=117) |
| YU | 6,49 [3,95; 8,37] | 0,959 (n=74) | 6,14 [3,78; 8,44] | 0,975 (n=81) |
| SB | 2,44 [0,82; 4,44] | 0,784 (n=111) | 2,16 [0,17; 4,12] | 0,776 (n=98) |
| YM | 1,04 [-1,83; 3,60] | 0,622 (n=82) | 0,76 [-1,70; 2,65] | 0,613 (n=80) |
| KH | 1,58 [-0,79; 4,00] | 0,625 (n=88) | 3,90 [2,03; 7,00] | 0,888 (n=89) |
| UD | 2,43 [0,64; 4,31] | 0,802 (n=81) | 0,15 [-2,41; 2,87] | 0,463 (n=80) |
| ES | 2,38 [-0,52; 5,41] | 0,594 (n=69) | 3,35 [0,76; 6,18] | 0,787 (n=80) |

|  | bilge | qwen3 |
|---|---|---|
| Eşit token makro | 0,752 | 0,780 |
| Spearman(marj, Δtoken) | -0,300 | -0,237 |

### G2: few-shot tamamlama (model içi, betimsel)

| Model | Kök | n | Tam eşleşme [Wilson %95] |
|---|---|---|---|
| bilge | real | 150 | 0,227 [0,167; 0,300] |
| bilge | nonce | 150 | 0,167 [0,116; 0,234] |
| bilge | all | 300 | 0,197 [0,156; 0,245] |
| qwen3 | real | 150 | 0,147 [0,099; 0,212] |
| qwen3 | nonce | 150 | 0,087 [0,051; 0,143] |
| qwen3 | all | 300 | 0,117 [0,085; 0,158] |

### Kontroller

| Model | Yeniden koşu maks |ΔLL| | Geçti |
|---|---|---|
| bilge | 0,000000 | True |
| qwen3 | 0,000000 | True |

| Tür | n | Uyum | %80 altı |
|---|---|---|---|
| ES | 18 | 0,94 | False |
| KH | 11 | 1,00 | False |
| SB | 12 | 0,92 | False |
| UD | 15 | 1,00 | False |
| UU | 14 | 1,00 | False |
| YM | 14 | 1,00 | False |
| YU | 16 | 0,94 | False |

### Faz 1 ile ilişki (yalnız betimsel)

| Model | Çift sonucu | n | Doğru biçimin ort. BF1 (Faz 1, C4) |
|---|---|---|---|
| bilge | pair_correct | 807 | 0,316 |
| bilge | pair_not_correct | 217 | 0,279 |
| qwen3 | pair_correct | 808 | 0,340 |
| qwen3 | pair_not_correct | 216 | 0,321 |

İnsan kontrolü tablosu pilot setin maddeleriyle eşlenmiştir; form pilot setten alındı (Ek 6).

## 3. Yorum

- **Birincil soruya yanıt.** İki model de Türkçe biçimbilim kurallarına uyan biçimi,
  aynı çerçevede kurala aykırı eşine ortalamada yaklaşık 5 maddeden 4'ünde tercih ediyor.
  Bu düzeyde iki model ayırt edilemiyor. Bu, Faz 1'deki "ortalamada fark yok" sonucuyla
  aynı yönde, ama iki faz ayrı sorulara yanıt verir ve birleştirilmez.
- **Tür profilleri birbirini dengeliyor.** Bilge ünlü düşmesinde, Qwen3 kaynaştırma harfi ve
  ek sırasında önde. Makro ortalamadaki eşitlik bu zıt yönlü farkların toplamıdır.
  "Modeller aynı" demek yerine "ortalamaları aynı, güçlü yanları farklı" demek doğru olur.
- **Ünlü düşmesi sonucu iki nedenle temkin gerektirir.** (1) Tür yalnız gerçek köklerle
  kuruldu ve sıklık eşiği bu tür için kaldırıldı (Ek 2 madde 3 ve 5). (2) İhlalli biçimlerin
  bir kısmı derlemde geçen değişkenler. Qwen3'ün şans düzeyi, bu biçimleri "yanlış" saymamasını
  da yansıtıyor olabilir.
- **Gerçek − uydurma farkı.** Bilge'de pozitif ve aralığı sıfırı dışlıyor; Qwen3'te dışlamıyor.
  Bilge'nin avantajının bilinen köklerde toplanması ezberle uyumlu bir örüntüdür. Ancak
  eğitim verisine erişim olmadan bu bir kanıt değildir. Uydurma köklerin kurulumu türlere göre
  kısıtlıdır (YM yalnız k-sonlu çok heceli kökler, UD hiç yok).
- **Ölçüm seçimi sonucu değiştiriyor.** F2'de Bilge, token başına normalizasyonda Qwen3 önde.
  Ön kayıtlı birincil uç nokta bu yüzden önemlidir; tek bir "kazanan" ilan etmek için
  yeterli dayanak yok.
- **Pilot ile tutarlılık** (birleştirilmeden): Pilotta makro Bilge 0,743, Qwen3 0,779 idi.
  Ana sette tür profilleri (KH'de Qwen3, UD'de Bilge önde; YM zayıf türler arasında) aynı
  yönde.

## 4. Sınırlılıklar

1. **Olasılık ≠ kullanım.** Sonuçlar üretimde doğru kullanımın ya da anlamanın kanıtı değildir.
2. **Tek çerçeve.** Birincil sonuç tek bir sabit cümle çerçevesine (`Metinde {w} sözcüğü
   geçiyor.`) dayanır. Doğal bağlam cümleleri kullanılmadı (§2); F2 sonucu çerçeve etkisinin
   büyük olabildiğini gösteriyor.
3. **Anadili kontrolü yapay zeka destekli** (Ek 5). Form çoğunlukla kullanıcı tarafından
   dolduruldu; yer yer bir yapay zeka aracından yardım alındı ve hangi maddelerde alındığı
   kayıtlı değil. Kontrol tam bağımsız değildir; 0,97 uyum araçsız bir kontrolün
   vereceğinden yüksek olabilir. Tür çıkarma kuralı hiçbir türü çıkarmadı; sonuç bu
   değere bağlı değildir. Altın veri yine kural tabanlı üreticiden gelir; LLM altın kaynağı
   değildir.
4. **İhlal tanımları tek yönlüdür.** Örneğin ünsüz benzeşmesinde yalnız sertleşmenin
   yapılmaması (`kitapda`) sınandı (Ek 2 madde 2).
5. **Ünlü düşmesi** yalnız gerçek köklerle, 124 madde (hedef 150) ve gevşetilmiş sıklık
   eşiğiyle kuruldu.
6. **Çoklu karşılaştırma.** Tür düzeyindeki farklar düzeltmesiz %95 aralıklarla verildi;
   betimsel okunmalıdır. Birincil uç nokta tektir.
7. **Hassasiyet.** Ana koşu BF16 gövdeyle yapıldı; FP32 eşdeğerliği yalnız pilotta (50 çift ×
   2 çerçeve) doğrulandı.
8. **Koşu penceresi sapması.** Qwen3 gündüz koşuldu (Ek 5). Üretim servisi tabanı aynı pencerede
   yeniden ölçüldü, tolerans aşılmadı; puanlamaya etkisi beklenmez (belirlenimcilik
   kontrolü 0 fark).
9. **G2** modeller arasında karşılaştırılamaz (istem uzunluğu farkı) ve iki modelde de düşük.

## 5. Yeniden üretim

```bash
D=$TRMORPH_DATA/phase2
# Faz 1 BF1 girdisi (yalnız tokenizer; ağsız ortam)
python3 -B tr_morph/scripts/phase2_bf1.py phase2_main_bf1.json $D/frozen/phase2_main.json \
  bilge=<Bilge tokenizer.json> qwen3=<Qwen3 tokenizer.json>
# Analiz ve tablolar (Python sanal ortamı)
python phase2_report.py report.json $D/frozen/phase2_main.json \
  bilge=$D/runs/main/rows_bilge.jsonl qwen3=$D/runs/main/rows_qwen3.jsonl \
  --bf1 phase2_main_bf1.json \
  --human $D/candidates/phase2_ai_check.csv $D/candidates/phase2_human_check_key.json
# İnsan kontrolü tür eşlemesi pilot setle (Ek 6):
#   human(sheet, key, phase2_pilot.json["g1"]) → report["human_check"]
python phase2_results_md.py tables.md report.json
```
