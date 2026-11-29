# Cognitive Gold Price Forecasting with News Sentiment

CPE663 Cognitive Computing, Term Project. Kodchamon Srikate (69070701614).

A cognitive forecasting system for world gold (XAU/USD) and the Thai 96.5% gold bar. It reads gold news with FinBERT, combines it with market and macroeconomic data in an LSTM ensemble, and explains each next-day forecast with SHAP, in US dollars and Thai baht.

| Stage | Component |
|---|---|
| Perception | FinBERT sentiment of GDELT / Google News headlines |
| Memory | 20-day sliding window, LSTM hidden state |
| Fusion and reasoning | 7 market + 5 news features, 3-seed LSTM ensemble |
| Adaptation and self-monitoring | has-news flag, automatic news-source switch, sentiment vs. price check |
| Explanation | SHAP attributions turned into a sentence |

## Repository contents

| File | Purpose |
|---|---|
| `main.ipynb` | Full pipeline: data, Thai price, news, features, models, monthly evaluation, SHAP, Thai comparison, window sensitivity |
| `news_content_analysis.py` | News-topic analysis of the paper's Table VIII: `python news_content_analysis.py --data data` |
| `download_gdelt_news.py` | Resumable GDELT headline downloader with adaptive rate limiting (standard library only) |
| `data/` | Cached inputs used in the paper: Yahoo Finance and FRED series, `gdelt_headlines.jsonl` (365 weekly chunks), `headline_sentiment.csv` (74,296 FinBERT-scored headlines), `gdelt_tone.csv`, and `gta_thai_gold.csv` (daily Gold Traders Association price of the 96.5% bar, Oct 2019 – Nov 2026) |
| `results/` | Tables and figures reported in the paper (`results_xau.csv`, `results_thai.csv`, `summary.csv`, `explanation.txt`, figures 01–09) |
| `requirements.txt` | Python dependencies |

## Requirements

- Python 3.10 or newer
- A GPU is optional (the results in the paper used a Colab T4)
- No API keys: Yahoo Finance, FRED CSV, GDELT DOC 2.0 and Google News RSS are public

## Run in Google Colab

1. Open `main.ipynb` in Colab and choose **Runtime → Change runtime type → T4 GPU**.
2. To reproduce the paper's numbers without downloading again, copy this repository's `data/` folder into `MyDrive/cpe663/data/`. With an empty folder the notebook downloads everything itself and, without `gta_thai_gold.csv`, uses the formula Thai price.
3. **Runtime → Run all**. Tables and figures are written to `MyDrive/cpe663/results/`.

## Run locally

```bash
git clone https://github.com/kodcham1999/CPE663-Gold-Forecasting.git
cd CPE663-Gold-Forecasting
python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r requirements.txt

# optional: download news first (resumable, about one request every 6 s)
python download_gdelt_news.py --out data --start 2019-12-01 --end 2026-11-25

jupyter notebook main.ipynb
```

In the configuration cell, comment out the Google Drive lines and set:

```python
DATA, OUT = "data", "results"
```

Large downloads can be split across machines:

```bash
python download_gdelt_news.py --out part1 --part 1 --parts 2
python download_gdelt_news.py --out part2 --part 2 --parts 2
python download_gdelt_news.py --merge part1 part2 --out data
```

## Notes

- Cached files (`yf_*.csv`, `fred_*.csv`, `headline_sentiment.csv`, `gdelt_tone.csv`) make re-runs fast. Uncomment the first code cell to delete them and refresh the data.
- FinBERT scores are recomputed automatically when the number of headlines changes.
- LSTM training on a GPU is not bit-exact, so metrics can differ slightly between runs.
- Test period: 2 Jan 2025 – 24 Nov 2026 (478 trading days). Training: Jan 2020 – Jun 2024. Validation: Jul – Dec 2024.

## Main results (test set)

| Model | XAU MAE (USD) | XAU direction | Thai MAE (THB) | Thai direction |
|---|---|---|---|---|
| Naive (random walk) | 46.97 | 0.544 | 532 | 0.498 |
| ARIMA(1,1,1) | 47.11 | 0.498 | 533 | 0.548 |
| LSTM | 46.69 | 0.552 | 491 | 0.655 |
| LSTM + sentiment | 46.86 | 0.561 | 486 | 0.657 |

News sentiment gives the best direction accuracy, including on high-volatility days, and the best Thai gold forecast, while no model clearly beats the random walk on price error. Full details are in the paper.

## Disclaimer

This is an academic project. The forecasts are not financial advice.
