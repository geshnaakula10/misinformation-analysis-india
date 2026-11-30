# Data dictionary

Every dataset in the project, what one row means, and what each column holds. Files marked **private** contain comment text or raw platform data; they are git-ignored and are not in the public repository (YouTube's terms and commenters' privacy). Everything needed to reproduce the analysis from IDs is public.

## Shared keys

| Key | Meaning | Values |
|---|---|---|
| `event_id` (fact-checks, Wikipedia) | Event the record belongs to | `E1_CJP` (CJP / NEET-UG 2026 paper-leak protests), `E2_SIR` (Special Intensive Revision, "13 crore voters" claim), `E3_SINDOOR` (Operation Sindoor, May 2025) |
| `event_id` (YouTube) | Same events, YouTube naming | `neet_cjp`, `sir_13crore`, `sindoor` |
| `comment_id`, `video_id`, `channel_id` | YouTube identifiers | As returned by the YouTube Data API v3 |
| `claim_id` | Fact-check record ID | `<event_id>_<4-digit number>`, e.g. `E1_CJP_0001` |

Event definitions, windows and search keywords: `config/events.yaml`.

| Event | YouTube comment window | Onset used for lags |
|---|---|---|
| E1_CJP | 3 May – 6 Sep 2026 | 3 May 2026 (alleged leak) |
| E2_SIR | 1 Sep – 29 Nov 2026 | 1 Sep 2026 (start of "13 crore" circulation) |
| E3_SINDOOR | 6 May – 1 Jun 2025 | 7 May 2025 (operation) |

---

## 1. YouTube

### `data/raw/youtube/videos.jsonl`, `comments.jsonl` (private, raw)
Append-only API output from `src/collection/youtube_collector.py`: one JSON object per video / comment, with the full API fields plus `event_id`, `matched_query` and `collected_at`. `collection_log.jsonl` records each request; `deep_done.jsonl` lists videos whose full comment history was pulled.

### `data/processed/youtube/public/videos_clean.csv`: one row per video (1,587)
| Column | Description |
|---|---|
| `video_id`, `url` | Video ID and link |
| `title`, `channel_id`, `channel_title` | Video title and channel |
| `default_language`, `default_audio_language` | Language metadata set by the uploader (often missing) |
| `duration`, `duration_s` | ISO 8601 duration and seconds |
| `is_short` | True if ≤ 60 s (YouTube Short) |
| `view_count`, `like_count`, `comment_count` | Counts at collection time |
| `event_id`, `matched_query` | Event and the search query that found the video |
| `video_published_at`, `collected_at` | Publication and collection timestamps (UTC) |
| `channel_type` | `news`, `commentary_creator`, `education`, `entertainment`, `fact_check`, `party_official`, `other` |
| `channel_type_source` | `manual` (from `data/reference/channel_types.csv`) or `rule` |

### `data/processed/youtube/public/comments_public.csv`: one row per comment (408,976), no text
| Column | Description |
|---|---|
| `comment_id`, `video_id`, `event_id` | Identifiers |
| `published_at` | Comment time (UTC) |
| `like_count`, `reply_count` | Engagement at collection time |
| `lag_days` | Days between video publication and the comment |
| `in_window` | True if posted within 14 days of its video (analysis window) |
| `is_short` | Comment is on a Short |
| `lang_label` | Heuristic language: `en`, `hinglish`, `hindi_script`, `other_latin`, `other_script`, `too_short`, `no_text`, `not_evaluated` (out of window) |
| `channel_id`, `channel_type`, `video_published_at` | From the video |
| `comment_order` | API ordering used (`time` or `relevance`) |
| `collected_at` | Collection timestamp |
| `in_sample` | True if in the balanced 2,000-per-event English sample |

### `data/processed/youtube/private/comments_clean.csv` (private)
Same rows and columns as `comments_public.csv` plus `text`, `channel_title`, `video_title`. Produced by `src/processing/clean_youtube.py`.

### `data/processed/youtube/private/comments_sentiment.csv` (private) and `public/sentiment_public.csv`
The balanced analysis sample: 2,000 English, in-window, non-Short comments per event (6,000), spread across videos (seed 42). Columns as above plus:
| Column | Description |
|---|---|
| `vader_compound` | VADER compound score, −1 (most negative) to +1, after replacing URLs and @-mentions |
| `vader_label` | `positive` (≥ 0.05), `negative` (≤ −0.05), else `neutral` |

The public copy drops `text`, `channel_title` and `video_title`.

### `data/processed/youtube/public/sentiment_models_public.csv`: one row per sampled comment (6,000)
Written by `notebooks/sentiment_model_comparison.ipynb`.
| Column | Description |
|---|---|
| `comment_id`, `event_id` | Identifiers |
| `vader_compound`, `vader_label` | As above |
| `best_label` | Label from the best non-VADER model in the comparison (currently tuned TF-IDF + Logistic Regression; RoBERTa if installed and better) |
| `best_score` | P(positive) − P(negative) from that model, −1 to +1 |

