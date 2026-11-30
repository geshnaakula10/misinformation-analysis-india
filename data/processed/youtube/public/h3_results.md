# H3: sentiment across events (VADER, English sample)

## Descriptives
| event | n_comments | n_videos | mean | median | % positive | % neutral | % negative |
|---|---|---|---|---|---|---|---|
| neet_cjp | 2000 | 46 | 0.055 | 0.0 | 42.4 | 20.1 | 37.5 |
| sir_13crore | 2000 | 44 | 0.091 | 0.0 | 40.9 | 28.1 | 31.0 |
| sindoor | 2000 | 45 | 0.068 | 0.0 | 45.8 | 15.2 | 39.0 |

## Omnibus tests (all comments in the sample)
- Kruskal-Wallis on compound score: H = 3.88, p = 0.144, epsilon-squared = 0.0006
- Chi-square on positive/neutral/negative shares: chi2(4) = 104.6, p = <0.001, Cramer's V = 0.093
- Rough scale for effect sizes: epsilon-squared < 0.01 negligible, 0.01-0.06 small, 0.06-0.14 medium; Cramer's V 0.1 small, 0.3 medium.

## Pairwise Mann-Whitney U (Holm-corrected)
| pair | mean diff | video-bootstrap 95% CI | rank-biserial r | U | p_raw | p_holm |
|---|---|---|---|---|---|---|
| neet_cjp vs sir_13crore | -0.036 | [-0.097, 0.024] | -0.037 | 1926240 | 0.042 | 0.127 |
| neet_cjp vs sindoor | -0.013 | [-0.084, 0.052] | -0.015 | 1969154 | 0.397 | 0.638 |
| sir_13crore vs sindoor | 0.022 | [-0.045, 0.091] | 0.018 | 2036225 | 0.319 | 0.638 |
Positive mean diff / r means the first event scores higher (more positive) than the second. A CI that includes 0 means the difference could be chance once videos are treated as the unit.

## Video-level check (per-video mean score, videos with >= 5 sampled comments)
- Videos per event: {'neet_cjp': 44, 'sir_13crore': 44, 'sindoor': 40}; median of video means: {'neet_cjp': 0.036, 'sir_13crore': 0.073, 'sindoor': 0.084}
- Kruskal-Wallis across events: H = 2.76, p = 0.251, epsilon-squared = 0.022
- This test treats each video as one observation, so it is the more conservative one.

## Sensitivity: does the result depend on who is commenting where?
| subset | n (neet/sir/sindoor) | H | p | epsilon2 | medians |
|---|---|---|---|---|---|
| all channels | 2000/2000/2000 | 3.88 | 0.144 | 0.0006 | 0.00/0.00/0.00 |
| news channels only | 817/1125/900 | 4.16 | 0.125 | 0.0015 | 0.00/0.00/0.00 |
| commentary creators only | 574/184/548 | 1.05 | 0.591 | 0.0008 | 0.00/0.00/0.00 |
| without party/official channels | 2000/1533/2000 | 3.55 | 0.170 | 0.0006 | 0.00/0.00/0.00 |

## Hand-label check (your labels, free of VADER's bias)
n = 96 English comments, about 32 per event.
| event | negative | neutral | positive |
|---|---|---|---|
| neet_cjp | 19 | 10 | 5 |
| sir_13crore | 13 | 8 | 10 |
| sindoor | 12 | 12 | 7 |

Permutation chi-square test: p = 0.366. With ~30 per event this has low power: a non-significant result here does not show there is no difference.
Shares (%): {'neet_cjp': {'negative': 56, 'neutral': 29, 'positive': 15}, 'sir_13crore': {'negative': 42, 'neutral': 26, 'positive': 32}, 'sindoor': {'negative': 39, 'neutral': 39, 'positive': 23}}

## How to read this
- VADER agreed with the hand labels only moderately (kappa 0.31) and its errors were not equal across events (it overcounted negativity for Sindoor, undercounted it for NEET). A difference between events can therefore come partly from the instrument. Compare the hand-label check with the main result.
- Sentiment here is tone, not stance, and covers English-language commenters only.
- The sample has the same number of comments per event by design, so comment counts say nothing about which event drew more discussion.
- All of this is association. It does not show that the events cause different sentiment.