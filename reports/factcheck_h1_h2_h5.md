# Fact-check analysis: H1 (verdicts), H2 (claim types), H5 (lag)

## Data used
| event_id | records | after de-duplication |
|---|---|---|
| E1_CJP | 71 | 64 |
| E2_SIR | 28 | 24 |
| E3_SINDOOR | 73 | 63 |

Near-duplicate groups count once (earliest review date kept). All 26 records with kw_match = 0 are kept: their URL slugs mention the event (the matcher missed Devanagari spellings such as सीजेपी).

## H1: do verdicts differ across events?

Normalised verdicts (de-duplicated):
| event_id | False | Misleading | Partly true |
|---|---|---|---|
| E1_CJP | 53 | 0 | 11 |
| E2_SIR | 19 | 2 | 3 |
| E3_SINDOOR | 56 | 2 | 5 |

Share rated False (Wilson 95% CI):
| event | n | % False | 95% CI |
|---|---|---|---|
| E1_CJP | 64 | 82.8 | [72, 90] |
| E2_SIR | 24 | 79.2 | [60, 91] |
| E3_SINDOOR | 63 | 88.9 | [79, 95] |

Verdict by publisher (publishers with >= 10 records). Note which labels each publisher uses:
| publisher | event_id | False | Misleading | Partly true |
|---|---|---|---|---|
| vishvasnews.com | E1_CJP | 36 | 0 | 11 |
| vishvasnews.com | E2_SIR | 8 | 0 | 3 |
| vishvasnews.com | E3_SINDOOR | 24 | 0 | 5 |
| altnews.in | E1_CJP | 16 | 0 | 0 |
| altnews.in | E2_SIR | 9 | 2 | 0 |
| altnews.in | E3_SINDOOR | 24 | 1 | 0 |

Only Vishvas News uses a 'Half true' label (mapped to 'Partly true'), while 'Misleading' comes almost entirely from Alt News. A raw 4-category comparison therefore partly compares publishers' label vocabularies, which is why the publisher-adjusted tests below matter.

Permutation tests (20,000 shuffles). 'Within-publisher' shuffles event labels only inside each publisher:
| outcome | unadjusted p | Cramer's V | within-publisher p (Alt News + Vishvas) | n in adjusted |
|---|---|---|---|---|
| 4 categories | 0.120 | 0.153 | 0.128 | 139 |
| False vs not false | 0.464 | 0.103 | 0.463 | 139 |

Pairwise Fisher's exact (False vs not false), Holm-corrected:
| pair | p_raw | p_holm |
|---|---|---|
| E1_CJP vs E2_SIR | 0.759 | 0.897 |
| E1_CJP vs E3_SINDOOR | 0.446 | 0.897 |
| E2_SIR vs E3_SINDOOR | 0.299 | 0.897 |

Vishvas News only (single publisher, no mixing of label sets): permutation p = 0.760
| event_id | False | Partly true |
|---|---|---|
| E1_CJP | 36 | 11 |
| E2_SIR | 8 | 3 |
| E3_SINDOOR | 24 | 5 |

**How to read H1:** report the primary test you chose in advance (the 4-category test), then the within-publisher and collapsed versions. If the unadjusted test is significant but the within-publisher one is not, the difference reflects publisher labelling, not the events.

## H2: do claim types differ across events?

Claim types before merging rare ones (counts), rule-based:
| event_id | ai_or_edited_media | event_rumour_or_other | fabricated_document_or_graphic | false_statement_or_quote | media_out_of_context | scam_or_offer | statistic_or_official_claim |
|---|---|---|---|---|---|---|---|
| E1_CJP | 4 | 11 | 1 | 1 | 47 | 0 | 0 |
| E2_SIR | 5 | 3 | 0 | 1 | 13 | 0 | 2 |
| E3_SINDOOR | 6 | 6 | 3 | 1 | 46 | 1 | 0 |

Claim types by event after merging (counts):
| event_id | ai_or_edited_media | event_rumour_or_other | media_out_of_context | other_claim_types | statistic_or_official_claim |
|---|---|---|---|---|---|
| E1_CJP | 4 | 11 | 47 | 2 | 0 |
| E2_SIR | 5 | 3 | 13 | 1 | 2 |
| E3_SINDOOR | 6 | 6 | 46 | 5 | 0 |

Row percentages:
| event_id | ai_or_edited_media | event_rumour_or_other | media_out_of_context | other_claim_types | statistic_or_official_claim |
|---|---|---|---|---|---|
| E1_CJP | 6 | 17 | 73 | 3 | 0 |
| E2_SIR | 21 | 12 | 54 | 4 | 8 |
| E3_SINDOOR | 10 | 10 | 73 | 8 | 0 |

