# Misinformation and public sentiment across three politically charged events in India

**Essentials of Data Science: Final Project,**

Team: Geshna Akula(SE24UCSE256),  Bujulu Sai Teja Reddy(SE24UARI194)


> **Research paper:** [`reports/research_paper.pdf`](reports/research_paper.pdf)
>
> **Demo video:** [https://mahindraecolecentrale-my.sharepoint.com/:f:/g/personal/se24uari194_mahindrauniversity_edu_in/IgAVs8jU37DrSaaS84uuKf2pAVeqArBeSru_84Tf_T2V2y8?e=yzu4JA]
---

## 1. Overview

How do fact-checked misinformation and public reaction differ across three different kinds of politically charged event in India?

| Event | Type | Period |
|---|---|---|
| Cockroach Janta Party (CJP) protests over the NEET-UG 2026 paper leak | Protest / student movement | May – Sep 2026 |
| Special Intensive Revision (SIR) and the "13 crore voters deleted" claim | Electoral administration | Sep – Nov 2026 |
| Operation Sindoor | National security | May 2025 |

We built a linked, event-keyed dataset from three sources (**fact-check records**, **YouTube comments** and **Wikipedia page views**), tested five pre-registered hypotheses, and compared four sentiment models against human labels.

| | Hypothesis | Result |
|---|---|---|
| H1 | Fact-check verdicts differ across events | No detectable difference: 79–89% rated False in every event (permutation p = 0.12) |
| H2 | Claim types differ across events | Significant but exploratory (p = 0.016, Cramér's V = 0.25), driven by two SIR statistic claims; out-of-context media dominates all three |
| H3 | Comment sentiment differs across events | No meaningful difference: negligible effect under every model (ε² ≤ 0.003); RoBERTa's small comment-level difference (CJP slightly more negative than SIR, p = 0.0001) vanishes at video level (p = 0.37) |
| H4 | Sentiment / engagement differ before vs after fact-checks | Inconclusive; the drop in likes is largely a comment-age artefact |
| H5 | Lag from event to fact-check differs across events | Yes: Sindoor median 5 days vs CJP 85 days from onset (ε² = 0.74); SIR depends on the reference date |
| Model | Which sentiment model best matches humans? | Pretrained RoBERTa is best (macro-F1 0.72, κ = 0.56) on 95 human-labelled comments, ahead of VADER (0.52), tuned TF-IDF + Logistic Regression (0.51) and the majority baseline (0.21) |

All findings are associations, not causal claims.

## 2. Repository structure

```
config/events.yaml            event definitions, windows, search keywords
src/collection/               data collection (YouTube API, Fact Check API, publisher feeds, Wikipedia)
src/processing/               cleaning, language labels, sampling, fact-check dataset build
src/analysis/                 hypothesis tests (H1–H5), sentiment scoring and validation
notebooks/
  01_exploratory_analysis.ipynb        dataset overview, EDA figures, H1/H2 figures
  sentiment_model_comparison.ipynb     model development, tuning, evaluation, demo
data/
  clean/                      fact-check dataset (+ claim types, audit)
  processed/youtube/public/   comment and video metadata, sentiment scores (no comment text)
  processed/youtube/private/  comment text and labels (git-ignored, not shared)
  raw/wikipedia_pageviews.csv daily page views
  reference/channel_types.csv hand-labelled channel types
reports/                      results per hypothesis (.md) and figures/
docs/data_dictionary.md       every file and column explained
logs/                         collection logs
```

## 3. Dataset

| Source | Records | How collected |
|---|---|---|
| YouTube comments | 408,976 comments on 1,587 videos (185 with comments in window); 6,000-comment balanced English sample for sentiment | YouTube Data API v3 search + `commentThreads`, with a full-history pull for the most-commented videos |
| Fact-checks | 172 records → 151 unique claims (Vishvas News 105, Alt News 53, others 14) | Google Fact Check Tools API and publisher sites' ClaimReview markup |
| Wikipedia | 924 article-days, 6 articles | Wikimedia Pageviews API |
| Sentiment labels | 96 human-labelled + 541 AI-labelled English comments | Team labelling; LLM annotator with the same guide (validated against the human labels, κ = 0.78) |

**What is in this repository:** the fact-check dataset, Wikipedia page views, comment and video metadata without text, sentiment scores, and all results.
**What is not:** comment text and raw API dumps (YouTube terms of service and commenter privacy). They can be re-collected with the scripts and your own API key; IDs in the public files let you re-fetch the same comments.

Column-by-column descriptions: [`docs/data_dictionary.md`](docs/data_dictionary.md).

Changes from the proposal: GDELT news was dropped (sparse, noisy results for these events), Reddit was not collected (optional), and Wikipedia page views were added as an attention measure for H5.

## 4. Setup

```bash
python -m venv .venv && source .venv/bin/activate     # Python 3.10+
pip install -r requirements.txt
cp .env.example .env                                   # then add your YouTube API key
```

## 5. How to run

**Just the analysis (uses the files already in the repo):**

```bash
jupyter notebook notebooks/01_exploratory_analysis.ipynb        # EDA + H1/H2 figures
python src/analysis/factcheck_h1_h2_h5.py                        # H1, H2, H5
python src/analysis/wikipedia_attention.py                       # H5 with Wikipedia peaks
```

The H3, H4 and model notebook need the private comment text, so run the full pipeline first.

**Full pipeline (re-collect everything):**

| Step | Command | Output |
|---|---|---|
| 1. Fact-checks | `python src/collection/collect_factcheck_api.py` then `python src/collection/collect_publisher_feeds.py` | `data/raw/factchecks/`, `data/raw/publisher_feeds/` |
| 2. Build fact-check dataset | `python src/processing/build_factcheck_dataset.py` | `data/clean/factcheck_dataset.csv` |
| 3. YouTube | `python src/collection/youtube_collector.py` (add `--deep-videos N` for full comment histories) | `data/raw/youtube/` |
| 4. Clean comments | `python src/processing/clean_youtube.py` | `data/processed/youtube/{public,private}/` |
| 5. Wikipedia | `python src/collection/collect_wikipedia_pageviews.py` | `data/raw/wikipedia_pageviews.csv` |
| 6. Sentiment (VADER) | `python src/analysis/sentiment_youtube.py` | `comments_sentiment.csv`, validation sheet |
| 7. Hypotheses | `python src/analysis/factcheck_h1_h2_h5.py`, `h3_sentiment_events.py`, `h4_before_after_factcheck.py`, `wikipedia_attention.py` | `reports/*.md`, `reports/figures/` |
| 8. Notebooks | `01_exploratory_analysis.ipynb`, then `sentiment_model_comparison.ipynb` | EDA and model figures, `reports/model_comparison.md` |

YouTube search costs 100 quota units per call against a 10,000-unit daily limit, so step 3 may need several days.

## 6. Methods in brief

- **Statistics:** permutation tests for categorical associations (small counts), repeated within publisher so differences in publishers' label vocabularies can't create an effect; Kruskal–Wallis and Mann–Whitney U with Holm correction; Wilson and cluster-bootstrap (by video) confidence intervals; effect sizes (Cramér's V, ε², rank-biserial r) reported before p-values.
- **Claim types:** keyword rules on the URL slug and claim text, audited on 40 claims (κ = 0.96).
- **Sentiment:** four models compared against hand labels: a majority-class baseline, VADER, a TF-IDF + Logistic Regression model (60 configurations tuned with video-grouped cross-validation), and the pretrained RoBERTa model `cardiffnlp/twitter-roberta-base-sentiment-latest`, which agreed best with humans.

## 7. Results

| Figure | File |
|---|---|
| Comment volume and fact-check dates over time | `reports/figures/eda_volume_timeline.png` |
| H1 verdicts by event | `reports/figures/h1_verdicts_by_event.png` |
| H2 claim types by event | `reports/figures/h2_claim_types_by_event.png` |
| H3 sentiment by event | `reports/figures/h3_sentiment_by_event.png` |
| H4 before vs after fact-checks | `reports/figures/h4_before_after.png` |
| H5 Wikipedia attention and fact-check timing | `reports/figures/wikipedia_attention.png` |
| Model confusion matrices; F1 by event | `reports/figures/model_confusion_matrices.png`, `model_f1_by_event.png` |

Full tables: `reports/factcheck_h1_h2_h5.md`, `data/processed/youtube/public/h3_results.md`, `reports/h4_results.md`, `reports/wikipedia_attention_h5.md`, `reports/model_comparison.md`.

## 8. Limitations

Fact-checkers examine only a subset of claims, so the data describe fact-checked misinformation, not all misinformation. Sentiment covers English-language commenters on searched YouTube videos only (about a quarter to a third of comments); Hindi and Hinglish are not scored. The SIR event has few in-window fact-checks (n = 5). Training labels for the supervised model come partly from an LLM annotator, validated against human labels. All results are observational associations.

## 9. Ethics and data use

Only public data permitted by each platform's API terms were collected. Comment text and author information are kept out of the repository; the repository shares IDs and derived fields. Claims are categorised by type, not by the political side they favour, and the study makes no judgement of political actors.

## 10. Key references

- Hutto & Gilbert (2014), VADER, ICWSM.
- Loureiro et al. (2022), TimeLMs (RoBERTa sentiment model), ACL Demos.
- Akbar et al. (2020), Misinformation as a window into prejudice: COVID-19 and the information environment in India, PACM HCI (CSCW).
- Garimella & Eckles (2020), Images and misinformation in political groups: evidence from WhatsApp in India, HKS Misinformation Review.
- Gilardi, Alizadeh & Kubli (2023), ChatGPT outperforms crowd workers for text-annotation tasks, PNAS.

Full list in the project report.
