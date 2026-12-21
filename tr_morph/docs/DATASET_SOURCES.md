# TR-MORPH v1 — veri kaynakları

**Durum:** TASLAK, onaylanmadı. **Tarih:** 2026-12-15. Talep: `TR_MORPH_V1_REQUEST.md` §2.

**Tarama yöntemi:** Kaynaklar 2026-12-15'te web üzerinden tarandı; aşağıdaki bilgiler §6'daki
sayfalardan alındı. Açılmayan veya doğrulanamayan her nokta "doğrulanamadı" diye işaretli.
Lisans bilgileri kullanım öncesi lisans dosyasından **yeniden** kontrol edilmelidir.

## 1. Sonuç

**Düzeltme (2026-12-15, ikinci tarama):** İlk taramadaki "hazır veri yok" ifadesi fazla genişti.
Türkçe morfem sınırı içeren hazır kaynaklar **var**; ama hiçbiri tek başına bu çalışmanın
ihtiyacını (tüm morfem sınırları + insan doğrulaması + açık lisans + kategori dengesi +
~2 000 sözcük) karşılamıyor:

| Kaynak | Ne veriyor | Eksik |
|---|---|---|
| `ecerkmen/turkish-tokenization-part1` (MIT) | **270 sözcük, 700 morfem sınırı, elle segmentlenmiş** (`pencere-ler-den`), Zemberek ile kontrol | Küçük; pilot olarak işaretli; kategori dengesi yok; kural farkları bilinmiyor |
| MorphScore, Türkçe (UD_Turkish-Kenet) | ~72 bin sözcük (32 587 tekil) | Yalnız gövde–ek sınırı (en çok 2 sınır); ek–ek sınırları yok; lisans doğrulanamadı |
| Morpho Challenge 2005–2010 | Türkçe altın segmentasyonlar (çözümleyici + Arısoy) | Lisans doğrulanamadı; UniSegments bunu "özgür değil" sayıyor; ASCII kodlu |
| Google Turkish Web Treebank (Apache-2.0) | 66 466 sözcük, elle etiketli | Morfem değil **çekim grubu (IG)** düzeyi; yüzey morfem sınırı yok |

**Kullanım planı:**
1. **Ana altın set bu çalışmada etiketlemesiz üretilir** (`EXPERIMENT_PROTOCOL.md` §4): yapım
   gereği altın + TRmorph/Zemberek uyuşması; kategoriler, uydurma sözcükler ve aile yapısı
   hazır kaynaklarda yok.
2. **ecerkmen 270 sözcük:** Tek insan etiketli kaynak (katman C). Kendi kuralımıza dönüştürülür
   (farklar belgelenir); iki tokenizer'ın sonuçları ayrı raporlanır ve gümüş hattın hata
   oranı bununla tahmin edilir.
3. **MorphScore Türkçe:** Literatürle karşılaştırılabilirlik için ikincil ölçü (gövde
   sınırı). Lisans doğrulanırsa kullanılır.
4. **Morpho Challenge:** Lisans netleşmeden kullanılmaz.
5. **TWT ve UD:** Sözcük ve bağlam cümlesi örneklemi; segmentasyon kaynağı değil.

## 2. Özet tablo