Merged into 'other_claim_types' (too few records each): ['fabricated_document_or_graphic', 'false_statement_or_quote', 'scam_or_offer']. 'statistic_or_official_claim' is kept separate because the proposal names disputed statistics as a pre-specified type. It is defined by numeric/data cues (crore, lakh, %, data, figures), not by topic words, so it is not built into the SIR topic.

Permutation test: p = 0.016, Cramer's V = 0.246. Within-publisher (Alt News + Vishvas, n = 139): p = 0.020.

Adjusted standardised residuals (beyond about +/-2 marks a cell that drives the result):
| event_id | ai_or_edited_media | event_rumour_or_other | media_out_of_context | other_claim_types | statistic_or_official_claim |
|---|---|---|---|---|---|
| E1_CJP | -1.3 | 1.23 | 0.75 | -1.02 | -1.22 |
| E2_SIR | 1.95 | -0.12 | -1.87 | -0.27 | 3.27 |
| E3_SINDOOR | -0.14 | -1.14 | 0.64 | 1.22 | -1.2 |

Rule-based labels vs your labels on 40 audited claims: agreement 0.97, kappa 0.96.
| your label \ rule | ai_or_edited_media | event_rumour_or_other | fabricated_document_or_graphic | false_statement_or_quote | media_out_of_context | scam_or_offer | statistic_or_official_claim |
|---|---|---|---|---|---|---|---|
| ai_or_edited_media | 3 | 0 | 0 | 0 | 0 | 0 | 0 |
| event_rumour_or_other | 0 | 8 | 0 | 1 | 0 | 0 | 0 |
| fabricated_document_or_graphic | 0 | 0 | 2 | 0 | 0 | 0 | 0 |
| false_statement_or_quote | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| media_out_of_context | 0 | 0 | 0 | 0 | 23 | 0 | 0 |
| scam_or_offer | 0 | 0 | 0 | 0 | 0 | 1 | 0 |
| statistic_or_official_claim | 0 | 0 | 0 | 0 | 0 | 0 | 2 |

## H5: lag between the event and fact-check publication

SIR: only 5 of 24 de-duplicated fact-checks are dated on or after the 2026-09-01 onset used for the 13-crore window; the rest cover the earlier SIR phase (from mid-2025) and are excluded from H5 (they are kept in H1 and H2). With only 5 records, treat SIR in H5 as descriptive.

YouTube comment-volume peak per event (3-day window, comments within 14 days of their video): E1_CJP: 2026-07-24, E2_SIR: 2026-09-24, E3_SINDOOR: 2025-05-08
NEET has two bursts (June and the 20 July march); one peak is a simplification, so also look at lag from onset.

Lag as days from event onset (negative = published before the reference date):
| event | n | median | IQR | share within 7 days |
|---|---|---|---|---|
| E1_CJP | 64 | 85.0 | 78 to 150 | 0% |
| E2_SIR | 5 | 51.0 | 35 to 64 | 0% |
| E3_SINDOOR | 63 | 5.0 | 1 to 8 | 73% |

Kruskal-Wallis across events: H = 96.97, p = <0.001, epsilon-squared = 0.740

| pair | rank-biserial r | p_raw | p_holm |
|---|---|---|---|
| E1_CJP vs E2_SIR | 0.74 | 0.006 | 0.006 |
| E1_CJP vs E3_SINDOOR | 0.98 | <0.001 | <0.001 |
| E2_SIR vs E3_SINDOOR | 1.0 | <0.001 | <0.001 |

Lag as days from YouTube peak (negative = published before the reference date):
| event | n | median | IQR | share within 7 days |
|---|---|---|---|---|
| E1_CJP | 64 | 3.0 | -4 to 68 | 22% |
| E2_SIR | 5 | 28.0 | 12 to 41 | 20% |
| E3_SINDOOR | 63 | 4.0 | 0 to 7 | 62% |

Kruskal-Wallis across events: H = 5.12, p = 0.077, epsilon-squared = 0.039

| pair | rank-biserial r | p_raw | p_holm |
|---|---|---|---|
| E1_CJP vs E2_SIR | -0.37 | 0.172 | 0.344 |
| E1_CJP vs E3_SINDOOR | -0.04 | 0.671 | 0.671 |
| E2_SIR vs E3_SINDOOR | 0.82 | 0.002 | 0.007 |

**Caveats for H5:** fact-check dates depend on which claims fact-checkers chose to examine and on when they published, so a lag measures fact-checker behaviour, not how fast misinformation spread. The events also have different time structures (a single military operation of days against a protest movement over months), so compare lags cautiously.
