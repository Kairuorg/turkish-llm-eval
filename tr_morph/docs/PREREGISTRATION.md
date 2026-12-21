# TR-MORPH v1: ön kayıt

**Tarih:** 2026-12-20. **Uygulama planı adımı:** 3 (`RESEARCH_DESIGN.md` §7).
**Durum:** Ön kayıt. Bu belge commit'lendikten sonra gerçek veriyle (pilot dahil) puanlama
başlayabilir. Bu tarihe kadar hiçbir TR-MORPH altın verisi üretilmedi ya da puanlanmadı.

Aşağıdaki dosyalar, kod ve eşikler bu hâlleriyle dondurulmuştur. Değişiklik ancak yeni sürümle
(`v1.1`) yapılabilir: gerekçe yazılır ve bu kayıt silinmez (`EXPERIMENT_PROTOCOL.md` §2 madde 5).

> Not: `METRIC_DEFINITIONS.md` ve `EXPERIMENT_PROTOCOL.md` başlıklarında hâlâ "TASLAK,
> onaylanmadı" yazıyor. Bu dosyalar 2026-12-15'te onaylandı (`APPROVALS.md`). Hash'leri
> değişmesin diye başlıkları düzeltilmedi.

## 1. Dondurulan belgeler

| Dosya | Son commit | SHA-256 |
|---|---|---|
| `RESEARCH_DESIGN.md` | `0dfd704` | `3106ad36595d1fd9bfbd00044a52bb1c9af685a6d15c7cf683c59d6e004a20ce` |
| `METRIC_DEFINITIONS.md` (§8 uygulama notları dahil) | `88526c2` | `3a313c492eaea350c81d1411db7bc5b2b06f4eacbed863cd577fce52c58acdf9` |
| `EXPERIMENT_PROTOCOL.md` | `0dfd704` | `886f4cfe0bd971d0777a711113775271f3fecacceeec751a82d17bf955806825` |
| `DATASET_SOURCES.md` | `0dfd704` | `54ab4039aa1fd542de731b9768d23122d8517fa19d81ed9cc11e50702c02a9c5` |
| `APPROVALS.md` | `2c6021e` | `87371ed3ec009266980e61801a4f94dea86c4b05a24f3223be78f3d65a4193a1` |
| `schema/tr_morph_v1.schema.json` | `0dfd704` | `604c22002ed59977075747edcb8f3e05c03a63b7794a2bb8a2b7e242919a9284` |

## 2. Dondurulan puanlama kodu ve testler

Yollar `tr_morph/scripts/` altındadır.

| Dosya | Son commit | SHA-256 |
|---|---|---|
| `trmorph_boundaries.py` | `88526c2` | `15ecc0c4a5fbd384d60d1e0b6ae91b415238ac32448a4a36e193693e7f714387` |
| `trmorph_metrics.py` | `88526c2` | `fec5e57b3faf13b7e12fee56b936b8600dbfddf391c0658f641c1fc3a76896c8` |
| `trmorph_stats.py` | `88526c2` | `1481cf3ca8243ba26e3b6af2f73fe50fb3c72b5afadc473add5430ca89ba99f5` |
| `tests/test_trmorph_boundaries.py` | `88526c2` | `68008914f824c278dc4ccf3ec8bc7f10f740bc1a603b238e6a0c3d30d582bee9` |
| `tests/test_trmorph_metrics.py` | `88526c2` | `ccbbe2f3fd6bc66bc4c322b508a17fb56ce4b25d328e35195dbbb8a03e2c5b07` |
| `tests/test_trmorph_stats.py` | `88526c2` | `3d0834d823d95a21644443f3dfc587a899acca7c979aa154b56e5277b493ffde` |
| `probe_offsets.py` (adım 3 denetimi) | `084fad8` | `febbf7051ad4b52098fa003946c62d6e9eebc0b0ef2e8db25a91fdbc684186cf` |

2026-12-20 durumu: 25 yapay test geçiyor (sanal ortam, Python 3.10.12, pytest 7.4.3) ve
ruff temiz. Testlerde yalnız elle kurulmuş `T`/`G` çiftleri kullanıldı, gerçek altın veri
kullanılmadı.