### Hand and AI labels (private)
| File | Rows | Columns |
|---|---|---|
| `validation_sheet.csv` | 100 comments (96 English) labelled by the team | `comment_id`, `event_id`, `text`, `is_english` (`ENG` / `Not ENG`), `manual_sentiment` (`Positive` / `Neutral` / `Negative`), `notes` |
| `validation_llm_labels.csv` | 541 comments labelled by an LLM annotator (Claude) with the same guide; includes the 100 above, labelled blind | `comment_id`, `event_id`, `is_english` (`y`/`n`), `llm_sentiment`, `annotator`, `label_guide` |
| `validation_round2_A.csv`, `_B.csv` | Optional extra human-labelling sheets (240 each, 40 shared) | Same as `validation_sheet.csv`; unused unless filled |

Labelling rule for all sheets: label the **tone** of the comment, not whether it agrees with the video.

### Results tables
`public/h3_descriptives.csv`, `public/h3_pairwise.csv` (H3), `public/data_quality_report.md`, `public/h3_results.md`.

---

## 2. Fact-checks

### `data/raw/factchecks/<event>/<lang>/…` and `data/raw/publisher_feeds/<publisher>/<run>/…` (raw)
Google Fact Check Tools API responses (by event and language) and publisher RSS/sitemap pulls (Alt News, BOOM, Factly, India Today, Newschecker, NewsMeter, The Quint, Vishvas News), as JSON.

### `data/interim/publisher_claimreviews.csv`: one row per candidate article (332)
| Column | Description |
|---|---|
| `publisher`, `event_id`, `url`, `page_title`, `page_date` | Candidate article |
| `claim_text`, `original_verdict`, `review_date`, `review_url` | From the article's ClaimReview markup, if any |
| `has_claimreview` | 1 if the page carried ClaimReview markup |
| `in_window`, `label_source`, `page_type`, `manual_verdict` | Screening fields |

`manual_coding.csv` holds the two-coder screening of pages without ClaimReview (`page_type_A/B`, `verdict_A/B`); `manual_disagreements.csv` lists disagreements.

### `data/clean/factcheck_dataset.csv`: one row per fact-checked claim (172)
| Column | Description |
|---|---|
| `claim_id`, `event_id` | Identifiers |
| `claim_text` | The claim as stated by the fact-checker (Hindi or English) |
| `publisher` | Fact-checking site domain (mostly `vishvasnews.com` 105, `altnews.in` 53) |
| `original_verdict` | Publisher's own rating, unchanged |
| `normalised_verdict` | `False`, `Misleading`, `Partly true`, `Unverified/Other` (Vishvas "Half true" → Partly true) |
| `verdict_binary` | `False`, `Not fully false`, `Other` |
| `label_src` | Where the verdict came from: `claimreview` (page markup, 154), `google_api` (12), `manual` (6) |
| `sources_seen` | Which collection route found the claim: `publisher_site`, `google_api`, or both |
| `review_date` | Fact-check publication date |
| `language` | `hi` (109) or `en` (63) |
| `url` | Fact-check article |
| `kw_match` | 1 if event keywords matched the text (0 for 26 records that use Devanagari spellings; kept because the URL slug names the event) |
| `near_dup_group`, `dup_group_size` | Group of near-identical claims (mostly the same claim in two languages). Analyses keep the earliest per group → 151 unique claims |

### `data/clean/factcheck_with_claim_types.csv`
Same as above plus `slug` (URL slug) and `claim_type`, assigned by keyword rules on slug + claim text in `src/analysis/factcheck_h1_h2_h5.py`: `media_out_of_context`, `ai_or_edited_media`, `fabricated_document_or_graphic`, `false_statement_or_quote`, `statistic_or_official_claim`, `scam_or_offer`, `event_rumour_or_other`.

### `data/clean/claim_type_audit.csv`: 40 claims hand-checked
`rule_type` vs `manual_type`; agreement 0.97, κ = 0.96.

---

## 3. Wikipedia attention

### `data/raw/wikipedia_pageviews.csv`: one row per article per day (924)
| Column | Description |
|---|---|
| `event_id`, `article` | Event and English-Wikipedia article title |
| `date` | Day (UTC) |
| `views` | Daily page views (all access, user agents only), Wikimedia Pageviews API |

### `data/processed/event_peaks_v2.csv`
Primary article per event, analysis window, peak day, peak views, median daily views and the peak/median ratio. (`event_peaks.csv` is an earlier 7-day-average version, superseded.)

---

## 4. Reference and logs

| File | Contents |
|---|---|
| `data/reference/channel_types.csv` | `channel_id`, `channel_title`, `channel_type` (hand-assigned), `needs_check` |
| `logs/collection_log.csv` | Fact Check API requests: `timestamp_utc`, `event_id`, `query`, `language`, `publisher`, `page`, `records_returned`, `raw_file`, `status` |
| `logs/collection_log_publishers.csv` | Publisher feed pulls: `timestamp_utc`, `publisher`, `stage`, `url`, `status`, `n_items`, `raw_file`, `note` |
| `logs/collection_log_news.csv` | GDELT attempts (source later dropped): `run_at`, `event_id`, `day`, `query`, `n_articles`, `capped`, `status` |

## Deviations from the proposal

- **GDELT news dataset dropped.** Daily GDELT pulls returned sparse, noisy and frequently empty results for these events (see `logs/collection_log_news.csv`), so news coverage is not analysed.
- **Reddit not collected.** It was optional in the proposal; YouTube is the only discussion source.
- **Wikipedia page views added** as an attention measure for H5, replacing news volume.
- **English only** for sentiment; Hindi and Hinglish comments are counted but not scored.
