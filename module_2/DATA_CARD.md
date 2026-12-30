# Module 2 — Dataset Card (`complaints_dataset_v3_leakfree`)

- **Source:** Curated KL University campus helpdesk dataset with 15 distinct complaint families per category × 9 domains (`mess_food`, `water_supply`, `plumbing`, `electrical`, `sanitation`, `network`, `carpentry`, `security`, `general_inquiry`), totaling **135 families**.
- **Licence:** MIT / Academic Coursework.
- **Size:** `3,240` cleaned complaint records (with Hinglish/colloquial & urgency-aligned paraphrases).
- **Cleaning Steps:**
  1. Whitespace & punctuation normalization.
  2. Strict **family-level 60/20/20 split** (`train=1,944`, `val=648`, `test=648`) — verified zero template/family overlap across splits.
  3. Dedicated `water_supply` class separating RO purifiers from general washroom plumbing.
- **MLM Corpus (`train_llm_mlm.py`):** Official circulars from `module_3/knowledge_base/campus_circulars.json` + domain rule sentences + **train split only** (zero test leakage).
- **Tokenizer Vocabulary Sizes (fit on train split only):**
  - Encoder Classifier: `859` tokens
  - MLM (`[MASK]` Predictor): dynamic campus vocab (`<= 2,500` with `[mask]`)
  - Decoder LM (Stage 1 + Stage 2): `1,056` tokens
  - Seq2Seq Summarizer: `886` tokens
