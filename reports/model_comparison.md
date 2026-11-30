# Sentiment model comparison

Labels: 95 human-labelled and 523 AI-labelled English comments (135 videos). AI annotator vs humans: kappa = 0.78.

## Evaluation A: against human labels (n = 95); LR trained on 428 AI-labelled comments

| model           |   macro-F1 | 95% CI       |   accuracy |   kappa |   F1 negative |   F1 neutral |   F1 positive |
|:----------------|-----------:|:-------------|-----------:|--------:|--------------:|-------------:|--------------:|
| VADER           |      0.524 | [0.41, 0.62] |      0.547 |   0.301 |         0.636 |        0.435 |         0.5   |
| TF-IDF + LogReg |      0.496 | [0.38, 0.60] |      0.579 |   0.275 |         0.695 |        0.263 |         0.529 |
| Majority class  |      0.211 | [0.18, 0.24] |      0.463 |   0     |         0.633 |        0     |         0     |

Difference from VADER (paired bootstrap):

| model           |   macro-F1 minus VADER | 95% CI           |   share of resamples better |
|:----------------|-----------------------:|:-----------------|----------------------------:|
| Majority class  |                 -0.308 | [-0.415, -0.197] |                       0     |
| TF-IDF + LogReg |                 -0.028 | [-0.149, +0.100] |                       0.321 |

## Evaluation B: against AI labels (n = 523), LR out-of-fold, 5-fold CV grouped by video

| model           |   macro-F1 | 95% CI       |   accuracy |   kappa |   F1 negative |   F1 neutral |   F1 positive |
|:----------------|-----------:|:-------------|-----------:|--------:|--------------:|-------------:|--------------:|
| TF-IDF + LogReg |      0.562 | [0.51, 0.61] |      0.696 |   0.392 |         0.795 |        0.256 |         0.634 |
| VADER           |      0.531 | [0.49, 0.58] |      0.574 |   0.333 |         0.656 |        0.381 |         0.555 |
| Majority class  |      0.253 | [0.24, 0.26] |      0.612 |   0     |         0.759 |        0     |         0     |

### Macro-F1 by event (Evaluation B)

| model           |   CJP / NEET |   SIR |   Sindoor |
|:----------------|-------------:|------:|----------:|
| Majority class  |         0.27 |  0.24 |      0.25 |
| TF-IDF + LogReg |         0.65 |  0.51 |      0.52 |
| VADER           |         0.53 |  0.52 |      0.53 |

## H3 under each scorer (6,000 comments)

|                 |    KW H |   KW p |   epsilon² |   chi² p |   Cramér's V |
|:----------------|--------:|-------:|-----------:|---------:|-------------:|
| VADER           |  3.8754 | 0.144  |     0.0003 |   0      |       0.0934 |
| TF-IDF + LogReg | 14.4312 | 0.0007 |     0.0021 |   0.0007 |       0.0402 |
