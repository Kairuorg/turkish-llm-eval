# TR-MORPH Faz 2: model düzeyinde morfolojik tercih, protokol TASLAĞI

**Tarih:** 2026-12-20. **Uygulama planı adımı:** 8 (`RESEARCH_DESIGN.md` §7).
**Durum:** TASLAK, onay bekliyor.
- Bu belge yazılırken hiçbir model yüklenmedi, çıkarım yapılmadı.
- Faz 1 sonuçları (`TR_MORPH_V1_RESULTS.md`) bu tasarımda bir eşik ya da seçim için
  **kullanılmadı**. Faz 1'den yalnız üretici kuralları ve altyapı alınır.

> **Yorum kuralları (talepten, değişmez).**
> 1. Faz 1 (tokenizer) ve Faz 2 (model) puanları tek bir başarı puanında birleştirilmez.
> 2. Olasılık düzeyindeki tercih, üretimde doğru kullanımın ya da "anlama"nın kanıtı değildir.
>    Bu çalışma yalnız şunu ölçer: model, aynı bağlamda kurala uygun biçime kurala aykırı
>    biçimden daha yüksek olasılık veriyor mu?
> 3. Eğitim verisine erişim yok. Hiçbir biçim için "eğitimde görülmedi" denmez. Ezber ile
>    genelleme ayrımı yalnız uydurma köklerle ve dolaylı olarak yapılır.

## 1. Soru

Bilge-9B-base (`80a1afc`) ve Qwen3-8B-Base (`49e3418`), Türkçe biçimbilim kurallarına uyan
biçimleri kurala aykırı eşlerine olasılık düzeyinde tercih ediyor mu? Tercih uydurma köklerde de
sürüyor mu? Kural türlerine göre nasıl değişiyor?

## 2. Görevler

### G1: Minimal çiftler (birincil)

Her madde bir **doğru** ve bir **ihlalli** biçimden oluşur. İkisi aynı çerçeve cümlede yer
alır. İhlalli biçim, doğru biçimin üretiminde **tek bir kuralın kapatılmasıyla** elde edilir;
geri kalan her şey aynıdır.

| Kod | İhlal türü | Doğru / ihlalli | Üretimde kapatılan kural |
|---|---|---|---|
| V-UU | Ünlü uyumu (kalınlık-incelik) | evlerde / \*evlerda | `harmonize`, yalnız son uyumlu ek |
| V-YU | Ünlü uyumu (düzlük-yuvarlaklık) | gözümü / \*gözümi | `harmonize`, son I ekinde yuvarlaklık |
| V-SB | Ünsüz benzeşmesi (D/C) | kitapta / \*kitapda | `_devoice` |
| V-YM | Kök sonu yumuşaması | kitabı / \*kitapı | `_soften_left`, kök tonlaşması |
| V-KH | Kaynaştırma harfi | arabayı / \*arabaı | ek başı `(y)`/`(n)`/`(s)` tamponu |
| V-UD | Ünlü düşmesi | burnu / \*burunu | `_soften_left`, ünlü düşmesi |
| V-ES | Ek sırası | evlerimde / \*evimlerde | zincirde iki çekim ekinin yer değiştirmesi |

- **Üretici:** Faz 1'in kural kümesi (`trmorph_phon.py`) yeniden kullanılır ve bir `violate=`
  parametresiyle genişletilir.
  - Varsayılan davranış değişmez. Faz 1 testleri ve Faz 1 aday setlerinin SHA-256'ları
    genişletmeden sonra da aynı kalmalı; bu bir test olarak yazılır.
- **İhlalli biçim geçerlilik kuralları** (hepsi zorunlu, üretim sırasında uygulanır):
  1. İhlalli biçim sıklık listesinde (Faz 1 Vikipedi sayımı) hiç geçmez.
  2. Zemberek ihlalli biçime çözümleme bulamaz. Çözümleme bulursa biçim başka bir doğru
     sözcüktür ve madde atılır.
  3. Doğru biçimi Zemberek aynı kök ve aynı ek dizisiyle çözümler (Faz 1 katman A kuralı).
  4. İki biçim arasındaki fark yalnız ihlal türünün etkilediği konumlardadır (karakter düzeyi
    diff, otomatik kontrol).
