# H4: sentiment and engagement before vs after fact-check publication

Difference = after minus before, with a cluster-bootstrap 95% CI (videos resampled, 2000 draws). r = rank-biserial correlation from Mann-Whitney U (positive: 'after' comments score higher). Sentiment is the VADER compound score on the English sample; likes and replies are log(1+count).

## Reference dates (first de-duplicated fact-check on or after event onset)
| event | fact-checks in range | first fact-check | first comment | last comment | sample comments |
|---|---|---|---|---|---|
| E1_CJP | 47 | 2026-05-14 | 2026-05-06 | 2026-09-10 | 2000 |
| E2_SIR | 5 | 2026-09-30 | 2026-09-02 | 2026-11-27 | 2000 |
| E3_SINDOOR | 63 | 2025-05-07 | 2025-05-07 | 2025-06-13 | 2000 |

## Primary: split at the first fact-check
| event | outcome | split | n before | n after | difference [95% CI] | r | p | p (Holm, 3 events) |
|---|---|---|---|---|---|---|---|---|
| E1_CJP | VADER compound | first fact-check | 54 | 1946 | -0.118 [-0.178, +0.095] | -0.14 | 0.071 | 0.093 |
| E2_SIR | VADER compound | first fact-check | 716 | 1284 | +0.050 [-0.040, +0.141] | +0.05 | 0.046 | 0.093 |
| E3_SINDOOR | VADER compound | first fact-check | 0 | 2000 | not tested (n < 30) |  |  |  |
| E1_CJP | share negative | first fact-check | 54 | 1946 | +0.081 [+0.043, +0.121] | +0.08 | 0.226 | 0.336 |
| E2_SIR | share negative | first fact-check | 716 | 1284 | -0.030 [-0.103, +0.037] | -0.03 | 0.168 | 0.336 |
| E3_SINDOOR | share negative | first fact-check | 0 | 2000 | not tested (n < 30) |  |  |  |
| E1_CJP | log likes | first fact-check | 54 | 1946 | -0.360 [-1.076, -0.230] | -0.18 | <0.001 | <0.001 |
| E2_SIR | log likes | first fact-check | 716 | 1284 | -0.194 [-0.434, +0.016] | -0.10 | <0.001 | <0.001 |
| E3_SINDOOR | log likes | first fact-check | 0 | 2000 | not tested (n < 30) |  |  |  |
| E1_CJP | log replies | first fact-check | 54 | 1946 | -0.121 [-0.175, -0.107] | -0.06 | 0.015 | 0.029 |
| E2_SIR | log replies | first fact-check | 716 | 1284 | -0.029 [-0.111, +0.045] | -0.01 | 0.427 | 0.427 |
| E3_SINDOOR | log replies | first fact-check | 0 | 2000 | not tested (n < 30) |  |  |  |

## Local: comments within 3 days of their nearest fact-check (day 0 excluded)
| event | outcome | split | n before | n after | difference [95% CI] | r | p | p (Holm, 3 events) |
|---|---|---|---|---|---|---|---|---|
| E1_CJP | VADER compound | +/-3 d | 250 | 336 | +0.027 [-0.100, +0.164] | +0.03 | 0.482 | 0.963 |
| E2_SIR | VADER compound | +/-3 d | 352 | 373 | -0.092 [-0.218, +0.045] | -0.10 | 0.018 | 0.054 |
| E3_SINDOOR | VADER compound | +/-3 d | 67 | 254 | +0.012 [-0.170, +0.124] | +0.01 | 0.909 | 0.963 |
| E1_CJP | share negative | +/-3 d | 250 | 336 | -0.063 [-0.209, +0.069] | -0.06 | 0.122 | 0.366 |
| E2_SIR | share negative | +/-3 d | 352 | 373 | +0.040 [-0.056, +0.128] | +0.04 | 0.236 | 0.472 |
| E3_SINDOOR | share negative | +/-3 d | 67 | 254 | +0.011 [-0.100, +0.149] | +0.01 | 0.870 | 0.870 |
| E1_CJP | log likes | +/-3 d | 250 | 336 | -0.009 [-0.196, +0.189] | +0.01 | 0.854 | 1.000 |
| E2_SIR | log likes | +/-3 d | 352 | 373 | -0.013 [-0.214, +0.186] | +0.00 | 0.899 | 1.000 |
| E3_SINDOOR | log likes | +/-3 d | 67 | 254 | +0.239 [-0.121, +0.459] | +0.18 | 0.005 | 0.014 |
| E1_CJP | log replies | +/-3 d | 250 | 336 | +0.001 [-0.061, +0.050] | +0.00 | 0.969 | 0.969 |
| E2_SIR | log replies | +/-3 d | 352 | 373 | +0.032 [-0.034, +0.118] | +0.01 | 0.440 | 0.879 |
| E3_SINDOOR | log replies | +/-3 d | 67 | 254 | +0.112 [-0.158, +0.261] | +0.10 | 0.043 | 0.129 |

Comments near several fact-checks are counted once (nearest one). The test treats comments as independent; the bootstrap CI is the safer guide to uncertainty.

## Placebo: same comparison with the split date moved (VADER compound, difference after - before)
| event | actual split | -28 d | -14 d | -7 d | +7 d | +14 d | +28 d |
|---|---|---|---|---|---|---|---|
| E1_CJP | -0.118 | n/a | n/a | n/a | -0.020 | -0.046 | -0.060 |
| E2_SIR | +0.050 | n/a | +0.152 | +0.151 | -0.007 | +0.068 | +0.136 |
| E3_SINDOOR | n/a | n/a | n/a | n/a | -0.056 | -0.008 | n/a |

If the actual split's difference is no bigger than the shifted ones, the before/after gap reflects ordinary drift over time and not anything about the fact-check.

## Engagement on all in-window comments (any language; larger n)
| event | outcome | split | n before | n after | difference [95% CI] | r | p | p (Holm, 3 events) |
|---|---|---|---|---|---|---|---|---|
| E1_CJP | log likes | first fact-check | 3885 | 143263 | -0.193 [-1.419, -0.155] | -0.14 | <0.001 | <0.001 |
| E2_SIR | log likes | first fact-check | 11256 | 11858 | -0.012 [-0.214, +0.091] | -0.03 | <0.001 | <0.001 |
| E3_SINDOOR | log likes | first fact-check | 0 | 182471 | not tested (n < 30) |  |  |  |
| E1_CJP | log replies | first fact-check | 3885 | 143263 | -0.035 [-0.237, -0.019] | -0.03 | <0.001 | <0.001 |
| E2_SIR | log replies | first fact-check | 11256 | 11858 | +0.004 [-0.039, +0.034] | +0.01 | 0.006 | 0.006 |
| E3_SINDOOR | log replies | first fact-check | 0 | 182471 | not tested (n < 30) |  |  |  |

## How to read this
- Report the primary table first, then say whether the local and placebo results agree with it.
- A significant p with a CI close to zero and |r| < 0.1 is a tiny effect: with thousands of comments almost anything is significant.
- Where a side has fewer than 30 comments (typically 'before' for Sindoor, whose first fact-check came within days of the event), the primary test could not be run; say so rather than reporting a result.
- Likes accumulate with age, so 'after' comments (newer) have had less time to collect likes. A fall in likes after a fact-check is partly mechanical. Replies and sentiment are less affected.
- Fact-checks are not randomly timed and comments are not tied to the specific claim being debunked. This is an association between timing and discussion, not evidence that fact-checks changed how people talk.
- VADER is weakly validated and its bias differs by event (see the validation results), so compare before and after within an event, as H4 does, and not across events.