# TR-MORPH v1 — araştırma tasarımı

**Durum:** TASLAK, onay bekliyor. Onay olmadan veri toplama, pilot, kod entegrasyonu veya push
yapılmaz. **Tarih:** 2026-12-15. Talep: `TR_MORPH_V1_REQUEST.md`.

**Belgeler:**

| Belge | İçerik |
|---|---|
| `RESEARCH_DESIGN.md` (bu) | Soru, kapsam, veri seti tasarımı, entegrasyon, kaynak, plan |
| `DATASET_SOURCES.md` | Kaynak taraması ve lisanslar |
| `METRIC_DEFINITIONS.md` | Metriklerin matematiksel tanımları ve istatistik |
| `EXPERIMENT_PROTOCOL.md` | Ön kayıt, etiketleme, kontroller, pilot, raporlama, Faz 2 çerçevesi |
| `schema/tr_morph_v1.schema.json` | Pilot ve ana set için JSON şeması |

## 1. Araştırma sorusu

Bilge'nin Türkçe metinlerde sağladığı tokenizasyon verimliliği, morfolojik sınırlarla ne ölçüde
uyumludur? Bu uyum, sözcük sıklığı ve karakter dizisi sıklığı kontrol edildiğinde devam ediyor mu?

**Yorum kuralları:**
- Tokenizasyon verimliliği morfolojik uyumla eş anlamlı değildir.
- Morfolojik segmentasyon başarısı, modelin morfolojik yetkinliğinin doğrudan kanıtı değildir.

## 2. Başlangıç noktası (mevcut veri)

- Ön tokenizer karşılaştırması (`lmhead/scripts/tokenizer_compare.py`; cümle seti yayımlanmadı):
  100 TR/EN cümle çifti. Bilge TR'de %45,7, EN'de %4,3 daha az token kullanıyor; TR token/kelime
  1,59 / 2,93.
- Seçilmiş örnekler iki farklı profil düşündürüyor, ama **ölçülmedi**:
  - Bilge kökü çoğu zaman doğru ayırıp ek zincirini tek token tutuyor
    (`Gel · emeyeceklerini`).
  - Qwen3 kökü de parçalıyor, bazı ek sınırlarını yakalıyor
    (`Ge · lem · eye · cek · ler · ini`).
- Bu iki profil, sınır metriklerinde farklı yönlerde görünür: birincisi yüksek kesinlik ve düşük
  duyarlılık, ikincisi tersi. Tek bir F1 ikisini aynı gösterebilir. Bu yüzden BP, BR, kök
  bütünlüğü ve birleştirme oranı ayrı raporlanır.

## 3. Kapsam

| | Faz 1 (bu tasarım) | Faz 2 (yalnız çerçeve) |
|---|---|---|
| Ölçülen | Tokenizer bölmelerinin morfem sınırlarıyla uyumu | Modelin morfolojik kurallara olasılık düzeyinde uyumu |
| Girdi | `tokenizer.json` (2 dosya) | Model ağırlıkları |
| Çıkarım | Yok | Var; ayrı onay |
| Puan | Kendi metrikleri | Kendi metrikleri; Faz 1 ile birleştirilmez |

## 4. Veri seti tasarımı

**Boyut:** Ana set 2 000 sözcük, pilot 200 (ayrı aileler). Aile sayısı hedefi ~350.

| Kategori | Kod | Ana set | Pilot | Ne sınanıyor |
|---|---|---|---|---|
| Çekim ekleri | `inflectional` | 300 | 30 | Çoğul, iyelik, hâl, kişi, zaman ekleri |
| Yapım ekleri | `derivational` | 300 | 30 | `-lIk`, `-CI`, `-lA`, `-sIz` vb. |
| Uzun ek zincirleri | `complex_chain` | 300 | 30 | ≥ 4 ek (`gel-eme-yecek-ler-i-ni`) |
| Ünlü uyumu | `vowel_harmony` | 250 | 25 | Aynı ekin dört/iki biçimi; kalın/ince, düz/yuvarlak kökler |
| Ses değişimleri | `morphophonemic` | 250 | 25 | Ünsüz yumuşaması, ünlü düşmesi, ünsüz ikizleşmesi, kaynaştırma |
| Uydurma sözcükler | `nonce` | 250 | 25 | Ses dizimine uygun yapay kök + gerçek ekler |
| Düşük sıklıklı | `low_frequency` | 200 | 20 | Gerçek ama seyrek sözcükler |
| Kontrol | `control` | 150 | 15 | Tek morfemli sözcükler; aşırı bölme |
| **Toplam** | | **2 000** | **200** | |

- Bileşik sözcükler (`compound`) ana kategorilere girmez; gerekirse küçük ayrı bir grup.
- Bir sözcük birden çok özelliği taşıyabilir (ör. hem uzun zincir hem yumuşama); ana kategori
  bir tane, diğerleri `secondary_categories`.
- **Zorluk (kural):** `easy` = 2 morfem ve ses değişimi yok; `medium` = 3–4 morfem veya bir ses
  değişimi; `hard` = ≥ 5 morfem veya ≥ 2 ses değişimi veya belirsizlik.
- Alanlar talepteki listeyi karşılar; ek alanlar: `family_id`, `root_surface_length`,
  `n_morphemes`, `frequency_band`, `nonce_pair_id`, `lexicalized`, `blind_subset`.
  Şema: `schema/tr_morph_v1.schema.json`.

**Hazır kaynakların rolü** (`DATASET_SOURCES.md` §1): Ana altın set yine bu çalışmada
üretilir; çünkü hazır kaynaklar ya küçük (ecerkmen, 270 sözcük), ya yalnız gövde sınırı veriyor
(MorphScore), ya lisansı belirsiz (Morpho Challenge), ya da morfem düzeyinde değil (TWT). Hazır
kaynaklar dış doğrulama, ikincil ölçü ve örneklem için kullanılır. İlgili çalışmalar (MorphScore,
Başar & Bisazza 2026, Morpheus) rapordaki karşılaştırma bölümüne girer.