| Kaynak | Lisans | Anotasyon biçimi | Yüzey sınırı üretilebilir mi | Kullanım |
|---|---|---|---|---|
| TRmorph (Çöltekin) | MIT | `oku<v><past><1s>`; `segment.fst` ile `ev-ler-i` | **Evet** | Aday üretici 1 |
| Zemberek-NLP | Apache-2.0 | `kitap:Noun+lar:A3pl+ımız:P1pl+dan:Abl`; `SURFACE_SEQUENCE` ile `gid iyor` | **Evet** | Aday üretici 2 |
| UD Turkish: BOUN, Kenet, Penn, Atis, Tourism, FrameNet | CC BY-SA 4.0 (ShareAlike) | Lemma + UD FEATS | Hayır | Sözcük örneklemi ve bağlam cümleleri (ShareAlike notuyla) |
| UD Turkish-IMST | **CC BY-NC-SA 4.0** (ticari değil) | Lemma + FEATS | Hayır | **Kullanılmaz** |
| Morpho Challenge 2005–2010 (TR) | **Doğrulanamadı** | Etiket + `yüzey:etiket` segmentasyonu | Evet (ASCII kodlu) | Lisans netleşene kadar yalnız referans |
| TrMor2018 | MIT | Oflazer tarzı etiketler | Hayır | Bağlam ve sıklık için olabilir |
| UniMorph `tur` | CC BY-SA 3.0 | UniMorph özellikleri | Doğrulanamadı | Düşük öncelik; paradigma üretiminde Faz 2 için bakılabilir |
| ecerkmen/turkish-tokenization-part1 | MIT | `pencere-ler-den` | **Evet** (270 sözcük) | Dış doğrulama seti |
| MorphScore (Arnett & Bergen 2025), Türkçe | Doğrulanamadı | Gövde–ek sınırı | Kısmen (≤ 2 sınır) | İkincil ölçü |
| Google Turkish Web Treebank | Apache-2.0 | IG düzeyi + UD FEATS | Hayır | Örneklem |
| SIGMORPHON 2022 segmentasyon görevi | CC BY-SA 3.0 | Kanonik segmentasyon | — | **Türkçe yok** |
| MorphyNet | CC BY-SA 3.0 | Türetme/çekim ağı | — | **Türkçe yok** |
| METU-Sabancı ağaç bankası | Doğrulanamadı | — | — | Bakılmadı |

## 3. Kaynak notları

### 3.1 TRmorph

- **Erişim:** GitHub `coltekin/TRmorph`. Release yok; README "updated 2015-11". Bakımı fiilen
  durmuş görünüyor; son commit tarihi doğrulanamadı.
- **Segmentasyon:** `segment.xfst` yorumuna göre sınırları yüzeyde bırakan bir üretici;
  `segment.fst` ve `segment-only.fst` derleniyor, morf sınırı `-`.
- **Kaynağın kendi belirttiği belirsizlikler:**
  - Gerçek segmentasyon belirsizliği: `ev-leri` / `ev-ler-i`.
  - Alternatif morflar: `oku-r` / `oku-r-lar`.
  - Boş morfemler çıktıyı değiştirebiliyor; öneri, tireleri silip özgün sözcükle eşleşmeyi
    kontrol etmek. Bu kontrol aday üretim betiğinde zorunlu olacak.
- **Açık nokta:** Ünsüz yumuşamasında sınırın yeri (`kitab-ı` mı) belgelerde açıklanmıyor;
  kılavuz (`doc/trmorph-manual.pdf`) açılmadı. Pilotta gözlenecek ve kılavuzumuzdaki kurala
  (`kitab|ı`) dönüştürülecek.
- **Sözlüğe bağımlı:** Uydurma sözcüklerde kapsam sınırlı olabilir (sınanmadı).
- **Atıf:** Çöltekin (2010), LREC; Çöltekin (2014), LREC.
- **Derleme:** `foma` gerektirir. Kurulum yalnız aday üretimi için, sunucuda ayrı bir kapsayıcıda.

### 3.2 Zemberek-NLP

- **Erişim:** GitHub `ahmetaa/zemberek-nlp`, Java. Son sürüm 0.22.0; sürüm tarihi sayfada
  tutarsız görünüyor, doğrulanamadı.
- **Biçimler:** `SURFACE_SEQUENCE` (`gidiyor` → `gid iyor`, yumuşamış yüzey) bizim kuralımıza
  uygun olandır. `CANONICAL_SURFACE_SEQUENCE` (`git iyor`) kullanılmaz.