Henüz yazılmamış betikler (üretici, dönüştürücü, `validate_dataset.py`, `score_tokenizers.py`
sarmalayıcısı, `report.py`) adım 4'te yazılacak. Bunlar yalnız yukarıdaki saf fonksiyonları
çağırır. Metrik ve sınır mantığı bu dosyaların dışında yeniden tanımlanmaz.

## 3. Tokenizer'lar ve ortam

| Model | Revizyon | `tokenizer.json` SHA-256 |
|---|---|---|
| Bilge-9B-base | `80a1afc` | `a4dec2a3a50d29eadfda1e2a9ccf2d346dc91064045b0658662e97b4cd106ef1` |
| Qwen3-8B-Base | `49e3418` | `c0382117ea329cdf097041132f6d735924b697924d6f6fc3945713e96ce87539` |

Bu hash'ler, indirme sırasında alınan `*.sha256` kayıtlarıyla aynıdır.

**Ortam:** ağsız tokenizer kapsayıcısı (`tokenizers`)
(`sha256:9c0a3aab4992ff9f4f711e9bb21f5cdf37946120e0bd63f0b942a16ad04087bc`), Python 3.12.3,
`tokenizers` 0.22.2, `transformers` 5.5.4. Kapsayıcı `--network none --read-only` çalışır;
yalnız iki `tokenizer.json` salt okunur bağlanır. Model ağırlıkları yüklenmez.

## 4. Birincil uç nokta ve analiz (değişmez)

- **Birincil uç nokta:** Kategori makrosu BF1 farkı (`Bilge − Qwen3`). Hesap katman A'da,
  bağlam C2'de ve eşleşen altın küme `G*` ile yapılır.
- **Aralık:** Aile düzeyinde eşleştirilmiş cluster bootstrap kullanılır. B = 10 000, tohum
  2026, yüzdelik %95 aralık, doğrusal ara değer.
- **Diğer her şey betimseldir:** öteki metrikler, kategoriler, katman B ve C, C1/C3/C4,
  `G₁`-only sonuçlar, BF0.5, kontrollü analizler. Bunlar için p değeri raporlanmaz.
- Kontrol kategorisi BF1 kategori makrosuna girmez (BR tanımsızdır). Bu kategori aşırı bölme
  oranıyla değerlendirilir (`METRIC_DEFINITIONS.md` §8).
- Yorum kuralları `METRIC_DEFINITIONS.md` başındaki üç maddedir ve raporun başına konur.

## 5. Önceden sabit eşikler

| Eşik | Değer | Kaynak |
|---|---|---|
| Katman A geçerlilik kontrolünü geçme oranı (pilot, kategori başına) | ≥ %90 | Protokol §7 |
| Ofset çapraz kontrolü (pilot, rastgele 50 sözcük) | 50/50 | Protokol §7 |
| Pilotta kategori başına sözcük | ≥ 15 | Protokol §7 |
| Belirlenim: aynı girdiyle iki koşu | Bayt düzeyinde aynı | Protokol §6–7 |
| Katman B hattı ile katman C (insan) arasındaki sınır F1'i | ≥ 0,95 olmalı; değilse katman B yalnız betimsel kalır | Protokol §4.4 |
| Uydurma sözcük | Sıklık listesinde yok; kök hiçbir sözlükte tek token değil; gerçek sözcüğe edit distance ≥ 2 | Protokol §3.3 |

## 6. Adım 3'te, veri görülmeden sabitlenenler

### 6.1 Bayt bölünmesi tespiti gerçek ofsetlerle doğrulandı

`METRIC_DEFINITIONS.md` §8'de açık kalan madde buydu. `probe_offsets.py` ile, 10 yapay ya da
çok yaygın dizgi üzerinde iki tokenizer denendi. Ham çıktı
`prereg/offset_probe.jsonl` dosyasında (SHA-256
`ca7a8876609b459258caf7a0f47d6dff5650759f0145f76c2389c75baa7524dd`). Aynı komut iki kez
koşuldu ve çıktılar bayt düzeyinde aynıydı.

