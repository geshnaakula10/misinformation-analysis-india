
# Sentiment Model Comparison Report

## 1. Introduction

This analysis compares sentiment predictions generated
by VADER and the existing sentiment model across three
Indian events.

## 2. Dataset Details

- Total comments analysed: 6000
- Number of events: 3
- Sentiment categories: Positive, Negative and Neutral

## 3. Overall Model Agreement

Overall agreement: 49.18%

## 4. Classification Report

              precision    recall  f1-score   support

    negative       0.45      0.80      0.57      2150
     neutral       0.37      0.25      0.30      1268
    positive       0.69      0.36      0.47      2582

    accuracy                           0.49      6000
   macro avg       0.50      0.47      0.45      6000
weighted avg       0.54      0.49      0.47      6000


## 5. Event-wise Agreement

      Event  Total Comments  Positive  Negative  Neutral  Agreement (%)
   neet_cjp            2000       848       750      402          48.95
    sindoor            2000       916       779      305          51.40
sir_13crore            2000       818       621      561          47.20

## 6. Observations

1. The two sentiment models show approximately
   49.18% agreement overall.

2. Sindoor has the highest agreement among the
   three events.

3. Sir_13crore has the lowest agreement.

4. The models show differences in how they classify
   positive, negative and neutral comments.

5. Negative sentiment has the highest recall in
   the overall classification report.

## 7. Limitations

- The comparison uses model-generated sentiment labels.
- Human-validated CSV files were unavailable.
- Therefore, agreement should not be interpreted
  as actual accuracy against human annotations.

## 8. Conclusion

The analysis demonstrates differences between VADER
and the existing sentiment model across three events.
The results highlight the importance of comparing
sentiment classification methods when analysing
public reactions to major events.
