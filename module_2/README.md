# Module 2 — Custom PyTorch Transformers (`:8002`)

Implements three custom PyTorch transformer architectures trained on `campus_helpdesk_complaints_v1` (240 stratified records across 8 complaint categories and 4 urgency levels):

1. **Encoder Classifier (`module_2/models/encoder.py`)**: Multi-head self-attention encoder (`HelpdeskEncoderClassifier`) predicting complaint `category` and `urgency`.
2. **Decoder LM (`module_2/models/decoder.py`)**: Causal self-attention transformer (`HelpdeskDecoderLM`) generating helpdesk reply drafts with configurable `temperature`, `top_k`, and `top_p`.
3. **Encoder-Decoder Seq2Seq (`module_2/models/seq2seq.py`)**: Seq2seq transformer (`HelpdeskSeq2SeqSummarizer`) compressing raw complaints into concise ticket titles.

## Train & Evaluate
```powershell
.\.venv\Scripts\python.exe module_2\data\build_dataset.py
.\.venv\Scripts\python.exe module_2\evaluate.py
```

## Run Service & Tests
```powershell
.\.venv\Scripts\python.exe -m uvicorn module_2.main:app --host 0.0.0.0 --port 8002 --reload
.\.venv\Scripts\pytest.exe module_2\tests\test_module2.py -v
```