- **README'deki sınırlamalar:** Şapkalı harflerde sorun; özel ad ve kısaltmalarda hatalı
  çözümleme; bilinmeyen sözcükte boş sonuç veya `Unk`; sözlüğe bağımlı.
- **Atıf:** Resmî makale yok; proje sayfasına atıf isteniyor.

### 3.3 UD Turkish ağaç bankaları

- **Boyutlar (kaynak sayfalardan):** BOUN 9 761 cümle; Kenet 18 700 cümle / 178 700 token;
  Penn 9 560; Atis 5 432; Tourism 19 750; FrameNet ~2 700 cümle.
- **Biçim:** Lemma + FEATS; MISC'te `DerivedFrom=` gibi birkaç alan; yüzey segmentasyonu yok.
- **Not:** BOUN özellikleri otomatik çözümleyiciyle üretilip elle düzeltilmiş. Penn'in
  açıklaması ile üst verisi çelişkili (yarı otomatik / elle).
- **Kullanım:** Kök ve sözcük örneklemi, taşıyıcı cümle (C4) adayı. Türetilmiş veri
  yayımlanırsa **ShareAlike** yükümlülüğü değerlendirilmeli; kullanıcı kararı.
- **Atıf:** BOUN: Türk vd. (2022), LRE 56(1); Marşan vd. (2022), arXiv:2207.11782.
  IMST: Sulubacak vd. (2016), COLING. FrameNet: Marşan vd. (2021), GWC.

### 3.4 Morpho Challenge (Türkçe)

- **Erişim:** 2010 veri sayfası `wordlist.tur`, `goldstd_*.labels.tur` ve
  `goldstd_*.segmentation.tur` dosyalarını listeliyor.
- **İçerik:** Altın etiketler Boğaziçi'nin Oflazer tabanlı çözümleyicisinden; segmentasyonlar
  E. Arısoy'dan. Çözümleyici çıktısı olduğu için tam insan altını sayılmaz.
- **Biçim:** `yüzey:etiket`; karşılıksız parça `~`; birden çok doğru çözümleme virgülle.
- **Uyarı:** Türkçe harfler ASCII'ye çevrilmiş (`aCIkgOrUSlUlUGUnU`); ofset hesabından önce
  geri dönüştürme gerekir.
- **Doğrulanamayanlar:** Lisans/kullanım şartları, dosya boyutları ve sözcük sayısı. Sitenin
  TLS sertifikası geçersiz; sertifika doğrulamasız indirme bu oturumda yapılmadı.
- **Kullanım:** Lisans netleşirse, kendi altın verimizle karşılaştırma için dış referans
  (etiketleme kuralı farkları ayrıca belgelenerek).

### 3.5 TrMor2018

- Akyürek, Dayanık, Yuret (2019), TACL 7. MIT. 34 673 cümle, yalnız etiket çözümlemeleri.
- Segmentasyon vermez; bağlam ve sıklık katmanı için kullanılabilir.

### 3.6 İkinci taramada bulunanlar ve ilgili çalışmalar

- **ecerkmen/turkish-tokenization-part1** (MIT): `data/boundary_dataset.csv`, 270 sözcük,
  700 sınır; dokuz tokenizer Zemberek referansıyla puanlanmış. Metrikler kesinlik, duyarlılık
  ve **F0.5**; gerekçe: morfem içinde kesmek anlamsız parça üretir, kaçırılan sınır ise
  anlamlı birimleri bir arada tutar. Sonuçlar "ön/pilot" olarak işaretli.
- **MorphScore** (Arnett & Bergen 2025; arXiv 2507.06378, COLING 2025): 86 dil; Türkçe UD
  Kenet'ten. Gövde, lemma ile eşleşen alt dize; en çok iki sınır. Eleştiri: eklemeli dillerde
  ek–ek sınırlarını kaçırır.
