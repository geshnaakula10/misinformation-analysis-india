# Wikipedia attention and fact-check timing

## Articles collected
| event | article | first day | last day | days | filled zero days | max views/day | usable |
|---|---|---|---|---|---|---|---|
| E1_CJP | Cockroach_Janta_Party | 2026-05-19 | 2026-11-28 | 194 | 0 | 502400 | yes |
| E1_CJP | Cockroach_Janta_Party_Delhi_Jantar_Mantar_protests | 2026-10-13 | 2026-11-28 | 47 | 30 | 3 | NO (too few views) |
| E1_CJP | NEET_2026_Paper_leak | 2026-05-12 | 2026-11-28 | 201 | 0 | 5296 | yes |
| E2_SIR | 2026_Indian_electoral_controversy | 2026-10-03 | 2026-11-28 | 57 | 0 | 3327 | yes |
| E2_SIR | Special_Intensive_Revision | 2025-10-26 | 2026-11-28 | 399 | 0 | 18960 | yes |
| E3_SINDOOR | Operation_Sindoor | 2025-05-06 | 2025-06-30 | 56 | 0 | 41461 | yes |

An article only has data from about the day it was created, so the first day shows when the page appeared, not when the event began. Wikipedia pages usually lag the event.

## Peaks (primary article per event)
| event | article | window | peak day | peak views | median day in window | peak / median |
|---|---|---|---|---|---|---|
| E1_CJP | Cockroach_Janta_Party | 2026-05-03 to 2026-11-28 | 2026-05-21 | 502400 | 3350 | 150.0 |
| E2_SIR | Special_Intensive_Revision | 2026-09-01 to 2026-11-28 | 2026-10-11 | 18626 | 1618 | 11.5 |
| E3_SINDOOR | Operation_Sindoor | 2025-05-06 to 2025-06-30 | 2025-05-07 | 41461 | 440 | 94.2 |

## Attention bursts (raw daily views >= 15% of the event's peak day, at least 10 days apart)
| event | burst day | views | % of event peak | x median |
|---|---|---|---|---|
| E1_CJP | 2026-05-21 | 502400 | 100% | 150.0 |
| E1_CJP | 2026-06-06 | 95252 | 19% | 28.4 |
| E1_CJP | 2026-07-25 | 180149 | 36% | 53.8 |
| E2_SIR | 2026-09-24 | 4188 | 22% | 2.6 |
| E2_SIR | 2026-10-11 | 18626 | 100% | 11.5 |
| E3_SINDOOR | 2025-05-07 | 41461 | 100% | 94.2 |

CJP has several bursts, so 'the peak' depends on which one you call the event. SIR's page is also busy outside the 13-crore episode (it covers the whole revision), so compare its burst dates with the news before using one as the claim's peak.

## Fact-check timing

