# Zippto Night Owl project

This repo contains a reproducible analysis, answer table, SQL reference, Streamlit dashboard and report.

## Quick start
```bash
python -m venv .venv
# Windows: .venv\Scripts\activate
# macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
python analysis.py --zip data/zippto_night_owl_v1.1.zip
streamlit run app.py
```
The supplied dataset archive is in `data/`. Analysis outputs are in `outputs/`.

## Main deliverables
- `REPORT.pdf` / `REPORT.md` — report and all 12 answers with methods
- `CFO_memo.md` — one-page decision memo
- `app.py` — interactive dashboard
- `analysis.py` — reproducible Python analysis
- `sql/answer_queries.sql` — SQL query reference
- `AI_judgment.md` — AI-use reflection
- `outputs/` — cleaned data, quality audit, answer table, experiment and margin outputs

## Important conventions
- Z-suffixed timestamps are UTC and converted to IST; naive app timestamps are treated as IST.
- Duplicates are identified by `order_id`, not exact row equality.
- Refunds are separate negative events and linked by removing the `-R` suffix.
- Net revenue = 22% × (GMV − discount − refund GMV) + delivery fee.
- Night fixed store costs include every enabled store-night in the 56-day launch window, including zero-order store-nights.
