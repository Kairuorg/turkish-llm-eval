# TR-MORPH v1

Bulguların özeti `TECHNICAL_NOTE.md`'de. Bu dosya belgelerin okuma sırasını ve kodun nasıl
çalıştırılacağını anlatır.

## Belgeler (`docs/`)

| Sıra | Dosya | İçerik |
|---|---|---|
| 1 | `RESEARCH_DESIGN.md` | Araştırma soruları, kapsam, tasarım kararları |
| 2 | `DATASET_SOURCES.md` | Kaynak taraması ve lisanslar |
| 3 | `METRIC_DEFINITIONS.md` | Metriklerin tanımları ve kenar durumları |
| 4 | `EXPERIMENT_PROTOCOL.md` | Faz 1 protokolü |
| 5 | `PREREGISTRATION.md` | Faz 1 ön kaydı ve ekleri (kararlar, kaynak hash'leri) |
| 6 | `PILOT_RESULTS.md`, `TR_MORPH_V1_RESULTS.md` | Faz 1 pilot ve ana sonuçlar |
| 7 | `PHASE2_PROTOCOL.md` | Faz 2 protokolü ve ön kaydı |
| 8 | `PHASE2_PILOT_RESULTS.md`, `TR_MORPH_V1_PHASE2_RESULTS.md` | Faz 2 pilot ve ana sonuçlar |

- `docs/main/`: Ana sonuçların toplu tabloları (JSON). Örnek sözcük içermez.
- `docs/prereg/`: Ön kayıt sırasında üretilen yapı raporları ve ofset sondası.
- `schema/tr_morph_v1.schema.json`: Veri seti şeması.

**Paylaşım kopyası hakkında.**
- Bazı belgelerin başında "TASLAK, onaylanmadı" ya da "TASLAK, onay bekliyor" yazıyor. Bu,
  belgenin yazıldığı anın durumudur. `RESEARCH_DESIGN.md`, `METRIC_DEFINITIONS.md`,
  `EXPERIMENT_PROTOCOL.md`, `DATASET_SOURCES.md` ve şema 2026-12-15'te, `PHASE2_PROTOCOL.md`
  2026-12-20'de onaylandı (Ek 1). Ön kayıttaki hash'ler değişmesin diye başlıklar düzeltilmedi.
- Belgeler iç kayıtların kopyasıdır. Sunucu yolları (`DATA/`, `REPORTS/` olarak), iç servis ve
  imaj adları genelleştirildi. Sayılar, eşikler ve kararlar değişmedi.
- "Kullanıcı" çalışmayı yöneten proje sorumlusunu, "Claude" analizde kullanılan yapay zekâ
  asistanını ifade eder. Bazı ön kayıt kararları bu asistana bırakıldı; belgelerde öyle yazılı.
- Bazı belgeler depoda olmayan iç belgelere atıf yapar (ör. `APPROVALS.md`,
  `TR_MORPH_V1_REQUEST.md`, `LMHEAD_ANNEX_RESULTS.md`). lm_head ile ilgili olanların özeti
  `../lmhead/TECHNICAL_NOTE.md`'de.
- Ön kayıttaki betik hash'leri iç depodaki sürümlere aittir. Paylaşım için şu yedi betikte
  yalnız açıklama metni ve veri yolu ayarı değişti, hesap koduna dokunulmadı:
  `trmorph_analyzers.py`, `trmorph_build.py`, `phase2_build.py`, `phase2_score.py`,
  `phase2_bf1.py`, `phase2_selftest.py`, `score_tokenizers.py`. Diğer betikler ve testler
  bayt düzeyinde aynı.

## Ortam

- Python 3.10+ (testler 3.10.12 ile çalıştı).
- Faz 1: `tokenizers`; tablolar için `numpy`.
- Faz 2 puanlama: torch 2.11 (CPU), transformers 5.5.4. Model başına ~30 GB RAM.
- Çözümleyiciler: Docker. `scripts/tools/Dockerfile`, Java (Zemberek), foma ve C ön işlemcisi
  (TRmorph derlemesi) içerir. Çözümleyiciler her zaman `--network none` ile çalıştırıldı.

Testler (veri gerektirmez):

```bash
cd scripts && python3 -m pytest -q tests
```

## Veri dizini

Betikler veriyi `TRMORPH_DATA` ortam değişkeninin gösterdiği dizinde arar (varsayılan
`data/tr_morph_v1`). Tokenizer'lar `TRMORPH_HF_DIR` altında beklenir
(`Bilge-9B-base@80a1afc/tokenizer.json`, `Qwen3-8B-Base@49e3418/tokenizer.json`). Çözümleyici
imajının adı `TRMORPH_IMAGE` ile değiştirilebilir (varsayılan `tr-morph-tools:v1`).

Kaynak sürümleri ve hash'leri `docs/PREREGISTRATION.md` Ek 1–3'te. Beklenen yerleşim:

```
$TRMORPH_DATA/
  raw/
    trwiki-20261201-pages-articles1*.bz2     # Türkçe Vikipedi dökümü (4 parça)
    zemberek-0.22.0/zemberek-full.jar
    UD_Turkish-{BOUN,Kenet,Penn,Atis,Tourism,FrameNet}/*.conllu
    turkish-tokenization-part1/data/boundary_dataset.csv
  build/
    zemlex/master-dictionary.dict             # JAR içindeki tr/master-dictionary.dict
    zemseg/ZemSeg.class                       # scripts/tools/ZemSeg.java, imajda javac ile
    trmorph/segment.fst                       # TRmorph, imajda foma ile derlenir
  work/
    trwiki_20261201_freq.tsv                  # trmorph_freq.py çıktısı
```

`build/` adımları iç çalışmada elle yapıldı. Ayrıntılar ve beklenen hash'ler
`docs/PREREGISTRATION.md` Ek 1'de.

## Çalıştırma

```bash
cd scripts
docker build -t tr-morph-tools:v1 tools/

# Sıklık listesi (yalnız sayımlar yazılır)
python3 trmorph_freq.py $TRMORPH_DATA/work/trwiki_20261201_freq.tsv $TRMORPH_DATA/raw/trwiki-*.bz2

# Faz 1: aday setler (deterministik, tohum 2026), şema doğrulaması, puanlama, rapor
python3 trmorph_build.py OUT_DIR
python3 trmorph_validate.py ../schema/tr_morph_v1.schema.json OUT_DIR/tr_morph_v1_main.json
python3 score_tokenizers.py ROWS.jsonl OUT_DIR/tr_morph_v1_main.json OUT_DIR/tr_morph_v1_layer_c.json \
    -- bilge=BILGE/tokenizer.json qwen3=QWEN3/tokenizer.json
python3 trmorph_report.py REPORT.json ROWS.jsonl ROWS_RERUN.jsonl OUT_DIR/build_report.json \
    OUT_DIR/tr_morph_v1_main.json OUT_DIR/tr_morph_v1_layer_c.json
python3 trmorph_tables.py TABLES.json ROWS.jsonl BILGE/tokenizer.json QWEN3/tokenizer.json \
    OUT_DIR/tr_morph_v1_main.json OUT_DIR/tr_morph_v1_layer_c.json
python3 trmorph_results_md.py TABLES.md REPORT.json TABLES.json

# Faz 2: minimal çiftler, model puanlama (her model ayrı, bir seferde bir model), rapor
python3 phase2_build.py P2_DIR
python3 phase2_score.py --hf BILGE_DIR --data P2_DIR/phase2_main.json --out rows_bilge.jsonl
python3 phase2_score.py --hf QWEN3_DIR --data P2_DIR/phase2_main.json --out rows_qwen3.jsonl
python3 phase2_bf1.py bf1.json P2_DIR/phase2_main.json bilge=BILGE/tokenizer.json qwen3=QWEN3/tokenizer.json
python3 phase2_report.py report.json P2_DIR/phase2_main.json bilge=rows_bilge.jsonl \
    qwen3=rows_qwen3.jsonl --bf1 bf1.json
python3 phase2_results_md.py tables.md report.json
```

- Faz 1 puanlaması saniyeler sürer.
- Faz 2 puanlaması tek bir CPU sunucusunda 6 iş parçacığıyla Bilge için ~3,6 saat, Qwen3 için
  ~6,7 saat sürdü.
- `score_tokenizers.py` aynı girdiyle bayt düzeyinde aynı çıktıyı üretir. Bunu iki kez
  çalıştırıp karşılaştırın (`ROWS_RERUN.jsonl`).
