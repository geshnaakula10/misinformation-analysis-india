# Sentiment model comparison

Labels: 95 human-labelled and 523 AI-labelled English comments (135 videos). AI annotator vs humans: kappa = 0.78.

## Experiment: feature ablation and model selection (5-fold CV grouped by video, AI-labelled pool)

| features            |   Complement NB |   Linear SVM |   Logistic Regression |
|:--------------------|----------------:|-------------:|----------------------:|
| word 1-gram         |           0.548 |        0.563 |                 0.58  |
| word 1-2-gram       |           0.554 |        0.546 |                 0.58  |
| char 2-5-gram       |           0.588 |        0.552 |                 0.598 |
| word 1-2 + char 2-5 |           0.566 |        0.56  |                 0.595 |

Selected: Logistic Regression, char 2-5-gram, C = 0.5.

## Evaluation A: against human labels (n = 95); LR trained on 428 AI-labelled comments

| model                   |   macro-F1 | 95% CI       |   accuracy |   kappa |   F1 negative |   F1 neutral |   F1 positive |
|:------------------------|-----------:|:-------------|-----------:|--------:|--------------:|-------------:|--------------:|
| RoBERTa                 |      0.72  | [0.62, 0.81] |      0.726 |   0.562 |         0.783 |        0.635 |         0.743 |
| VADER                   |      0.524 | [0.41, 0.62] |      0.547 |   0.301 |         0.636 |        0.435 |         0.5   |
| TF-IDF + LogReg (tuned) |      0.508 | [0.39, 0.61] |      0.579 |   0.291 |         0.696 |        0.3   |         0.526 |
| Majority class          |      0.211 | [0.18, 0.24] |      0.463 |   0     |         0.633 |        0     |         0     |

Difference from VADER (paired bootstrap):

| model                   |   macro-F1 minus VADER | 95% CI           |   share of resamples better |
|:------------------------|-----------------------:|:-----------------|----------------------------:|
| Majority class          |                 -0.308 | [-0.415, -0.197] |                       0     |
| TF-IDF + LogReg (tuned) |                 -0.016 | [-0.155, +0.121] |                       0.405 |
| RoBERTa                 |                  0.198 | [+0.069, +0.316] |                       0.999 |

## Evaluation B: against AI labels (n = 523), LR out-of-fold, 5-fold CV grouped by video

| model                   |   macro-F1 | 95% CI       |   accuracy |   kappa |   F1 negative |   F1 neutral |   F1 positive |
|:------------------------|-----------:|:-------------|-----------:|--------:|--------------:|-------------:|--------------:|
| RoBERTa                 |      0.731 | [0.69, 0.77] |      0.753 |   0.596 |         0.811 |        0.52  |         0.861 |
| TF-IDF + LogReg (tuned) |      0.629 | [0.58, 0.67] |      0.721 |   0.469 |         0.805 |        0.403 |         0.678 |
| VADER                   |      0.531 | [0.49, 0.58] |      0.574 |   0.333 |         0.656 |        0.381 |         0.555 |
| Majority class          |      0.253 | [0.24, 0.26] |      0.612 |   0     |         0.759 |        0     |         0     |

### Macro-F1 by event (Evaluation B)

| model                   |   CJP / NEET |   SIR |   Sindoor |
|:------------------------|-------------:|------:|----------:|
| Majority class          |         0.27 |  0.24 |      0.25 |
| RoBERTa                 |         0.75 |  0.72 |      0.72 |
| TF-IDF + LogReg (tuned) |         0.66 |  0.63 |      0.57 |
| VADER                   |         0.53 |  0.52 |      0.53 |

## H3 under each scorer (6,000 comments)

|         |    KW H |   KW p |   epsilon² |   chi² p |   Cramér's V |
|:--------|--------:|-------:|-----------:|---------:|-------------:|
| VADER   |  3.8754 | 0.144  |     0.0003 |        0 |       0.0934 |
| RoBERTa | 19.6643 | 0.0001 |     0.0029 |        0 |       0.0484 |