**Veri seti kapalı tutulur** (önceki karar: test setleri kapalı). Depoya yalnız şema, betikler,
özet ve birkaç örnek girer; tam set `DATA/`.

## 5. Kod mimarisi

Önce çevrimdışı betik, sonra (gerekirse) platform modülü. Faz 1 için API veya arayüz gerekmez
(YAGNI); sonuçlar rapor olarak yayımlanır.

```
tr_morph/scripts/                  # Faz 1, çevrimdışı
    build_candidates.py              # kök havuzu → aileler → TRmorph/Zemberek aday segmentasyon
    make_nonce.py                    # uydurma kök üretimi ve yapı eşleri
    validate_dataset.py              # şema + morfem birleşimi = yüzey + ofset tutarlılığı
    score_tokenizers.py              # sınır çıkarma ve metrikler (saf fonksiyonlar)
    report.py                        # tablolar ve hata örnekleri
    tests/
        test_boundaries.py           # ofset, bayt bölünmesi, bağlam koşulları (yapay örnekler)
        test_metrics.py              # elle hesaplanmış T/G çiftleri
```

- `score_tokenizers.py` iki parçaya ayrılır: **sınır çıkarma** (tokenizer'a bağımlı) ve
  **metrikler** (yalnız `T`, `G` kümeleri alır, tokenizer'dan bağımsız). Metrik kodu ön kayıttan
  önce yapay örneklerle test edilir.
- Tokenizer'lar `--network none` kapsayıcıda yüklenir
  (yalnız `tokenizer.json`, ~10 MB). Model ağırlıkları yüklenmez.
- Aday üretim (TRmorph `foma`, Zemberek Java) ayrı bir araç kapsayıcısında; çıktılar dosyaya.
- Faz 2 gelirse mevcut log-olabilirlik altyapısı yeniden kullanılır; ayrı modül açılmaz.
  (Faz 2 protokolünde bunun mümkün olmadığı görüldü; bkz. `PHASE2_PROTOCOL.md` §5.)

## 6. Kaynak gereksinimleri

| Kalem | Tahmin | Dayanak |
|---|---|---|
| Hesap (Faz 1 puanlama) | Saniyeler; < 1 GB bellek | 2 000 sözcük × 4 koşul × 2 tokenizer; mevcut tokenizer karşılaştırması aynı ölçekte |
| Aday üretimi | Dakikalar; Java + foma kapsayıcısı | Kurulum dahil yarım gün mühendislik |
| Etiketleme | **Yok** | Altın sınırlar etiketlemesiz (`EXPERIMENT_PROTOCOL.md` §4) |
| İsteğe bağlı insan kontrolü | ~30–45 dk, bir kişi | 100 sözcük evet/hayır |
| Mühendislik | ~4–6 gün | Üretici + dönüştürücü + betikler, testler, rapor |
| Üretim servisine etkisi | Yok denecek kadar az | Model yüklenmiyor; kısa CPU işi |

Mühendislik süresi, Zemberek üreticisinin morfem başına yüzey çıktısı verip vermemesine bağlı (vermiyorsa kendi üreticimiz).

## 7. Uygulama planı

| Adım | İş | Çıktı | Kapı |
|---|---|---|---|
| 0 | Bu tasarımın onayı | Onay notu | **Kullanıcı** |
| 1 | Kararlar (§8) | Karar kaydı | **Kullanıcı** |
| 2 | Metrik ve sınır kodu + yapay testler; Zemberek üretici çıktısının doğrulanması | `tr_morph/scripts/` | Testler geçer |
| 3 | Ön kayıt | `PREREGISTRATION.md` (hash'ler) | Commit |
| 4 | Üretici (katman A), çözümleyici hattı ve dönüştürücü (katman B), katman C dönüşümü | Aday set | Doğrulama betiği geçer |
| 5 | Pilot (200) | Pilot raporu | Pilot ölçütleri (`EXPERIMENT_PROTOCOL.md` §7) |
| 6 | Ana set (2 000) üretimi + dondurma | Set SHA-256 | **Kullanıcı** |
| 7 | Ana puanlama ve rapor | `TR_MORPH_V1_RESULTS.md` | — |
| 8 | Faz 2 protokolü | Ayrı belge | **Kullanıcı** |

## 8. Kullanıcı kararı gereken noktalar

1. **Etiketlemesiz tasarım** (`EXPERIMENT_PROTOCOL.md` §4): yapım gereği altın + iki
   çözümleyicinin uyuşması + 270 sözcüklük insan seti. İsteğe bağlı 100 sözcüklük insan
   kontrolü yapılacak mı?
2. **Sıklık kaynağı:** `DATASET_SOURCES.md` §4'teki seçenekler; büyük açık derlem ayrıca
   taranmalı mı?
3. **ShareAlike:** UD (CC BY-SA) sözcükleri kullanılacak mı; set ileride yayımlanırsa BY-SA
   olur mu?
4. **Hazır kaynaklar:** ecerkmen setinin (MIT) dış doğrulama olarak, MorphScore'un (lisans doğrulanırsa) ikincil ölçü olarak kullanılması; Morpho Challenge lisansının netleştirilmesi.
5. **Boyut:** 2 000 / 200 hedefi korunacak mı? Etiketleme olmadığı için maliyet boyuttan bağımsız.
6. **Kaynaştırma harfi kuralı:** Birincil segmentasyonda sonraki eke bağlama
   (`araba|yı`) uygun mu?
