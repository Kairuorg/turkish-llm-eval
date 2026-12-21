# TR-MORPH v1 — metrik tanımları

**Durum:** TASLAK, onaylanmadı. Onaydan sonra bu dosyanın commit hash'i ön kayıt (preregistration)
olarak kaydedilir; gerçek veriyle puanlama ondan sonra başlar (`EXPERIMENT_PROTOCOL.md` §2).
**Tarih:** 2026-12-15. Talep: `TR_MORPH_V1_REQUEST.md` §4.

**Yorum kuralları (talepten, değişmez):**
- Tokenizasyon verimliliği morfolojik uyumla eş anlamlı değildir.
- Morfolojik segmentasyon başarısı, modelin morfolojik yetkinliğinin doğrudan kanıtı değildir.
- Faz 1 (tokenizer) ve Faz 2 (model) puanları tek bir başarı puanında birleştirilmez.

## 1. Gösterim

| Sembol | Anlamı |
|---|---|
| `w` | Bir sözcüğün yüzey biçimi, NFC, Unicode kod noktası dizisi; uzunluğu `n = |w|` |
| `i ∈ {1, …, n−1}` | Sınır konumu: `w[i−1]` ile `w[i]` arasındaki nokta (kod noktası ofseti) |
| `𝒢(w) = {G₁, …, G_k}` | Geçerli altın (gold) segmentasyonların sınır kümeleri; `G₁` birincil, diğerleri kabul edilen alternatifler (`k ≥ 1`) |
| `T(w)` | Tokenizer'ın sözcük **içinde** ürettiği sınırlar (§2) |
| `M(G)` | `G`'nin tanımladığı morfem aralıkları: `[0, g₁), [g₁, g₂), …, [g_m, n)` |
| `S(T)` | Tokenların sözcük içindeki aralıkları (aynı biçimde, `T`'den) |
| `F(w)` | Sözcüğün ailesi (aynı kök); istatistiksel küme birimi |

Bir sözcük için **eşleşen altın küme** `G*(w)`: `𝒢(w)` içinde sözcük düzeyi F1'i (§3.3) en
yüksek olan küme. Eşitlikte birincil `G₁`, sonra listedeki ilk küme seçilir. Tüm metrikler
`G*` ile hesaplanır; ek olarak yalnız `G₁` ile hesaplanan sürüm de raporlanır (alternatiflerin
etkisi görünsün diye).

## 2. Tokenizer sınırlarının çıkarılması

1. Sözcük bağlamına (§6) göre girdi metni kurulur; özel tokenlar eklenmez
   (`add_special_tokens=False`).
2. Hızlı (Rust) tokenizer'ın karakter ofsetleri (`return_offsets_mapping=True`) alınır. Ofsetler
   **kod noktası** cinsinden olmalı; bayt ofseti dönen yol kullanılmaz.
3. Sözcüğün metin içindeki aralığı `[s, s+n)` bilinir. Bir token başlangıcı `o` için
   `s < o < s+n` ise `o − s` iç sınırdır. Sözcüğü önceleyen boşluk tokenın parçasıysa
   (` kelime` → `Ġkel`), o tokenın sözcük içindeki başlangıcı `s` sayılır; sınır üretmez.
4. **Bayt bölünmesi:** Bayt düzeyindeki BPE, çok baytlı bir karakteri (ör. `ş` = 2 bayt) iki
   tokena bölebilir. Bu durumda iki tokenın ofsetleri aynı karakteri gösterir.
   - Bu sınır `T`'ye karakterin **başlangıcı** olarak eklenir (karakter ortası sınır yoktur).
   - Ayrıca `byte_split = true` işaretlenir ve oranı ayrı raporlanır (§3.10).
5. Özel tokenlar ve eklenmiş (added) tokenlar metriklerden hariç tutulur. Bir sözcük içinde
   eklenmiş token çıkarsa sözcük `excluded_special` olarak işaretlenir ve sayıları raporlanır.

## 3. Metrikler

Mikro ortalama: pay ve paydalar tüm sözcüklerde toplanıp oranlanır. Makro ortalama: önce
sözcük düzeyinde oran, sonra sözcükler üzerinden ortalama. **Kategori makrosu** ayrıca:
önce kategori içinde mikro, sonra kategoriler üzerinden eşit ağırlıklı ortalama. Üçü de ayrı
raporlanır; hiçbiri diğerinin yerine geçmez.

### 3.1 Morpheme Boundary Precision (BP)

```latex
\mathrm{BP}_{\mathrm{micro}} = \frac{\sum_w |T(w) \cap G^*(w)|}{\sum_w |T(w)|}
```

- Sözcük düzeyinde `|T(w)| = 0` ise kesinlik **tanımsızdır**; makro BP'ye girmez.
- Bu sözcüklerin oranı **bölünmeme oranı** olarak yanında raporlanır. Bütün sözcüğü tek
  token tutan bir tokenizer yüksek BP ama düşük BR alabilir; bölünmeme oranı bunu görünür kılar.

### 3.2 Morpheme Boundary Recall (BR)

```latex
\mathrm{BR}_{\mathrm{micro}} = \frac{\sum_w |T(w) \cap G^*(w)|}{\sum_w |G^*(w)|}
```

- `|G*(w)| = 0` olan sözcükler (tek morfemli; kontrol grubu) BR'ye girmez. Onlar için §3.8.

### 3.3 Morpheme Boundary F1 (BF1)

```latex
\mathrm{BF1}_{\mathrm{micro}} = \frac{2\,\mathrm{BP}_{\mathrm{micro}}\,\mathrm{BR}_{\mathrm{micro}}}{\mathrm{BP}_{\mathrm{micro}} + \mathrm{BR}_{\mathrm{micro}}}
```

Sözcük düzeyi F1 (makro ve `G*` seçimi için):
- `|T| = 0` ve `|G| = 0` → F1 = 1 (doğru olarak bölünmemiş).
- Yalnız biri 0 → F1 = 0.
- Diğer durumlarda `2|T∩G| / (|T| + |G|)`.

Ek ikincil ölçü **BF0.5** (kesinliğe ağırlık veren F, β = 0,5): morfem içinde kesmenin
anlamsız parça ürettiği, kaçırılan sınırın ise anlamlı birimi koruduğu görüşüne karşılık
(`DATASET_SOURCES.md` §3.6). Birincil uç nokta BF1 kalır; BF0.5 betimseldir.

```latex
\mathrm{BF}_{0.5} = \frac{1.25\,\mathrm{BP}\,\mathrm{BR}}{0.25\,\mathrm{BP} + \mathrm{BR}}
```

### 3.4 Exact Segmentation Match (ESM)

```latex
\mathrm{ESM} = \frac{1}{N} \sum_w \mathbf{1}\big[\, T(w) \in \mathcal{G}(w) \,\big]
```

Herhangi bir geçerli segmentasyonla birebir eşitlik sayılır. Yalnız `G₁` ile eşitlik ayrıca
raporlanır.

### 3.5 Root Segmentation Consistency (RSC)

`r(w)`: altın segmentasyonda kökün sözcükteki yüzey uzunluğu (kök allomorfu dahil, ör.
`kitabı` için `kitab` → 5).

Sözcük düzeyi **kök bütünlüğü**:

```latex
\mathrm{RI}(w) = \mathbf{1}\big[\, T(w) \cap \{1, \dots, r(w)-1\} = \varnothing \,\big] \cdot \mathbf{1}\big[\, r(w) \in T(w) \cup \{n\} \,\big]
```

Yani kök içinde sınır yok **ve** kök tam sınırda bitiyor (ya da sözcük yalnız kökten oluşuyor).

Aile düzeyi tutarlılık, iki biçimde:
- **RSC-bütünlük:** Ailedeki tüm sözcüklerde `RI = 1` olan ailelerin oranı.
- **RSC-özdeşlik:** Ailedeki sözcüklerde kök aralığını kapsayan token dizisinin (metin olarak)
  aynı olduğu ailelerin oranı. Kök allomorfu değişen aileler (ör. `kitap` / `kitab-`) bu
  ölçüde ayrı alt gruplara bölünür; aksi halde allomorf farkı tokenizer hatası sayılırdı.

### 3.6 Morpheme Fragmentation (MF)

Her altın morfem `m ∈ M(G*)` için `frag(m)` = aralığı `m` ile kesişen token sayısı.

```latex
\mathrm{MF} = \frac{\sum_w \sum_{m \in M(G^*(w))} \mathrm{frag}(m)}{\sum_w |M(G^*(w))|}
```

- Yanında **bölünen morfem oranı**: `frag(m) > 1` olan morfemlerin oranı.
- Kök ve ekler ayrı raporlanır (kök parçalanması ile ek parçalanması farklı hatalardır).

### 3.7 Cross-Morpheme Merge Rate (CMR)

Bir token, içinden en az bir altın sınır geçiyorsa (sınır tokenın aralığının içinde, uçlarında
değil) **birleştirici** sayılır.

```latex
\mathrm{CMR} = \frac{\#\{\text{birleştirici tokenlar}\}}{\#\{\text{tüm tokenlar}\}}
```

- Sınır düzeyindeki karşılığı `1 − BR`'dir; CMR token düzeyinde ölçer, yani bütün sözcüğü tek
  token yapan tokenizer'ı tek bir hata olarak sayar.
- Yanında **ortalama birleştirilen sınır sayısı** (birleştirici token başına).

### 3.8 Token Fertility (TF)

```latex
\mathrm{TF}_{\mathrm{sözcük}} = \frac{\sum_w |S(T(w))|}{N}, \qquad
\mathrm{TF}_{\mathrm{morfem}} = \frac{\sum_w |S(T(w))|}{\sum_w |M(G^*(w))|}
```

- `TF_morfem = 1` morfem başına tam bir token demektir; bu tek başına doğru bölme demek değildir.
- Kontrol grubunda (tek morfem) **aşırı bölme oranı**: `|T(w)| > 0` olan sözcüklerin oranı.

### 3.9 Dış ölçülerle karşılaştırma (ikincil)

- **MorphScore uyumlu gövde ölçüsü:** Yalnız gövde–ek sınırı (`r(w)`) üzerinden, MorphScore
  tanımıyla aynı biçimde; literatürle karşılaştırma için. Lisans doğrulanırsa MorphScore'un
  kendi Türkçe verisinde de hesaplanır.
- **Dış doğrulama seti** (ecerkmen, 270 sözcük): Aynı metrikler, ayrı tabloda.

### 3.10 Tanılama sayıları (metrik değil, her tabloda yanında)

- Bölünmeme oranı (`|T| = 0`)
- Bayt bölünmesi olan sözcük oranı
- `excluded_special` sayısı
- Altın alternatifi olan sözcük oranı ve `G*` ≠ `G₁` oranı
- Sözcük bütün olarak sözlükte tek token mı (tokenizer başına oran)

## 4. Alternatif ve belirsiz segmentasyonlar

Kurallar `EXPERIMENT_PROTOCOL.md` §4'teki etiketleme kılavuzunda ayrıntılıdır. Metrikleri
etkileyen kısımlar:
- Ses değişimli köklerde sınır **yüzeyde** konur: `kitabı` → `kitab|ı`, `burnu` → `burn|u`.
- Kaynaştırma harfleri (`y`, `n`, `s`, `ş`) birincil segmentasyonda **sonraki eke** bağlanır:
  `araba|yı`, `araba|sı`. Önceki morfeme bağlanan sürüm alternatif olarak kabul edilir.
- Birden fazla geçerli çözümlemesi olan sözcükler (ör. `yazılar`: `yaz|ı|lar` / `yazı|lar`)
  tüm geçerli kümelerle `𝒢(w)`'ye girer ve `ambiguity = true` işaretlenir.
- Belirsiz sözcüklerin sonuçları ayrıca raporlanır; ana sonuçlar belirsiz olmayan alt kümede
  de verilir.

## 5. İstatistik

- **Birim:** Sözcük ailesi (`F(w)`). Aynı kökten sözcükler bağımsız sayılmaz.
- **Güven aralıkları:** Aile düzeyinde cluster bootstrap, yüzdelik %95 aralık, B = 10 000,
  tohum 2026. Önceki çalışmalardaki B = 2000 bu veri boyutunda yeterli olabilir; B = 10 000
  hesap açısından ucuz (yalnız tokenizer) olduğu için seçildi.
- **Eşleştirilmiş karşılaştırma:** Aynı sözcükler iki tokenizer'da; fark `Bilge − Qwen3` aynı
  bootstrap örneklerinde hesaplanır (eşleştirilmiş aile bootstrap'ı).
- **Çoklu karşılaştırma:** Birincil uç nokta tek: kategori makrosu BF1 farkı. Diğer metrik ve
  kategoriler betimseldir; p değeri raporlanmaz, aralıklar "betimsel" diye etiketlenir.
- **Kontrollü analiz** (`EXPERIMENT_PROTOCOL.md` §5): uzunluk, morfem sayısı ve sıklık
  katmanlarında ayrı sonuçlar; ek olarak sözcük düzeyi F1'in bu değişkenler ve tokenizer
  üzerine doğrusal modeli, aralıklar aynı aile bootstrap'ıyla.

## 6. Bağlam koşulları

Her sözcük dört koşulda tokenize edilir. Birincil koşul **C2**'dir (sözcüğün metin içinde en
sık görüldüğü biçim).

| Kod | Girdi | Not |
|---|---|---|
| C1 | `kelime` | Yalın, önünde boşluk yok |
| C2 | ` kelime` | Boşluk sonrası (birincil) |
| C3 | `Kelime` | Cümle başı, Türkçe büyük harf kuralıyla (`i → İ`) |
| C4 | Taşıyıcı cümle içinde | Sabit şablon, sözcük cümle ortasında; sınırlar yalnız sözcük aralığında ölçülür |

Koşullar arası fark ayrı bir bulgu olarak raporlanır (sözcük başına aynı `T` mi).

## 7. Sınırlılıklar

- Altın sınırlar bir **etiketleme kuralına** göredir; başka bir kural (ör. kaynaştırma harfinin
  yeri) farklı sayılar verir. Bu yüzden alternatifler tutulur ve `G₁`-only sonuçlar raporlanır.
- BPE tokenizer'lar morfolojiyi hedeflemez; düşük BF1 bir "hata" değil, tasarım farkıdır.
  Metrikler uyumu betimler.
- Sıklık kontrolü eğitim verisini temsil etmez; eğitim korpusuna erişim yok (§5 kontrolleri).
- Sözcük düzeyi ölçüm, cümle bağlamındaki tokenizasyonu tam yansıtmaz (C4 bunu kısmen yoklar).

## 8. Uygulama notları (2026-12-15, veri öncesi)

Kod (`tr_morph/scripts/`) yazılırken tanımda açık kalan noktalar. Hepsi **herhangi bir veri
görülmeden** sabitlendi; tanımları değiştirmez, kenar durumlarını belirler.

- **Toplu F, BP tanımsızken:** Bir kümede hiç iç sınır yoksa (`Σ|T| = 0`) BP tanımsızdır. BR = 0
  ise BF1 ve BF0.5 **0** sayılır, tanımsız değil. Bu, §3.3'teki sözcük düzeyi kuralının
  (`|T| = 0`, `|G| > 0` → 0) toplu karşılığıdır. Aksi halde hiç bölmeyen bir tokenizer, kategori
  makrosundan o kategoriyi düşürerek avantaj kazanırdı. BR tanımsızsa (`Σ|G*| = 0`, ör. kontrol
  kategorisi) BF1 tanımsızdır ve kategori makrosuna girmez; kontrol grubu aşırı bölme oranıyla
  (§3.8) değerlendirilir.
- **RSC-özdeşlik anahtarı:** Kök aralığı `[0, r(w))` ile kesişen tokenların metinleri (sıralı).
  Alt grup `(aile, kök yüzeyi)`. Örnek: `kitaplar` ve `kitaplarım` tek token ise metinleri
  farklıdır, aynı sayılmaz.
- **`G₁` sürümü:** Tüm metrikler `G₁` ile ayrıca hesaplanır (`primary_only`). ESM her iki
  sürümde de "herhangi bir geçerli altınla eşitlik"tir; yalnız `G₁` ile eşitlik ayrı alan.
- **Bayt bölünmesi tespiti:** Bir token, önceki tokenın bitişinden önce başlıyorsa (aynı
  karakteri paylaşıyorlarsa) bayt bölünmesi işaretlenir. Bu, gerçek tokenizer ofsetleriyle
  adım 3'te doğrulanacak; doğrulanmazsa kural değil tespit yöntemi değişir ve kayda geçer.
- **Bootstrap:** Aile başına sayımlar bir kez toplanır; her yeniden örneklemede ailelerin
  çokluğuyla ağırlıklandırılır. Yüzdelik aralık doğrusal ara değerle (numpy varsayılanı).
  RNG Python `random.Random(2026)`.
