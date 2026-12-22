# TR-MORPH v1 — deney protokolü

**Durum:** TASLAK, onaylanmadı. Onaydan önce pilot, veri toplama veya puanlama yapılmaz.
**Tarih:** 2026-12-15. Bağlı belgeler: `RESEARCH_DESIGN.md`, `METRIC_DEFINITIONS.md`,
`DATASET_SOURCES.md`, `schema/tr_morph_v1.schema.json`.

## 1. Kapsam ve kısıtlar

- **Faz 1 (bu protokol):** Yalnız tokenizer. Girdi `tokenizer.json` dosyaları; model ağırlığı
  yüklenmez, çıkarım yapılmaz. Sunucudaki üretim servisi ve diğer deneyler etkilenmez (iş birkaç saniyelik
  CPU).
- **Faz 2 (ayrı protokol, sonra):** Model düzeyi morfolojik yetkinlik. Çıkarım gerektirir; ayrı
  onaya sunulur. Faz 1 sonuçlarıyla tek puanda birleştirilmez (§9).
- Mevcut testler, raporlar ve deney sonuçları değiştirilmez.

**Tokenizer'lar (sabit):**

| Model | Revizyon | Tür | Sözlük | Normalizasyon | Ön-tokenizer notu |
|---|---|---|---|---|---|
| Bilge-9B-base | `80a1afc` | Bayt düzeyi BPE | 144 000 (+256 eklenmiş) | **yok** | Sayılar 1–3 hane gruplanır |
| Qwen3-8B-Base | `49e3418` | Bayt düzeyi BPE | 151 643 (+22 eklenmiş) | NFC | İngilizce kısaltma kuralı (`'s`, `'re`…), sayılar tek hane |

`tokenizer.json` dosyalarının SHA-256'sı ön kayıtla birlikte kaydedilir.

## 2. Ön kayıt (sonuçlardan önce sabitlenenler)

Sıra değişmez:
1. Bu protokol, `METRIC_DEFINITIONS.md` ve şema onaylanır; commit hash'i kaydedilir.
2. Puanlama kodu yazılır ve **yalnız yapay örneklerle** test edilir (elle kurulmuş `T`/`G`
   çiftleri, bilinen sonuçlar). Gerçek altın veriyle puanlama yapılmaz.
3. Kod ve test commit'i ön kayda eklenir.
4. Pilot (§7) bu dondurulmuş kodla koşulur.
5. Pilotta metrik veya kural değişikliği gerekirse: yeni sürüm (`v1.1`), gerekçesi, eski sürüm
   kayıtta kalır. Pilot sonuçları ana sonuçlarla **birleştirilmez**.

Ön kayıt kaydı: `PREREGISTRATION.md` (onaydan sonra açılır).

## 3. Veri seti oluşturma

Hedef 2 000 sözcük, pilot 200 (her kategoriden orantılı). Kategori kotaları
`RESEARCH_DESIGN.md` §4'te.

### 3.1 Aday üretimi

1. **Kök havuzu:** Açık lisanslı kaynaklardan (`DATASET_SOURCES.md`) ~350 kök; sözcük türü,
   sıklık katmanı ve ses özelliği (yumuşama, ünlü düşmesi, kalın/ince, düz/yuvarlak) dengeli.
2. **Aile kurma:** Her kökten 3–8 biçim (çekim, yapım, uzun zincir). Aileler bölünmez: bir
   ailenin tüm sözcükleri aynı bölmeye (pilot ya da ana set) gider.
3. **Altın sınırlar etiketlemesiz elde edilir** (§4): yapım gereği (katman A), iki çözümleyicinin
   uyuşması (katman B) veya hazır insan verisi (katman C).
4. **Uydurma sözcükler:** §3.3 (katman A).
5. **Kontrol grubu:** Tek morfemli sözcükler (ör. `masa`, `kalem`, `ağaç`); altın `G = ∅`.
   Tek morfemli olduğu iki çözümleyicide de doğrulanır (katman B).

### 3.2 Sıklık

