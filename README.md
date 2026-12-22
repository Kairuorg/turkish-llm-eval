# Türkçe yerel dil modeli değerlendirmesi: Bilge-9B-base ve Qwen3-8B-Base

> **TASLAK, yayımlanmadı.** Bu depo yerel bir paylaşım taslağıdır. Yayımlama kararı proje
> sorumlusuna ve kuruma aittir.

English summary: `README.en.md`.

İki açık ağırlıklı temel (base) modeli, Bilge-9B-base ve Qwen3-8B-Base'i CPU üzerinde
karşılaştıran çalışmaların yöntemi, kodu ve özet sonuçları:

1. **Çıkış katmanı (lm_head) hassasiyeti ve çıkarım sadakati** (`lmhead/`).
   - Bilge'nin logitleri ~212 birimlik ortak bir kayma taşıyor.
   - HF transformers BF16 yolunda bu kayma, logitlerin BF16'ya yuvarlanmasıyla dağılımı bozuyor.
   - FP32 ya da merkezlenmiş bir çıkış kafası sorunu gideriyor. llama.cpp GGUF BF16 yolunda
     sorun yok.
2. **TR-MORPH v1: Türkçe morfoloji** (`tr_morph/`).
   - Faz 1: tokenizer bölmelerinin morfem sınırlarıyla uyumu.
   - Faz 2: modelin minimal çiftlerde kurala uygun biçimi tercih edip etmediği.
   - Önceden kaydedilmiş protokol izlendi. Birincil uç noktalarda iki model arasında fark yok,
     ama hata profilleri farklı.
3. **TR-60 v2: Türkçe yetkinlik testi** (`tr60/`, yalnız özet sonuçlar; set kapalı).
   - Bilge 55/60, Qwen3 51/60. Fark en çok deyimlerde; 60 maddelik pilot set üstünlük
     iddiasına yetmez.

## Başlarken

| Okumak istediğin | Dosya |
|---|---|
| lm_head bulgusunun kısa özeti | `lmhead/TECHNICAL_NOTE.md` |
| TR-MORPH v1'in kısa özeti | `tr_morph/TECHNICAL_NOTE.md` |
| TR-MORPH tam yöntem ve sonuçlar | `tr_morph/docs/` (okuma sırası `tr_morph/README.md`'de) |
| TR-60 v2 özet sonuçları | `tr60/README.md`, `tr60/tr60_v2_summary.json` |
| Kod | `lmhead/scripts/`, `tr_morph/scripts/` |

## Modeller

| Model | Revizyon | Kaynak |
|---|---|---|
| Bilge-9B-base | `80a1afc` | Hugging Face |
| Qwen3-8B-Base | `49e3418` | Hugging Face |

Model ağırlıkları bu depoda yok. Lisans koşulları için modellerin kendi kartlarına bakın.

## Neler bu depoda değil

- **Değerlendirme setleri.**
  - lm_head çalışmasının 39 promptluk doğrulama seti ve Türkçe yetkinlik seti (TR-60) kapalı.
    Açılırlarsa sonraki modellerin eğitim verisine sızabilir ve test olarak işe yaramaz hale
    gelirler. TR-60 v2'nin yalnız toplu sonuçları `tr60/`'da.
  - TR-MORPH'un donmuş setleri dosya olarak dağıtılmıyor. Ancak üretici kod depoda ve setler
    açık kaynaklardan (Vikipedi dökümü, UD ağaç bankaları, Zemberek, TRmorph) deterministik
    olarak yeniden üretilebiliyor. Bu bilinçli bir tercih: ön kayıtlı bir çalışmada yeniden
    üretilebilirlik önceliklidir. Sonuç olarak **TR-MORPH v1 setleri kamuya açık sayılmalıdır.**
    Kapalı bir değerlendirme gerekiyorsa aynı kodla, yayımlanmamış yeni bir tohumla v2 seti
    üretilmelidir.
- **Ham çıktılar.** Satır düzeyi puanlar ve logit dökümleri depoda yok, yalnız toplu sonuçlar var
  (`tr_morph/docs/main/`).
- **Kimlik (öz-tanımlama) sonuçları.** Kural tabanlı etiketlerin insan uyumu (Cohen κ) henüz
  ölçülmedi. Bu yüzden bu taslağa alınmadı.
- **Sunucuya ve kuruma özgü ayrıntılar.** Dosya yolları, iç servis adları, donanım ayrıntıları ve
  iç depo geçmişi çıkarıldı. Belgelerdeki kısa commit kimlikleri (ör. `32a888f`) iç depoya
  işaret eder; bu depoda karşılıkları yok.

## Sınırlılıklar

- **Tek sunucu, tek donanım.** Bütün ölçümler GPU'suz tek bir x86 CPU sunucusunda, deney başına
  6 iş parçacığıyla yapıldı. Sayısal sonuçlar (KL, beraberlik oranları) başka donanımda ve
  başka kütüphane sürümlerinde değişebilir. Hız sayıları bu donanıma özgüdür.
- **Küçük setler.** lm_head doğrulaması 39 prompt üzerindedir. Güven aralıkları yalnız bu set
  içinde geçerlidir.
- **İki model.** Sonuçlar bu iki modelin bu revizyonları içindir.
- **Yapay zekâ desteği.** Analiz, kod ve belgeler bir yapay zekâ asistanı (Claude) yardımıyla
  hazırlandı. Kararlar ve onaylar proje sorumlusuna aittir. TR-MORPH'ta altın veri kaynağı olarak
  hiçbir dil modeli kullanılmadı.

## Lisans

- **Kod** (`*.py`, `*.java`, `Dockerfile`): Apache License 2.0 (`LICENSE`, `NOTICE`). Telif sahibi: Kairu.
- **Belgeler ve özet tablolar:** CC BY 4.0 (`LICENSE-docs`).

Kullanılan üçüncü taraf kaynaklar ve lisansları (ayrıntı `tr_morph/docs/DATASET_SOURCES.md`):

| Kaynak | Lisans | Bu depoda |
|---|---|---|
| Zemberek 0.22.0 | Apache 2.0 | Yok; `ZemSeg.java` yalnız onun API'sini çağırır |
| TRmorph | MIT | Yok |
| UD Turkish ağaç bankaları (BOUN, Kenet, Penn, Atis, Tourism, FrameNet) | CC BY-SA 4.0 | Yok |
| ecerkmen/turkish-tokenization-part1 | MIT | Yok |
| Türkçe Vikipedi dökümü | CC BY-SA 4.0 | Yok |

## Model adları

"Bilge", TÜBİTAK BİLGEM'in ticari markasıdır; "Qwen" Alibaba Cloud'a aittir. Bu adlar burada
yalnız incelenen modelleri tanımlamak için kullanılıyor. Bu çalışma TÜBİTAK, TÜBİTAK BİLGEM
ya da Alibaba Cloud tarafından onaylanmamış, desteklenmemiş veya doğrulanmamıştır. Model
ağırlıkları, tokenizer dosyaları ve model çıktıları bu depoda dağıtılmıyor.
