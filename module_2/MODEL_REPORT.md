# Module 2 — Custom Transformer Design & Hyperparameter Report

| Model | Architecture | Params | Hyperparameters & Justification | Fresh Verified Metrics (`cpu`) |
| :--- | :--- | :--- | :--- | :--- |
| **Encoder Classifier** (`train_llm_encoder.py`) | 3-layer Multi-Head Self-Attention (`d_model=128`, `n_heads=4`, `d_ff=256`, mean+max pooling, dual category+urgency heads) | `511,245` | `epochs=36`, `lr=1.6e-3`, `AdamW(wd=2e-2)`, `CosineAnnealingLR`, `dropout=0.22`, `label_smoothing=0.06`. Mean+max pooling preserves both global context and sharp emergency keywords. | `val_acc=0.8102`, `test_acc=0.7731`, `macro_f1=0.7768`, `urgency_acc=0.6559` (loss `1.8784 → 0.5246`) |
| **Bidirectional MLM** (`train_llm_mlm.py`) | 3-layer Bidirectional Encoder + Tied MLM Projection (`[MASK]` objective, 22% random masking) | `~550k` | `epochs=45`, `lr=2e-3`, `max_len=36`. Predicts single AND multiple `[MASK]` tokens live in Swagger UI (`/api/v1/m2/encoder/fill-mask`). | See `module_2/artifacts/mlm_metrics.json` & `plots/mlm_loss.png` |
| **Decoder-Only LM** (`train_llm_decoder.py`, `train_llm_decoder_2.py`) | 3-layer Causal Self-Attention LM (`d_model=128`, `n_heads=4`, `d_ff=256`, upper-triangular mask) | `669,088` | Stage 1 pretrain (`24` epochs) → Stage 2 warm-start (`35` epochs, `lr=2e-3`, `label_smoothing=0.08`). Supports live `temperature`, `top_k`, `top_p` sampling presets (`0.2/0.75/1.15`). | Stage 1 `3.1418 → 1.0304`, Stage 2 `1.1945 → 1.1330`, `best_val_loss=4.9567` |
| **Seq2Seq Summarizer** (`train_llm_encoder_decoder.py`) | 3+3 Encoder-Decoder Transformer (`d_model=128`, `n_heads=4`, `d_ff=256`, greedy decode) | `1,222,006` | `epochs=45`, `lr=2e-3`, `dropout=0.18`. Compresses verbose complaints into concise auto-titles. | Loss `3.7724 → 0.6472`, `val_loss=5.4283`, `test_token_f1=0.2762` |

## Swagger UI Endpoints (`http://localhost:8002/docs`)
- `POST /api/v1/m2/encoder/predict` — Category + urgency + top-3 probabilities
- `POST /api/v1/m2/encoder/fill-mask` — Multi-`[MASK]` word prediction
- `POST /api/v1/m2/decoder/generate` — Warden/Admin drafted replies (`temperature`, `top_k`, `top_p`)
- `POST /api/v1/m2/seq2seq/summarize` — Concise complaint title generation