- Kaynak: açık lisanslı bir Türkçe derlemden sözcük sıklığı (aday kaynaklar ve lisansları
  `DATASET_SOURCES.md`'de; seçim kullanıcı kararı).
- Her sözcük için `frequency` (milyonda), `frequency_source` ve katman: yüksek / orta / düşük /
  derlemde yok.
- **Karakter dizisi sıklığı:** Eğitim verisine erişim yok. Vekil olarak iki ölçü raporlanır,
  ikisi de yalnız betimseldir:
  - sözcüğün tamamı tokenizer sözlüğünde tek token mı;
  - sözcüğü oluşturan BPE birleştirmelerinin en büyük sırası (merge rank). Düşük sıra, eğitim
    korpusunda daha sık görülmüş dizileri gösterir.
- **Hiçbir sözcük için "eğitimde görülmedi" denmez** (talep §5).

### 3.3 Uydurma (nonce) sözcükler

- Türkçe ses dizimine uyan yapay kökler (CV kalıpları, ünlü uyumuna uygun) gerçek eklerle
  çekimlenir: ör. `*telgüm-ler-imiz-den`.
- Koşullar: kök ve tüm biçim, sıklık listesinde yok; kök hiçbir tokenizer'ın sözlüğünde tek
  token olarak yok; gerçek bir sözcükle bir harf farkı yok (edit distance ≥ 2).
- Altın sınırlar yapım gereği bilinir (katman A). Doğallık elle değerlendirilmez; ses dizimi
  kuralları (izinli hece kalıpları, sözcük sonu ünsüzleri) üreticide sabittir.
- Her uydurma sözcüğe yapı olarak eşleşen bir gerçek sözcük atanır (aynı ek zinciri, benzer
  uzunluk); karşılaştırma bu eşler üzerinden (§5).

## 4. Altın sınırlar: etiketlemesiz tasarım

**Kısıt (2026-12-15):** Elle etiketleme yapacak kişi yok. Bu yüzden altın sınırlar üç katmandan
gelir; hiçbiri insan etiketlemesi gerektirmez. Her sözcüğün katmanı `gold_tier` alanında
tutulur ve **sonuçlar katman başına ayrı raporlanır**; katmanlar tek sayıda birleştirilmez.

| Katman | Kaynak | Kapsadığı kategoriler | Güvenilirlik |
|---|---|---|---|
| **A — yapım gereği** | Kural tabanlı üretim: kök + ek dizisi, morfemler ayrı ayrı üretilip birleştirilir; sınırlar üretim sırasında bilinir | Çekim, yapım, uzun zincir, ünlü uyumu, ses değişimleri, uydurma | Yüksek; doğrulama aşağıda |
| **B — gümüş** | Derlemden gerçek sözcükler; TRmorph ve Zemberek yüzey segmentasyonları **kuralımıza dönüştürüldükten sonra birebir aynı** | Düşük sıklıklı, kontrol, doğal dağılım | Orta; hata oranı katman C ile tahmin edilir |
| **C — insan** | ecerkmen seti, 270 sözcük, elle (MIT) | Karışık | En yüksek; küçük |

### 4.1 Segmentasyon kuralı

- Sınırlar **yüzey biçiminde** konur; kök allomorfu kökün parçasıdır (`kitab|ı`, `burn|u`,
  `ağac|ı`).
- Kaynaştırma harfleri (`y`, `n`, `s`, `ş`) sonraki eke bağlanır (`araba|yı`); önceki morfeme
  bağlayan sürüm alternatif olarak tutulur.
- Kalıplaşmış ekler (ör. `-ken`, `-leyin`) tek morfem.
- Sözlükleşmiş türemiş sözcükler (`gözlük`) yapı ekinden bölünür, `lexicalized = true`.
- Birden çok geçerli çözümleme: hepsi `alternative_valid_segmentations`'a, `ambiguity = true`.
- Bileşikler (`compound`) ana kategorilere girmez.

Kural, üretici ve dönüştürücü kodda **tek yerde** tanımlanır; üç katman aynı kuralla üretilir.
Katman C kendi kuralıyla gelir; dönüşüm farkları belgelenir.

### 4.2 Katman A — yapım gereği altın

1. Üretici, kök ve ek dizisinden (ör. `kitap + lAr + (I)m + DAn`) ünlü uyumu, ünsüz
   yumuşaması/benzeşmesi, ünlü düşmesi ve kaynaştırma kurallarıyla yüzey biçimini üretir;
   her morfemin yüzey parçası ayrı tutulduğu için sınırlar bilinir.
2. Üretim yöntemi: Zemberek'in sözcük üreticisi morfem başına yüzey çıktısı veriyorsa o
   kullanılır; vermiyorsa sınırlı bir ek kümesi için kendi kural tabanlı üreticimiz
   yazılır. Hangisinin kullanılacağı uygulama adımı 2'de doğrulanır.
3. **Geçerlilik kontrolü (gerçek kökler):** Üretilen her biçim iki çözümleyicide de
   çözümlenmeli ve çözümlemelerden biri hedeflenen morfem dizisiyle aynı olmalı. Geçemeyen
   biçim atılır; atılma oranı kategori başına raporlanır.
4. **Uydurma kökler:** Çözümleyiciler sözlükte bulamaz; geçerlilik, aynı ek dizisinin gerçek
   bir yapı eşinde kontrolün geçmesiyle sağlanır (§3.3).
5. **Sınırlılık:** Üretilen biçim dilbilgisel olabilir ama doğal dilde seyrek veya garip
   olabilir. Sıklığı ölçülür (§3.2); "derlemde yok" katmanı ayrıca raporlanır.

### 4.3 Katman B — iki çözümleyicinin uyuşması

1. Derlemden örneklenen sözcükler TRmorph `segment.fst` ve Zemberek `SURFACE_SEQUENCE` ile
   bölünür; iki çıktı §4.1 kuralına dönüştürülür.
2. Birden çok çözümleme dönerse: iki çözümleyicinin ortak çözümleme kümesi alınır; ortak küme
   boşsa sözcük dışlanır; birden çoksa `ambiguity = true`.
3. **Seçim yanlılığı:** Uyuşmanın olduğu sözcükler muhtemelen daha kolaydır. Uyuşma oranı ve
   dışlanan sözcüklerin uzunluk/sıklık dağılımı raporlanır; katman B sonuçları "uyuşma alt
   kümesi" diye etiketlenir.

### 4.4 Katman C ve gümüş hata tahmini

1. Katman C'nin 270 sözcüğü katman B hattından da geçirilir. İnsan segmentasyonuna karşı
   sınır F1'i ve tam eşleşme oranı, **gümüş hattın hata oranı tahmini** olarak raporlanır.
2. Ön kayıtta sabit eşik: hat–insan sınır F1 ≥ 0,95 değilse katman B sonuçları yalnız betimsel
   raporlanır ve birincil uç noktaya girmez.
3. Katman A üreticisi de katman C'deki sözcüklerden üretilebilenler üzerinde kontrol edilir
   (aynı kök ve ek dizisi → aynı segmentasyon mu).

### 4.5 İsteğe bağlı küçük insan kontrolü

Bir kişi uygun olursa: katman A ve B'den rastgele 100 sözcük (~30–45 dk), yalnız "segmentasyon
doğru mu" evet/hayır. Zorunlu değil; yapılırsa hata oranı aralığıyla raporlanır. Bir dil
modeli (Claude dahil) altın veri kaynağı olarak **kullanılmaz**: doğrulanamaz ve LLM
tokenizer'larını değerlendiren bir çalışmada döngüsellik yaratır.

## 5. Deney kontrolleri

| Kontrol | Nasıl |
|---|---|
| Sözcük uzunluğu | Kod noktası uzunluğu katmanları (≤ 5, 6–9, 10–14, ≥ 15) |
| Morfem sayısı | 1, 2, 3, 4, ≥ 5 |
| Sözcük sıklığı | §3.2 katmanları |
| Sözlük boyutu farkı | Her iki sözlük boyutu ve Türkçe tek-token sözcük oranı raporlanır; farkın bir kısmı boyuttan gelebilir |
| Gerçek / uydurma | Yapı eşli çiftler; eşleştirilmiş fark |
| Sözcük aileleri | İstatistik birimi aile (`METRIC_DEFINITIONS.md` §5) |
| Bağlam | C1–C4 (`METRIC_DEFINITIONS.md` §6); birincil C2 |
| Unicode | Girdi NFC. Bilge'de normalizasyon olmadığı için ayrıca NFD girdiyle **sağlamlık kontrolü** (yalnız betimsel) |
| Büyük/küçük harf | Türkçe kurala uygun dönüşüm (`i ↔ İ`, `ı ↔ I`); Python `str.upper()` doğrudan kullanılmaz |
| Özel tokenlar | Hariç (`METRIC_DEFINITIONS.md` §2.5) |

## 6. Hesaplama

- Ortam: Python, `tokenizers` / `transformers` (sürümler sonuç raporlarında),
  çevrimdışı.
- Girdi: dondurulmuş veri seti JSON'u (SHA-256 kayıtlı) + iki `tokenizer.json`.
- Çıktı: sözcük × koşul × tokenizer satırları (`T`, tokenlar, bayt bölünmesi, tanılama) ve özet
  tablolar. Ham çıktı `REPORTS/tr_morph/`; özet rapor depoda.
- Aynı girdiyle iki koşu bayt düzeyinde aynı çıktı vermeli (belirlenim kontrolü).

## 7. Pilot (200 sözcük)

**Amaç:** Üreticiyi, dönüştürücüyü, şemayı ve puanlama kodunu sınamak. Sonuç üretmek değil.

Geçme ölçütleri (önceden sabit):
- Katman A geçerlilik kontrolünden geçme oranı kategori başına ≥ %90 (altı, üreticide hata
  işaretidir).
- Katman B hattı ile katman C (insan) arasında sınır F1 ölçülmüş ve raporlanmış (§4.4 eşiği
  ana sette uygulanır).
- Puanlama kodu belirlenim kontrolünü geçiyor.
- Ofset eşlemesi: rastgele 50 sözcükte otomatik çapraz kontrol (token metinleri birleşince
  sözcüğe eşit, sınırlar ofsetlerle tutarlı), 50/50.
- Kategori başına en az 15 sözcük.

Pilot sonuçları raporlanır ama ana sonuç sayılmaz. Pilot sözcükleri ana sete girmez.

## 8. Raporlama

- Ana tablo: kategori × tokenizer, BP / BR / BF1 (mikro, makro, kategori makrosu), ESM, MF,
  CMR, TF; her hücrede %95 aralık.
- Birincil uç nokta: kategori makrosu BF1 farkı (`Bilge − Qwen3`) ve aralığı.
- Sonuçlar katman başına (A, B, C) ayrı; birincil uç nokta katman A'da.
- Tanılama sayıları her tabloda (`METRIC_DEFINITIONS.md` §3.10).
- Kontrollü analiz tabloları (§5).
- Niteliksel analiz: kategori başına en az 5 hata örneği, iki tokenizer yan yana; örnekler
  kurala göre seçilir (en düşük sözcük F1'li ilk 5, eşitlikte alfabetik), elle seçilmez.
- Yorum sınırı metni (talepteki iki kural) raporun başında.

## 9. Faz 2 taslağı (yalnız çerçeve; ayrı protokol ve onay)

- **Soru:** Model, Türkçe morfolojik kuralları (ünlü uyumu, ek sırası, ses değişimleri) olasılık
  düzeyinde tercih ediyor mu?
- **Yöntem 1, koşullu log-olabilirlik (base modele uygun):** Minimal çiftler; aynı bağlamda doğru
  ve kural dışı biçim (`evlerde` / `*evlarde`, `kitabı` / `*kitapı`, `gelmeyecek` /
  `*gelmiyecek`). Ölçü: doğru biçimin toplam log-olasılığı yanlışınkinden yüksek mi. İki biçimin
  token sayısı farklı olabilir; karşılaştırma model içinde ve toplam olasılıkla yapılır,
  normalizasyon ayrıca raporlanır (kapalı TR-60 setindeki önceki normalizasyon deneyimine dayanır;
  o not yayımlanmadı).
- **Yöntem 2, few-shot tamamlama:** Paradigma tablosu örnekleri + hedef hücre; açgözlü
  tamamlama, tam eşleşme.
- **Uydurma köklerle** (Faz 1 ile aynı üretim kuralları) ezberden ayrıştırma.
- Faz 1 ile ilişki yalnız betimsel olarak (ör. sözcük düzeyi BF1 ile minimal çift başarısı
  arasındaki ilişki) incelenir; **tek puanda birleştirilmez**, nedensellik iddia edilmez.