- **Kökler:** Her ihlal türünde yarı gerçek, yarı uydurma kök.
  - Uydurma kökler Faz 1'in `make_nonce` kurallarıyla, **yeni bir tohumla** üretilir.
  - Faz 1 ana setindeki sözcüklerle örtüşme sayılır ve raporlanır, ama örtüşme yasak değildir
    (Faz 1 tokenizer'ı ölçtü, model değil).
- **Çerçeveler:**
  - **F1 (birincil):** `Metinde {w} sözcüğü geçiyor.` Faz 1 C4 ile aynıdır; tüm biçimler için
    tek bir çerçeve.
  - **F2 (ikincil):** BOS + `" " + w + "."` (yalın sözcük).
  - Doğal bağlam cümleleri (ör. "Kitabı masaya koydu.") kullanılmaz: ek türüne göre farklı cümle
    gerekir ve bu ikinci bir değişken getirir. Bu sınırlılık rapora yazılır.
- **Skor:** BLiMP yöntemi.
  - Tüm cümlenin ham log-olasılığı `Σ log p(x_t | x_<t)` hesaplanır. Önek iki biçimde aynı
    olduğu için fark yalnız sözcük ve sonrasından gelir.
  - Ünlü uyumu ihlalinde yalnız son uyumlu ekin ünlüsü değişir; sonraki ek yoksa ihlal
    zincirde yayılmaz. Böylece iki biçim tek konumda ayrılır.
  - Doğru biçimin LL'si büyükse 1 puan, eşitse 0,5, küçükse 0.
  - Ham LL'nin seçilme gerekçesi: minimal çiftlerde uzunluk eşit ya da 1–2 bayt farklıdır
    (kapalı TR-60 setindeki yayımlanmamış normalizasyon notuna dayanır).
  - İkincil skorlar (karar için kullanılmaz): UTF-8 bayt başına LL ve token başına LL.
  - Her madde için LL farkı (marj) da saklanır.

### G2: Few-shot paradigma tamamlama (ikincil)

- **İstem:** Sabit 4 örnek ve bir hedef hücre. Örnek:
  ```
  ev + çoğul + bulunma = evlerde
  ...
  {kök} + {özellikler} = 
  ```
  - Örnekler her maddede aynı 4 gerçek sözcüktür ve hedefle aynı kökü paylaşmaz.
  - Etiketler Türkçe adlarla yazılır (Faz 1 `features` → sabit bir sözlükle).
- **Üretim:** Açgözlü (greedy), en çok 12 token, ilk satır sonu ya da boşlukta kesilir.
- **Skor:** NFC + Türkçe küçük harfle tam eşleşme. Alternatif doğru biçimler (Faz 1
  `alternative_valid_segmentations` yüzeyleri) de kabul edilir.
- **Ön kontrol:** İstem uzunluğu iki modelde farklıdır (Qwen3'te ~2 kat token). Bu durum G2'yi
  modeller arasında doğrudan karşılaştırılabilir kılmaz; G2 yalnız model içi betimsel
  raporlanır.

## 3. Uç noktalar

- **Birincil:** G1, F1 çerçevesi, ihlal türleri üzerinden makro doğruluk.
  - Her model için şans düzeyi 0,5 ile karşılaştırılır.
  - Ayrıca Bilge − Qwen3 farkı raporlanır (eşli; aynı maddeler).
  - %95 aralık: aile düzeyinde eşli bootstrap, B = 10 000, tohum 2026; Faz 1 ile aynı kod
    (`trmorph_stats.py`). Aile = aynı kök.
- **Anahtar ikincil:** G1, gerçek − uydurma kök doğruluk farkı, model başına. Büyük bir fark
  ezberle uyumlu, küçük bir fark kural genellemesiyle uyumludur; ikisi de kanıt sayılmaz.
- **Diğer ikincil (betimsel):** ihlal türü başına doğruluk; F2 çerçevesi; marj dağılımı;
  normalize LL skorları; G2 tam eşleşme.
- **Karıştırıcı kontrolü:** Doğru ve ihlalli biçimin token sayısı farklı olabilir. Doğruluk,
  token sayısı eşit olan alt kümede ayrıca verilir. Ayrıca marj ile token sayısı farkı
  arasındaki ilişki raporlanır.
- **Faz 1 ile ilişki** (yalnız betimsel, nedensellik iddiası yok): Doğru biçimin Faz 1 tarzı
  sözcük BF1'i ile çift doğruluğu arasındaki ilişki. Rapor bunu ayrı bir bölümde verir. İki
  faz tek tabloda toplanmaz.

## 4. Boyut

| | Pilot | Ana |
|---|---|---|
| G1 maddesi | 7 tür × 20 = 140 | 7 tür × 150 = 1 050 (75 gerçek + 75 uydurma kök) |
| G2 maddesi | 40 | 300 |
| Aile | ~100 | ~600 |

- Güç (yaklaşık): Doğruluk 0,85 civarında, 150 maddelik bir türün %95 aralık yarı genişliği
  ~±0,06'dır. Model farkı için eşli tasarım bunu daraltır. Kesin hesap pilottan sonra
  yapılır.
- Ana setin boyutu pilottan sonra **değiştirilmez**. Pilot yalnız geçer/kalır kararı verir.

## 5. Çalışma zamanı ve hassasiyet

- **Yığın:** HF transformers 5.5.4, torch 2.11 CPU, ağsız CPU kapsayıcısı.
  `hf_precision.py` ve `hf_head_perf.py` ile aynı ortamdır.
  - llama.cpp sunucusunun `n_probs` çıktısı yalnız en olası k token'ı verir; verilen bir
    token'ın log-olasılığını vermez. HF tam logit verir; bu yüzden G1 için HF kullanılır.
  - Not: Tasarım belgesi (`RESEARCH_DESIGN.md` §5) "backend'deki mevcut log-olabilirlik
    altyapısı yeniden kullanılır" diyordu. Kontrol edildi: platform kodunda log-olabilirlik
    kodu **yok**. TR-60'ın LL bölümü yalnız tasarım düzeyindeydi.
    Puanlama betiği `tr_morph/scripts/` altında yazılacak; platform koduna dokunulmaz.
- **Hassasiyet:** BF16 gövde + FP32 lm_head (BF16 ağırlığın birebir yukarı dönüşümü) + FP32
  `log_softmax`.
  - Gerekçe: Bilge'nin BF16 kafasında daha önce büyük sapma ölçüldü (`LMHEAD_ANNEX_RESULTS.md`,
    `HF_BF16_PRECISION_PRELIM.md`). FP32 kafa Bilge'de +1,18 GB bellek getirir.
  - **Pilot kapısı:** 50 çift tamamen FP32 modelle de puanlanır. BF16+FP32-kafa ile marj
    işareti en az %98 uyuşmalı. Uyuşmazsa ana koşu tamamen FP32 yapılır. FP32 tepesi
    Bilge'de ~36 GB'tır ve daha önce aynı sunucuda koşuldu.
- **Kaynak kısıtları (önceki koşularla aynı):**
  - Kapsayıcı başına 6 CPU, `--network none`, bellek sınırı ve bellek gözlemcisi; aynı sunucudaki
    üretim servisinin sağlık ucu için taban çizgisi.
  - İki model asla aynı anda yüklenmez. Koşular gece yapılır.
- **Süre tahmini (pilotla ölçülecek):**
  - G1: ~2 100 cümle, cümle başına Bilge ~10, Qwen3 ~18 token.
    - HF prefill hızı llama.cpp'den düşük. Tahmin: Bilge ~0,5–1 saat, Qwen3 ~1–2 saat.
  - G2: 300 × (istem ~80/160 token + ≤12 token üretim). HF üretimi ~1,8 tok/sn
    (`LMHEAD_ANNEX_RESULTS.md`). Tahmin: Bilge ~1 saat, Qwen3 ~1,5–2 saat.
  - Toplam ~4–6 saat; tek gecede sığar.
- **Belirlenimcilik:** Her koşu, 20 maddelik bir alt kümeyi iki kez puanlar. LL farkı en çok
  1e-4 olmalı (thread sırası); marj işareti %100 aynı olmalı.

## 6. Adımlar ve kapılar

| Adım | İş | Model yüklenir mi | Kapı |
|---|---|---|---|
| 2.0 | Bu protokolün ve §7 kararlarının onayı | Hayır | **Kullanıcı** |
| 2.1 | `violate=` genişletmesi + geçerlilik kuralları + testler; Faz 1 hash'leri değişmez | Hayır | Testler geçer |
| 2.2 | Puanlama betiği (LL, G2 üretimi) + yapay testler (küçük rastgele model ile) | Hayır | Testler geçer |
| 2.3 | Ön kayıt eki (betik hash'leri, eşikler) | Hayır | Commit |
| 2.4 | Aday setler (pilot + ana) | Hayır | Doğrulama betiği geçer |
| 2.5 | Pilot koşusu (140 + 40 madde, FP32 kontrolü) | **Evet** | **Kullanıcı** (gece penceresi) |
| 2.6 | Pilot raporu; ana set dondurma | Hayır | **Kullanıcı** |
| 2.7 | Ana koşu + rapor (`TR_MORPH_V1_PHASE2_RESULTS.md`) | **Evet** | **Kullanıcı** |

**Pilot geçme ölçütleri** (önceden):
1. Her ihlal türünde en az 15 geçerli madde.
2. Belirlenimcilik kontrolü geçer.
3. FP32 marj işareti uyumu ≥ %98.
4. üretim servisi sağlık ucu medyanı taban çizgisinin 2 katını aşmaz; OOM yok.
5. Ölçülen süre, ana koşu için 8 saati aşmaz.

Pilot doğruluk değerleri **hiçbir eşiği ya da madde seçimini değiştirmez**.

## 7. Açık kararlar (kullanıcıda)

1. **Kapsam:** G1 + G2 (öneri), yalnız G1, ya da G1 + G2 + doğal bağlam cümleleri.
2. **Birincil uç nokta:** Tüm kökler üzerinden makro doğruluk (öneri). Alternatif: yalnız
   uydurma kökler; daha "genellemeye" odaklıdır ama madde sayısı yarıya iner.
3. **İhlal türleri:** §2'deki 7 tür (öneri). Ek sırası (V-ES) biçimlerin uzunluğunu
   değiştirmez, ama ek sayısı ≥ 2 olan zincir gerektirir. Çıkarılabilir.
4. **İnsan kontrolü:** İhlalli biçimlerin gerçekten "yanlış" olduğunu doğrulamak için 100
   çiftlik anadili kontrolü (~20 dk). Öneri: **evet**, pilot setten. Faz 1'de insan kontrolü
   yapılmadı; burada altın veri bir yargıdır (doğru mu, yanlış mı) ve otomatik kontroller
   Zemberek'in kapsamıyla sınırlıdır.
5. **Koşu penceresi:** Pilot ve ana koşu için gece saati onayı. Her biri ayrıca istenir.

## Ek 1: Kararlar (2026-12-20, kullanıcı onayı: "onaylıyorum")

§7'deki önerilerin hepsi kabul edildi:
1. Kapsam G1 + G2.
2. Birincil uç nokta tüm kökler üzerinden.
3. 7 ihlal türü.
4. 100 çiftlik anadili kontrolü yapılacak.
5. Pilot ve ana koşu için gece penceresi her seferinde ayrıca istenecek.

## Ek 2: Uygulama ayrıntıları (adım 2.1–2.2, veri öncesi)

Bunlar tasarımın uygulanabilmesi için verilen kararlardır. Hiçbiri bir model çıktısına
bakılarak verilmedi.

1. **Faz 1 değişmezliği.**
   - `trmorph_phon.Realization`'a yalnız bir `templates` alanı eklendi.
   - `trmorph_nonce.make_nonce` içindeki ret kuralları `nonce_rejected` işlevine taşındı.
   - Faz 1 aday setleri yeniden üretildi. Pilot, ana ve katman C SHA-256'ları Ek 3 ile
     bayt düzeyinde aynı (`work/rebuild_check`).
2. **İhlal tanımları** (`trmorph_violate.py`):
   - UU: son A/I içeren ekin ünlüleri kalınlık-incelik yönünden ters çevrilir.
   - YU: son I içeren ekin I ünlüleri düzlük-yuvarlaklık yönünden ters çevrilir.
   - SB: yalnız tek yön, yani sertleşmenin yapılmaması (`kitapda`). Ters yön (`evte`)
     kullanılmaz.
   - KH: ilk kaynaştırma harfi düşürülür.
   - ES: ilk bitişik çekim eki çifti yer değiştirir ve kurallı olarak gerçekleştirilir.
3. **Uydurma kök kısıtları (protokol §2'den sapma, gerekçeli).**
   - Ünlü düşmesi (UD) sözlükseldir; uydurma bir kökte "doğru" biçim tanımlı değildir. UD
     **yalnız gerçek köklerle** kurulur (ana sette 150 gerçek).
   - Kök sonu yumuşaması (YM) uydurma köklerde yalnız **çok heceli ve `k` ile biten**
     köklerde kurulur. Bu ortamda `k → ğ` üretkendir; `p/ç/t` sözlükseldir.
   - Bu iki tür, gerçek − uydurma ikincil analizinde ayrıca işaretlenir.
4. **Başlangıç token'ı.**
   - Bilge'nin tokenizer'ı varsayılan olarak `<|im_start|>` (id 0) ekler; korunur.
   - Qwen3 hiçbir şey eklemez; başa belge ayırıcısı `<|endoftext|>` (151643) konur.
   - Böylece iki modelde de ilk içerik token'ı koşullu olasılıkla puanlanır.
5. **UD kaynağı.**
   - Sıklığı ≥ 1/milyon olan ünlü düşmeli kök yalnız 86 tane. Bu kökler için ihlalli
     biçimlerin bir kısmı derlemde geçiyor ya da Zemberek çözümleyebiliyor (ör.
     `cebrinefisin`). Yani bu türde "yanlış" biçim çoğu zaman yaşayan bir değişken.
   - Bu yüzden UD kökleri için sıklık eşiği kaldırıldı (yalnız UD'ye uygulanır). Doğru
     biçimin sıklık bandı yine kaydedilir.
   - Geçerli UD adayı 144 (380 denemeden). Pilot 20, ana set **124** (hedef 150).
6. **Aday havuzu.**
   - Kök başına ve tür başına en çok 2 zincir alınır; zincir sırası rastgele.
   - Tür başına havuz 1 500 aday.
   - Aile (kök) başına en çok 2 madde; G1 ve G2 toplamı için geçerli.
   - Pilot ve ana setin aileleri ayrık.
7. **İnsan kontrolü kuralı (veri öncesi).**
   - Pilot G1'den rastgele 100 çift; A/B sırası rastgele; anadili konuşucusu hangisinin yanlış
     olduğunu (ya da "ikisi"/"hiçbiri") işaretler.
   - Bir türde uyum < %80 ise o tür **birincil uç noktadan çıkarılır**. Bu karar pilot
     raporunda verilir ve ana koşudan önce kayda geçer. İkincil tablolarda tür yine
     gösterilir.

## Ek 3: Faz 2 ön kaydı (adım 2.3–2.4, 2026-12-20, model çıktısı yok)

**Kod** (`5d6d505`; SHA-256 ilk 16 hane):

| Dosya | SHA-256 |
|---|---|
| `phase2_build.py` | `51e1a2858f81872e` |
| `phase2_items.py` | `289bed3372cd1e31` |
| `phase2_score.py` | `7b3545dd65911580` |
| `phase2_selftest.py` | `a55b19ecd1760528` |
| `phase2_report.py` | `29211937f62a1dfa` |
| `phase2_stats.py` | `c52ab8aef6da5ceb` |
| `phase2_bf1.py` | `e64855bfe2afc343` |
| `phase2_run.sh` | `188ae3b42892ce83` |
| `trmorph_violate.py` | `b1dafbfe3a31e77a` |
| `trmorph_phon.py` | `7393c28b53b9e813` |
| `trmorph_nonce.py` | `def2e3762ffdbf43` |

**Aday setler** (`DATA/phase2/candidates/`, kapalı; tohum
2027; iki üretim bayt düzeyinde aynı):

| Dosya | İçerik | SHA-256 |
|---|---|---|
| `phase2_pilot.json` | G1 140 (13 tür×kök grubu), G2 40; 134 aile | `9c0bef2232d33221707fca30b557b696db074340d076faaeda4a8cb55eccbe4e` |
| `phase2_main.json` | G1 1 024, G2 300; 974 aile | `3b29518fffba55e54c89f80d480ccb51e6da6497f5c4235ecff317fa2518d69a` |
| `phase2_human_check.csv` | 100 çift, kör | `ca00db6e803b6d1bec73ba99f11a7f8174e67aa2580cae41ca54f484fade2d6a` |
| `phase2_human_check_key.json` | anahtar | `4ec7313c84c378e073cdfa19cc4e98ad088282067a1ef6f010613915fc65f76a` |

Üretim istatistikleri: `prereg/phase2_build_report.json`.

**Sabit eşikler:**
- FP32 marj işareti uyumu ≥ 0,98.
- Yeniden koşu: |ΔLL| ≤ 1e-4 ve marj işareti %100 aynı.
- Tür başına en az 15 madde.
- İnsan uyumu ≥ 0,80.
- üretim servisi sağlık ucu ≤ 2 × taban; OOM yok.
- Ana koşu süresi ≤ 8 saat (pilottan kestirilir).

**Doğrulamalar:**
- `phase2_selftest.py` iki gerçek tokenizer ve küçük rastgele Qwen3 modelleriyle geçti.
  LL, HF ileri geçişiyle 1e-3 içinde aynı; açgözlü üretim `generate` ile token düzeyinde
  aynı.
- Küçük modelle uçtan uca kuru koşu: puanlayıcı → rapor, bütün kapılar çalıştı (sayılar
  anlamsız).

**Hâlâ açık:** pilot koşusu (model yüklenir) ve insan kontrolü.

## Ek 4: Ana set donduruldu ve ana koşu bölündü (adım 2.6, 2026-12-21)

Kullanıcı onayı: "evet bu gece bilgeyi başlat" (pilot raporu ve bölme önerisinden sonra).
- `phase2_main.json`, değiştirilmeden `DATA/phase2/frozen/`
  altına salt okunur kopyalandı. SHA-256 Ek 3 ile aynı:
  `3b29518fffba55e54c89f80d480ccb51e6da6497f5c4235ecff317fa2518d69a`.
- Pilot kapı 5 (ana koşu ≤ 8 saat) sağlanmadığı için ana koşu iki gece penceresine bölündü:
  2026-12-21 gecesi Bilge (kestirim ≈ 3,7 sa), sonraki gece Qwen3 (≈ 6,7 sa; ayrıca onaylanır).
  Bu bir eşik değişikliği değildir: 8 saat sınırı pencere başına korunur. Her pencerede üretim servisi
  tabanı yeniden ölçülür. Hassasiyet BF16 (pilot FP32 kapısı geçti).
- İnsan kontrolü (100 çift) henüz yapılmadı; ana koşuyu etkilemez, sonuçta raporlanır.

## Ek 5: Anadili kontrolü, yapay zeka destekli (2026-12-21)

- 100 çiftlik kör form (`phase2_human_check.csv`, hash Ek 3 ile aynı, değişmedi) anadili
  konuşucusu olan kullanıcı tarafından dolduruldu. Kullanıcı beyanı: formu "genelde" kendisi
  doldurdu, yer yer bir yapay zeka aracından yardım aldı ("yz ile ben yaptım"). Hangi
  maddelerde yardım alındığı kayıtlı değil. Dosya: `phase2_ai_check.csv`, SHA-256
  `92780c4f0d4dbd7c5da1ebf8f75693b69d15e827b3ad8a5ea60bbfa6564cb778` (kapalı dizinde).
- Anahtarla uyum **97/100 (0,97)**. Tür başına: ES 17/18, KH 11/11, SB 11/12, UD 15/15,
  UU 14/14, YM 14/14, YU 15/16. Uyuşmayan 3 madde: no 16 (YU), 24 (ES, form "hiçbiri"
  dedi), 29 (SB).
- Kapı "uyum ≥ 0,80" sağlandı. Bütün türler ≥ 0,91 olduğu için Ek 2 madde 7'deki tür
  çıkarma kuralı hiçbir türü çıkarmıyor; bütün türler birincil uç noktada kalır.
- Sınırlılık (raporda yazılır): Kontrol tam bağımsız değildir. Yapay zeka yardımı alındığı
  için 0,97 değeri, araçsız bir anadili kontrolünün vereceği değerden yüksek olabilir.
  Ancak sonuç çıkarma kuralını etkilemez.
- Sapma: Ek 4 Qwen3 penceresini "sonraki gece" diye planlamıştı. Kullanıcı onayıyla koşu
  2026-12-21 08:51'de (gündüz) başladı. Üretim servisi tabanı aynı pencerede yeniden ölçüldü, eşikler
  değişmedi.

## Ek 6: Ana analiz (adım 2.7, 2026-12-21)

- Analiz, Ek 3'teki betiklerle (hash'ler rapordan önce yeniden doğrulandı, değişmedi) iki
  model koşusu bittikten sonra bir kez yapıldı. Sonuçlar: `TR_MORPH_V1_PHASE2_RESULTS.md`.
- Hiçbir tür dışlanmadı (Ek 5).
- Faz 1 ilişkisi için madde düzeyi BF1 dosyası (`phase2_main_bf1.json`) ana koşudan sonra
  `phase2_bf1.py` ile değiştirilmeden üretildi (yalnız tokenizer). SHA-256
  `1707ec1f473db18c183a1677a80e2407dee3bbc6e094ce03af9f2b3bbf59c9b3`.
- Uygulama düzeltmesi (sayıları değiştirmez): `phase2_report.py` insan kontrolünü
  `--data` olarak verilen setin maddeleriyle eşliyor. Form pilot setten alındığı için ana set
  verildiğinde tür etiketi "?" çıktı (toplam uyum yine 97/100). Tür dağılımı, aynı `human()`
  işlevi pilot setin maddeleriyle çağrılarak hesaplandı; Ek 5'teki tür değerleriyle aynı.
  Betik değiştirilmedi.
