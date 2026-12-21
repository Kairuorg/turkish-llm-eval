# lmhead: çıkış katmanı hassasiyeti betikleri

Bulgular `TECHNICAL_NOTE.md`'de. Bu dosya betiklerin nasıl çalıştırılacağını anlatır.

## Ortam

- Python 3.12, torch 2.11.0 (CPU), transformers 5.5.4, numpy.
- `q2_isolate_v2.py` için ek olarak llama.cpp'nin `gguf-py` paketi gerekir.
- Model yükleyen betikler (`hf_precision.py`, `lmhead_isolate.py`, `hf_head_perf.py`) 9B
  ölçeğinde FP32 geçiş yaptığı için ~40 GB RAM ister.
- Ölçümler ağsız kapsayıcılarda yapıldı. Modeller yerel dizinden yüklendi.

## Girdi biçimi

Prompt dosyası (`--prompts`), şu biçimde bir JSON'dur:

```json
{"items": [{"id": "s01", "prompt": "Türkiye'nin başkenti"}, ...]}
```

Çalışmada kullanılan 39 promptluk set kapalıdır. Kendi setinizi kullanabilirsiniz. Mekanizma
prompt içeriğine bağlı değil, logitlerin büyüklüğüne bağlıdır.

## Betikler

```bash
# 1. Katman bazında tanılama: FP32, BF16 (SDPA ve eager), BF16 gövde + FP32 kafa
python3 hf_precision.py --hf MODEL_DIR --prompts prompts.json --ids s01,s02 \
    --threads 6 --out hfprec.json

# 2. Tek etken izolasyonu (V0–V9), tüm pozisyonlar
python3 lmhead_isolate.py --hf MODEL_DIR --prompts prompts.json --threads 6 --out h2.json

# 3. Prompt düzeyinde cluster bootstrap (model yüklemez)
python3 stats_reanalysis.py --h2-dir DIR_WITH_h2_MODEL.json --q1-dir DIR_WITH_Q1 --out stats.json

# 4. Kafa seçenekleri: doğruluk, bellek, süre (referans FP32 logitleri .npz olarak gerekir)
python3 hf_head_perf.py --hf MODEL_DIR --ref-npz ref_fp32_logits.npz \
    --texts perf_texts.json --reps kisa=3,orta=3,uzun=0 --n-predict 64 --threads 6 \
    --out heads.jsonl

# 5. Token verimliliği (TR/EN paralel set)
python3 tokenizer_compare.py --dataset pairs.json --tok bilge=BILGE_DIR --tok qwen3=QWEN3_DIR \
    --out-json tok.json --out-md tok.md
```

`q2_isolate_v2.py`, llama.cpp dökümlerine dayanır: BF16 ve Q8_0 GGUF'ları, `llama-debug`
gömme ve logit dökümleri. Girdiler betiğin başındaki açıklamada listeleniyor.

## Notlar

- Betiklerin açıklamalarında iç tasarım belgelerine atıf var (`LMHEAD_ISOLATION_DESIGN.md`,
  `PERF_N1_PLAN.md`, `Q2_ISOLATION_DESIGN.md`). Bu belgeler depoda yok. Gerekli içerik betik
  açıklamalarında ve `TECHNICAL_NOTE.md`'de özetlendi.
- `hf_head_perf.py` belleği cgroup v2 `memory.stat` dosyasından okur. Kapsayıcı dışında bu
  değer `null` döner.
- Paylaşım için betiklerde yalnız açıklama metinleri ve örnek yollar değiştirildi. Hesap koduna
  dokunulmadı.