De-duplicated fact-checks inside each event window: {'E1_CJP': 64, 'E2_SIR': 5, 'E3_SINDOOR': 63}. Excluded for falling outside the window (mostly SIR's earlier phase): {'E1_CJP': 0, 'E2_SIR': 19, 'E3_SINDOOR': 0}.

Lag = fact-check date minus reference date (negative = published before it).
| event | reference | date | n | median lag (days) | IQR | % within +/-7 days | % before reference |
|---|---|---|---|---|---|---|---|
| E1_CJP | onset (3 May leak) | 2026-05-03 | 64 | 85.0 | 78 to 150 | 0% | 0% |
| E1_CJP | 20 Jul march | 2026-07-20 | 64 | 7.0 | 0 to 72 | 38% | 23% |
| E1_CJP | Wikipedia peak day | 2026-05-21 | 64 | 67.0 | 60 to 132 | 9% | 5% |
| E2_SIR | onset (1 Sep window) | 2026-09-01 | 5 | 51.0 | 35 to 64 | 0% | 0% |
| E2_SIR | Wikipedia peak day | 2026-10-11 | 5 | 11.0 | -5 to 24 | 20% | 40% |
| E3_SINDOOR | onset (7 May) | 2025-05-07 | 63 | 5.0 | 1 to 8 | 73% | 0% |
| E3_SINDOOR | Wikipedia peak day | 2025-05-07 | 63 | 5.0 | 1 to 8 | 73% | 0% |

**Reference = onset:** Kruskal-Wallis H = 97.0, p = <0.001, epsilon-squared = 0.74
| pair | rank-biserial r | p_raw | p_holm |
|---|---|---|---|
| E1_CJP vs E2_SIR | 0.74 | 0.006 | 0.006 |
| E1_CJP vs E3_SINDOOR | 0.98 | <0.001 | <0.001 |
| E2_SIR vs E3_SINDOOR | 1.0 | <0.001 | <0.001 |

**Reference = Wikipedia peak day:** Kruskal-Wallis H = 69.9, p = <0.001, epsilon-squared = 0.53
| pair | rank-biserial r | p_raw | p_holm |
|---|---|---|---|
| E1_CJP vs E2_SIR | 0.85 | 0.002 | 0.003 |
| E1_CJP vs E3_SINDOOR | 0.84 | <0.001 | <0.001 |
| E2_SIR vs E3_SINDOOR | 0.13 | 0.637 | 0.637 |

## Lag since the most recent attention burst
For each fact-check: days since the latest Wikipedia burst on or before its publication date. This needs no single 'peak', so it suits events with several bursts. Fact-checks published before the first burst have no preceding burst and are counted separately. A burst is a raw daily maximum at least 10 days from another one and at least X% of the event's peak day. The cut-off matters, so it is shown at 15% and at 5%.

**Burst cut-off: 15% of the event's peak day**
| event | bursts used | n with a preceding burst | published before first burst | median days since burst | IQR | % within 7 days | % within 14 days |
|---|---|---|---|---|---|---|---|
| E1_CJP | 2026-05-21, 2026-06-06, 2026-07-25 | 61 | 3 | 40.0 | 6 to 75 | 30% | 34% |
| E2_SIR | 2026-09-24, 2026-10-11 | 5 | 0 | 12.0 | 11 to 24 | 20% | 60% |
| E3_SINDOOR | 2025-05-07 | 63 | 0 | 5.0 | 1 to 8 | 73% | 87% |

Kruskal-Wallis: H = 38.2, p = <0.001, epsilon-squared = 0.30
| pair | rank-biserial r | p_raw | p_holm |
|---|---|---|---|
| E1_CJP vs E2_SIR | 0.3 | 0.264 | 0.264 |
| E1_CJP vs E3_SINDOOR | 0.62 | <0.001 | <0.001 |
| E2_SIR vs E3_SINDOOR | 0.72 | 0.008 | 0.016 |

**Burst cut-off: 5% of the event's peak day**
| event | bursts used | n with a preceding burst | published before first burst | median days since burst | IQR | % within 7 days | % within 14 days |
|---|---|---|---|---|---|---|---|
| E1_CJP | 2026-05-21, 2026-06-06, 2026-07-25, 2026-10-10 | 61 | 3 | 11.0 | 3 to 44 | 43% | 54% |
| E2_SIR | 2026-09-11, 2026-09-24, 2026-10-11, 2026-10-23, 2026-11-03 | 5 | 0 | 6.0 | 3 to 11 | 60% | 100% |
| E3_SINDOOR | 2025-05-07 | 63 | 0 | 5.0 | 1 to 8 | 73% | 87% |

Kruskal-Wallis: H = 19.9, p = <0.001, epsilon-squared = 0.16
| pair | rank-biserial r | p_raw | p_holm |
|---|---|---|---|
| E1_CJP vs E2_SIR | 0.32 | 0.234 | 0.468 |
| E1_CJP vs E3_SINDOOR | 0.46 | <0.001 | <0.001 |
| E2_SIR vs E3_SINDOOR | 0.2 | 0.457 | 0.468 |

SIR has very few in-window records, so any comparison involving SIR is fragile. If the result changes between the two cut-offs, the burst definition (not the events) is driving it.

## Was attention high when fact-checks appeared?
| event | n with page data | of | median attention on publication day (% of peak day) | % published on days above the window median |
|---|---|---|---|---|
| E1_CJP | 62 | 64 | 3% | 92% |
| E2_SIR | 5 | 5 | 12% | 60% |
| E3_SINDOOR | 63 | 63 | 19% | 100% |

A low percentage means fact-checks mostly appeared after attention had faded. That describes fact-checker timing, not how far a claim had spread.

## How to read this
- The lag depends on the reference date you pick. Report the onset-based and peak-based versions together, and for CJP also the 20 July march, instead of choosing the one that looks best.
- Wikipedia views measure public attention (English edition, all readers worldwide), not news coverage or misinformation.
- Sindoor's attention and fact-checks both fall within days; CJP and SIR are drawn out over months, so the lag differences largely reflect event structure.
- SIR has few fact-checks inside the window, so treat its numbers as descriptive.