| Tokenizer | C1 + C2 (NFC): yeniden kurma | C1 + C2: bayt bölünmesi işareti = gerçek | Gerçek bölünme sayısı (NFC) |
|---|---|---|---|
| Bilge | 20/20 | 20/20 | 0 |
| Qwen3 | 20/20 | 20/20 | 1 (` ğğğ`) |

- Ofsetler kod noktası cinsindendir. Token baytları birleşince girdiyle birebir aynı çıkıyor.
- Bölünen bir karakterin iki parçası aynı karakter aralığını alır. Mevcut kural ("önceki token
  bitmeden başlayan token") bu durumu doğru işaretler. **Kural değişmedi.**
- Tespit yöntemi şöyle kontrol edildi: token baytları UTF-8 karakter başlangıçlarıyla
  karşılaştırıldı (gerçek değer).

### 6.2 NFD sağlamlık kontrolü yalnız Bilge'ye uygulanır

Qwen3 girdiyi NFC'ye çevirir, dolayısıyla NFD girdinin tokenları C2 ile aynıdır. Ancak birleşik
karakterlerde bitiş ofseti eksik kalabilir (10 durumdan 3'ünde ofsetler sözcüğün sonuna
ulaşmadı). Bu yüzden Qwen3 için NFD koşulu raporlanmaz. Bilge'de normalizasyon yoktur ve NFD
girdide bayt bölünmesi gerçekten oluşur (10 durumdan 9'unda). Tespit 10/10 doğru çalıştı. Bu
kontrol betimseldir (`EXPERIMENT_PROTOCOL.md` §5).

### 6.3 Bağlam şablonları

| Kod | Kurulum |
|---|---|
| C1 | `{w}` |
| C2 | `" " + {w}` |
| C3 | `{W}`: yalnız ilk harf Türkçe kuralla büyütülür (`i → İ`, `ı → I`, diğerleri `str.upper()`); sınırlar aynı ofsetlerle ölçülür |
| C4 | `Metinde {w} sözcüğü geçiyor.`: sözcük aralığı `[8, 8 + |w|)` |

C4 şablonu bu ön kayıtta seçildi. Şablon kısa ve üst dil (metalinguistic) bir cümledir, bu
nedenle sözcük türünden ve ekinden bağımsız olarak dilbilgisi açısından tutarlıdır. Önündeki ve
ardındaki karakterler (boşluk) her sözcükte aynıdır.

## 7. Adım 4'ten önce kapanması gereken açık kararlar

Bunlar veri seti kaynaklarını ve kontrolleri etkiler. Birincil uç noktanın tanımını, metrikleri
ve eşikleri değiştirmez. Karar verildiğinde, veri görülmeden, bu dosyaya tarihli bir ek olarak
yazılır.

1. Sıklık kaynağı (`DATASET_SOURCES.md` §4)
2. CC BY-SA (UD) sözcüklerinin kullanımı
3. MorphScore lisansının doğrulanması ve Morpho Challenge
4. İsteğe bağlı 100 sözcüklük insan kontrolü
5. Zemberek doğrulaması: Java ve indirme onayı. Katman A üreticisinin Zemberek mi yoksa kendi
   kural tabanlı üreticimiz mi olacağı buna bağlı (`EXPERIMENT_PROTOCOL.md` §4.2 madde 2).

## Ekler

### Ek 1: §7 kararları (2026-12-20, veri görülmeden)

Kullanıcı kararı Claude'a bıraktı ("karar ver"). Gerekçeler aşağıda. Kararların hiçbiri §4–5'i
değiştirmez.

| # | Karar | Gerekçe |
|---|---|---|
| 1 | **Sıklık kaynağı: Türkçe Vikipedi dökümü** (tek tarihli döküm; dosya adı ve SHA-256 indirmede bu eke yazılır). Yalnız sözcük sıklığı sayılır, metin dağıtılmaz. Katmanlar milyonda sıklıkla: yüksek ≥ 10, orta 1–10, düşük > 0 ve < 1, derlemde yok = 0. | `low_frequency` kategorisi "gerçek ama seyrek" sözcük ister. UD (~60 bin cümle) ve TrMor2018 (~35 bin cümle) bu ayrımı yapamayacak kadar küçük. Sıklık sayısı türetilmiş bir istatistiktir, BY-SA metni dağıtılmaz. Sınırlılık: ansiklopedik metin türü. Rapora yazılır. |
| 2 | **UD (CC BY-SA 4.0) kullanılır**, yalnız kök ve sözcük örneklemi için (IMST hariç, NC). Set kapalı kalır; ileride yayımlanırsa CC BY-SA 4.0 ile yayımlanır. | Tek sözcük listesi için ShareAlike riski düşük. Sıklık kaynağı da BY-SA olduğu için tek ve tutarlı bir lisans kararı olur. |
| 3 | **MorphScore verisi ve Morpho Challenge v1'de kullanılmaz.** MorphScore uyumlu gövde ölçüsü (`METRIC_DEFINITIONS.md` §3.9) kendi setimizde hesaplanır; bunun için dış veri gerekmez. | Lisansları doğrulanmadı (`DATASET_SOURCES.md` §5: doğrulanamayan lisans altın veriye girmez). Morpho Challenge sitesinin TLS sertifikası geçersiz. |
| 4 | **100 sözcüklük insan kontrolü yapılmaz.** Gümüş hattın hata tahmini katman C (ecerkmen, 270 sözcük) ile yapılır (§5 eşiği). | Etiketleyecek kimse yok (2026-12-15 kararı). Bir kişi sonradan bulunursa ayrı bir ek olarak, yalnız betimsel yapılır; hiçbir eşiği etkilemez. |
| 5 | **Katman A için kendi kural tabanlı üreticimiz yazılır.** Zemberek ve TRmorph yalnız çözümleyici olarak kullanılır (katman B ve katman A geçerlilik kontrolü). İkisi de **ana makineye kurulmaz**; ayrı araç kapsayıcılarında (`--network none`, salt okunur) çalışır. Zemberek JAR'ı ve TRmorph kaynağı birer kez indirilir; sürüm, commit ve SHA-256 bu eke yazılır. | Üretici sınırları kendisi kurduğu için Zemberek üretici çıktısının biçimini doğrulamaya gerek kalmaz (`EXPERIMENT_PROTOCOL.md` §4.2 madde 2). Katman B iki çözümleyicinin uyuşmasını gerektirdiği için Zemberek yine şart. Ana makinede Java olmaz, üretim servisi etkilenmez. |

### Ek 2: Adım 4 uygulama kararları (2026-12-20, aday set üretilmeden önce)

Bu kararlar, kural ve araçların elle seçilmiş deneme sözcükleriyle (ör. `gelmiyor`, `evleri`,
`kitabımdan`) denenmesinden sonra alındı. Hiçbir aday set üretilmeden ve hiçbir tokenizer
puanlanmadan yazıldı. §4–5 değişmedi.

**Kaynaklar ve araçlar.** Kaynaklar `DATA/raw/` altındadır
(kapalı).

| Kaynak | Sürüm | Doğrulama |
|---|---|---|
| Türkçe Vikipedi `pages-articles1` (4 parça) | 20261201 | Wikimedia SHA-1 değerleri, 4/4 OK |
| Zemberek `zemberek-full.jar` | 0.22.0 | SHA-256 `66583a57…02b4`, yayıncının `.sha256` değeriyle aynı |
| Zemberek kök sözlüğü (`tr/master-dictionary.dict`, JAR içinden) | 0.22.0 | SHA-256 `7d4d4eaf…a01f` |
| TRmorph (MIT) | `fbceb1133f`; `segment.fst` SHA-256 `d7a6d462…d38e` | foma 0.10.0 ile derlendi |
| UD Turkish: BOUN, Kenet, Penn, Atis, Tourism, FrameNet (CC BY-SA 4.0) | `09521f40c9`, `16a29ae04b`, `56d796d11d`, `1e4176102c`, `20093fb423`, `7d9fb8fcdd` | git commit |
| ecerkmen/turkish-tokenization-part1 (MIT) | `cebac6780e`; CSV SHA-256 `cd1874c1…9348` | git commit |
| Araç imajı `tr-morph-tools:v1` | `sha256:8b9a8ae9…98b` (python:3.12-slim, OpenJDK 21.0.13.1, foma 0.10.0) | `tr_morph/scripts/tools/Dockerfile` |

**Sıklık listesi.** İlk sayım (v0) tablo biçimlendirmesini ve ad alanlı bağlantıları
(`align`, `style`, `Kategori:`) da sözcük olarak saydı. Bu sayım yalnız listenin başına
bakılarak atıldı (`*.v0.tsv` olarak saklanıyor). Sözcük verisi kullanılmadı. Geçerli liste
tablo satırları ve ad alanlı bağlantılar çıkarılarak yeniden sayıldı (`trmorph_freq.py`). Sonuç:
2 183 352 farklı sözcük ve 129 908 729 token
(`trwiki_20261201_freq.tsv`, SHA-256 `f72509d1befd266cdff8a1baa392aab7dca54b03f1165fcac537025c0049a419`).

**Katman A**

1. **Kökler:** Zemberek sözlüğünden; yalnız küçük Türkçe harf (şapkasız); ad, sıfat ya da
   `-mAk` fiil; izinli öznitelikler `Voicing`, `NoVoicing`, `LastVowelDrop`, `Doubling`,
   `InverseHarmony`, `Aorist_A`, `Aorist_I`. Sözlükte birden çok kez geçen biçimler atılır.
   Lemma sıklığı milyonda ≥ 1 olmalı. Kök (fiillerde gövde) tek morfemli olmalı: Zemberek'in
   bütün çözümlemeleri bölünmemiş olmalı ve TRmorph'un normalleştirilmiş çıktılarından biri
   bölünmemiş olmalı. Örnekleme: 420 ad/sıfat + 180 fiil, tohum 2026.
   **Ek kural (küçük ölçekli deneme koşusundan sonra, tam aday setten önce):** Deneme
   koşusunda tokenizer puanlanmadı ve çıktısı kullanılmadı. Bu koşuda sözlükte tek kök olarak
   duran bir bileşik (`büyükbaş`) görüldü. Bu yüzden iki ad/sıfat lemmasına (her biri ≥ 3 harf)
   bölünebilen ad/sıfat kökleri dışlanır (`is_compound`). Kural ihtiyatlıdır: bazı tek
   morfemli sözcükleri de dışlar (ör. `aksiyom`). Bu yalnız örneklem havuzunu küçültür.
   Ayrıca katman B `control` için örneklem 1 500'den 3 000 sözcüğe çıkarıldı, çünkü denemede
   kuralı geçme oranı %13'tü. Denemede katman C hattının insanla uyuşması da görüldü
   (birincil segmentasyon 270'te 244 eşit). Bu sonuca göre hiçbir kural değiştirilmedi.
2. **Üretici:** `trmorph_phon.py` (kural tek yerde, §4.1). Ek zincirleri `trmorph_generate.py`
   içinde sabittir.
3. **Geçerlilik kontrolü yüzey segmentasyonu üzerinden yapılır** (protokol §4.2 madde 3'ün
   uygulaması): üretilen segmentasyon iki çözümleyicinin ortak segmentasyon kümesinde olmalıdır.
   TRmorph'un etiket çıktısı karşılaştırma için fazla dağınık olduğundan morfem etiketleri
   karşılaştırılmaz. Ortak kümede başka segmentasyonlar da varsa `ambiguity = true` olur ve
   bunlar alternatif olarak eklenir (`structural_ambiguity`). Kaynaştırma harfini önceki
   morfeme bağlayan sürüm her zaman `buffer_attachment` alternatifi olarak eklenir.
4. **TRmorph normalleştirmesi:** Yalnız tireler silinince sözcüğü veren çıktılar tutulur. Her
   çıktıya iki kuralla bir varyant eklenir: `a-ma`/`e-me`/`ya-ma`/`ye-me`/`ya-cak`/`ye-cek`
   parçaları birleştirilir (kök hiçbir zaman birleştirilmez) ve `-yor`'dan önceki yüksek ünlü
   eke taşınır (`gel-mi-yor` → `gel-m-iyor`). Bunlar Zemberek'le ve bizim kuralımızla aynı
   gösterim farklarıdır; deneme sözcüklerinde görüldü.
5. **Kategori kuralı** (ilk eşleşen birincil, diğerleri ikincil): ≥ 4 ek → `complex_chain`;
   ≥ 1 sayılan ses değişimi → `morphophonemic`; yapım eki var → `derivational`; tek ve uyuma
   giren ek → `vowel_harmony`; kalan → `inflectional`. Sayılan ses değişimleri: kök yumuşaması,
   ünlü düşmesi, ikizleşme, ek sonu k → ğ, `-(I)yor` öncesi ünlü düşmesi, D/C sertleşmesi.
   Ünlü uyumu ve kaynaştırma harfleri düzenli kurallar olduğu için sayılmaz.
6. **Aile ataması:** Aileler rastgele sırayla dolaşılır ve her aileden en çok 8 biçim alınır.
   Önce pilot kotaları, sonra ana set kotaları doldurulur. Bir aile yalnız bir bölmeye girer.

**Uydurma sözcükler**

7. Her uydurma sözcük, kökü değişmeyen gerçek bir katman A sözcüğünün eşidir. Ek zinciri
   aynıdır; uydurma kökün hece sayısı, son ünlüsü ve son ses türü gerçek kökünkiyle aynıdır;
   ek yüzeyleri birebir aynı çıkmalıdır. Her uydurma kökten tek bir biçim üretilir.
8. "Gerçek sözcük" = sıklık listesinde en az bir kez geçen biçim. Edit distance ≥ 2 kuralı
   hem uydurma köke hem uydurma biçimin tamamına uygulanır. Sözlük kontrolü bayt düzeyi BPE
   yazımıyla yapılır (`kök` ve `␠kök`).

**Katman B ve C**

9. **Kaynak:** Altı UD ağaç bankasının FORM sütunu; Türkçe kuralla küçük harf, yalnız harf,
   uzunluk ≥ 3. Katman A köklerinden birinin lemmasını taşıyan sözcükler dışlanır.
10. **`low_frequency`:** Sıklık bandı `low`. Ortak birincil segmentasyon en az 2 morfemli
    olmalı.
11. **`control`:** Sıklık bandı `high` ya da `mid`. Zemberek'in bütün çözümlemeleri bölünmemiş
    olmalı, sözcük TRmorph'un normalleştirilmiş çıktıları arasında olmalı ve en az bir Zemberek
    çözümlemesi ad ya da sıfat olmalı.
12. **Birincil segmentasyon:** Ortak segmentasyonlar arasında en çok sınır içeren (eşitlikte
    alfabetik ilk). Diğer ortak segmentasyonlar alternatif olarak eklenir. B ve C sözcüklerinde
    ses değişimi sayılmaz; zorluk morfem sayısı ve belirsizlikten hesaplanır.
13. **Katman C:** ecerkmen segmentasyonu altın olarak değiştirilmeden kullanılır. Hattın
    (katman B) çıktısı ayrıca kaydedilir. Hat ile insan arasındaki F1 (§5 eşiği) pilotta bu
    iki değer karşılaştırılarak hesaplanır. Şema `split` alanında yalnız pilot/main kabul
    ettiği için katman C kendi dosyasında `split = "main"` ile tutulur; aile kimlikleri `ext-`
    önekiyle ayrılır.
14. **Aile sayısı:** B sözcükleri çoğunlukla tek sözcüklük aile oluşturur. Bu yüzden toplam
    aile sayısı ~350 hedefini aşabilir. Gerçek sayı raporlanır.

### Ek 3: Adım 4 çıktıları (2026-12-20)

Aday setler `a70b1fc` + `05c7e51` koduyla üretildi
(`trmorph_build.py`, tohum 2026). İki ayrı koşu bayt düzeyinde aynı çıktıyı verdi.
`trmorph_validate.py` üç dosyada 0 hata buldu. Dosyalar kapalıdır:
`DATA/work/candidates/`. Sayımlar
`prereg/build_report_step4.json` dosyasındadır.

| Dosya | Sözcük | Aile | SHA-256 |
|---|---|---|---|
| `tr_morph_v1_pilot.json` | 200 (A 165, B 35) | 78 | `6816543e5cebbde225139aac5d75b4d133e239fa61652766cebf7c2f943cbfea` |
| `tr_morph_v1_main.json` (aday, adım 6'da dondurulacak) | 2 000 (A 1 650, B 350) | 770 | `92d2c9edd9022cc78402d3252cfa3a5560ac45a30d0a4054810b7d2e6e10db68` |
| `tr_morph_v1_layer_c.json` | 270 (C) | 189 | `24d277445d59fa4fbc9c1c9bb2edc874acd319ef2ac901a7fbf77935046c3a86` |

- Kategori kotalarının hepsi doldu (pilot 30/30/30/25/25/25/20/15, ana set
  300/300/300/250/250/250/200/150).
- Katman A geçerlilik kontrolünü geçme oranı (aday havuzu): ünlü uyumu %99,6, çekim %99,6,
  yapım %99,8, ses değişimleri %97,3, uzun zincir %98,7. Örneklenen 600 kökün 375'i tek
  morfemli çıktı.
- Katman B: düşük sıklıklı 1 500 adaydan 1 097'si, control 3 000 adaydan 421'i kuralı geçti.
- Ana sette 1 109 sözcük derlemde yok (`absent`); 250'si uydurma, kalanı üretilmiş gerçek
  biçimlerdir. Protokol §4.2 madde 5 gereği bu katman ayrıca raporlanacak.
- Aile sayısı (78 + 770) ~350 hedefini aşıyor (Ek 2 madde 14). B sözcükleri ve her uydurma
  kök kendi ailesini oluşturuyor.
- Hiçbir tokenizer puanlanmadı. Sıradaki adım 5: pilot.

### Ek 4: Pilot (adım 5, 2026-12-20)

Pilot bütün ölçütleri geçti (`PILOT_RESULTS.md`). Hat ile insan arasındaki sınır F1'i 0,973;
§5 eşiği (≥ 0,95) geçildi. Metrik ve kural değişikliği yapılmadı, `v1.1` yok. Puanlama
kodu: `32a888f`, `d6f1af4`. Ana set adayı (Ek 3) değişmedi. Dondurulması (adım 6) kullanıcı
onayını bekliyor.

### Ek 5: Ana set donduruldu (adım 6, 2026-12-20)

Kullanıcı onayı: "devam" (pilot raporundan sonra, dondurma sorusuna yanıt olarak).
Ana set ve katman C, değiştirilmeden `DATA/frozen/`
altına salt okunur kopyalandı. Hash'ler Ek 3'tekilerle aynıdır:

| Dosya | SHA-256 |
|---|---|
| `tr_morph_v1_main.json` | `92d2c9edd9022cc78402d3252cfa3a5560ac45a30d0a4054810b7d2e6e10db68` |
| `tr_morph_v1_layer_c.json` | `24d277445d59fa4fbc9c1c9bb2edc874acd319ef2ac901a7fbf77935046c3a86` |

Ana puanlama (adım 7) yalnız bu dosyalarla ve pilottaki kodla (`32a888f`, `d6f1af4`)
yapılır. Raporun eksik kalan betimsel tabloları için yazılacak ek kod
(`EXPERIMENT_PROTOCOL.md` §8, `METRIC_DEFINITIONS.md` §5) metrik tanımlarını değiştirmez.

### Ek 6: Ana puanlama (adım 7, 2026-12-20)

Dondurulmuş ana set (Ek 5) önceden yazılmış kodla bir kez puanlandı. Sonuçlar
`TR_MORPH_V1_RESULTS.md` dosyasında. Birincil uç nokta: kategori makro BF1 farkı
(Bilge − Qwen3) +0,002 [−0,023; +0,028]. Tablo kodu (`957982f`) ana veriden önce commit'lendi.
Sonradan tek bir düzeltme yapıldı (`74bbc66`): rapor, pilot sözcüğü olmayan setlerde
çökmesin diye; metrik değişmedi. Ham satırların SHA-256'sı `13cf919427e0…2615`; iki koşu
bayt düzeyinde aynı.