- **Başar & Bisazza (2026), SIGTURK:** Türkçe minimal çift sözdizimi testi; morfem sayısı,
  alt sözcük sayısı ve tokenizer–morfem hizasının model başarısıyla ilişkisi. Faz 2 için
  doğrudan ilgili. Veri seti, lisans ve referans segmentasyon **doğrulanamadı** (PDF metni
  okunamadı).
- **Morpheus** (2026 ön baskı): Türkçe morfoloji farkında tokenizer; MorphScore makro-F1
  raporluyor. Bağımsız değerlendirme değil, yöntem önerisi.
- **UniSegments 1.0** (LREC 2022): Türkçe yalnız Morpho Challenge'dan; özgür olmayan lisans
  nedeniyle genel sürümde yok (arama sonucuna dayanıyor; tablo doğrulanamadı).

## 4. Sıklık kaynağı (karar bekliyor)

Açık lisanslı bir sözcük sıklığı listesi gerekiyor (`EXPERIMENT_PROTOCOL.md` §3.2). Bu taramada
ayrıca araştırılmadı. Seçenekler:

| Seçenek | Not |
|---|---|
| UD Turkish (BY-SA) birleşik derlemden sayım | ~60 bin cümle; düşük sıklık katmanı için küçük |
| TrMor2018 (MIT) derleminden sayım | 34 673 cümle; benzer boyut |
| Daha büyük açık derlem | Lisans ve boyut ayrıca taranmalı (ör. Leipzig Corpora, Wikipedia); **doğrulanmadı** |

Sıklık sayımları türetilmiş istatistiktir; derlem metni dağıtılmaz.

## 5. Lisans kuralları (önerilen)

- CC0, CC BY, MIT, Apache-2.0: kullanılabilir.
- CC BY-SA: kullanılabilir; türetilmiş veri yayımlanacaksa ShareAlike kararı gerekir.
- NC (ticari olmayan) ve lisansı doğrulanamayan kaynaklar: altın veriye girmez.
- Analizörler (TRmorph, Zemberek) yalnız aday üretir; çıktıları dağıtılacak veride lisans
  sorunu yaratmaz, ama sürüm ve atıf kaydedilir.

## 6. Açılan sayfalar

- https://github.com/coltekin/TRmorph
- https://raw.githubusercontent.com/coltekin/TRmorph/master/README.md
- https://github.com/coltekin/TRmorph/blob/master/segment.xfst
- https://github.com/ahmetaa/zemberek-nlp
- https://github.com/ahmetaa/zemberek-nlp/blob/master/morphology/README.md
- https://github.com/ahmetaa/zemberek-nlp/releases
- https://universaldependencies.org/treebanks/tr-comparison.html
- https://github.com/UniversalDependencies/UD_Turkish-BOUN
- https://github.com/UniversalDependencies/UD_Turkish-IMST
- https://github.com/UniversalDependencies/UD_Turkish-Kenet
- https://github.com/UniversalDependencies/UD_Turkish-Penn
- https://github.com/UniversalDependencies/UD_Turkish-Atis
- https://github.com/UniversalDependencies/UD_Turkish-Tourism
- https://github.com/UniversalDependencies/UD_Turkish-FrameNet
- http://morpho.aalto.fi/events/morphochallenge2010/datasets.shtml
- https://github.com/sigmorphon/2022SegmentationST
- https://github.com/kbatsuren/MorphyNet
- https://github.com/unimorph/tur
- https://github.com/ai-ku/TrMor2018
- https://github.com/google-research-datasets/turkish-treebanks
- https://github.com/catherinearnett/morphscore
- https://github.com/ecerkmen/turkish-tokenization-part1
- https://aclanthology.org/2026.sigturk-1.9/
- https://aclanthology.org/2022.lrec-1.122/
- https://lindat.mff.cuni.cz/repository/xmlui/page/licence-unisegs-1.0
- https://huggingface.co/papers/2606.18717
