"""
Compare your hand labels with a sentiment scorer.

Run after you have filled in validation_sheet.csv:
    python src/analysis/check_validation.py                     # VADER
    python src/analysis/check_validation.py --scorer roberta    # RoBERTa (after sentiment_roberta.py)
    python src/analysis/check_validation.py --scorer both

In the sheet: is_english = y or n (eng / not eng also accepted); manual_sentiment = pos, neg or neu
(positive / negative / neutral also accepted).
Label the TONE of the comment (praise/thanks/enthusiasm = pos; anger/insult/criticism/disgust = neg;
factual, a question, or unclear = neu). Do not label whether you agree with it.
"""
import argparse
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
PRIVATE = ROOT / "data" / "processed" / "youtube" / "private"
MAP = {"pos": "positive", "positive": "positive", "+": "positive", "p": "positive",
       "neg": "negative", "negative": "negative", "-": "negative",
       "neu": "neutral", "neutral": "neutral", "0": "neutral"}
LANG = {"y": "y", "yes": "y", "eng": "y", "english": "y", "en": "y",
        "n": "n", "no": "n", "not eng": "n", "non-english": "n", "not english": "n", "non eng": "n"}
CLASSES = ["negative", "neutral", "positive"]


def evaluate(sheet, scores, scorer):
    col = f"{scorer}_label"
    if col not in scores.columns:
        print(f"\n[{scorer}] no '{col}' column in comments_sentiment.csv (run the scoring script first).")
        return
    d = sheet[sheet.is_english != "n"].dropna(subset=["manual"]).merge(
        scores[["comment_id", col]], on="comment_id", how="left").dropna(subset=[col])
    n = len(d)
    print(f"\n==================== {scorer.upper()} ====================")
    if n == 0:
        print("No labelled English rows yet.")
        return
    print(f"Comments used for sentiment agreement: {n}")
    print("Your label distribution:", d.manual.value_counts().to_dict())
    print(f"{scorer} label distribution:", d[col].value_counts().to_dict(), "\n")

    cm = pd.crosstab(d.manual, d[col]).reindex(index=CLASSES, columns=CLASSES, fill_value=0)
    print(f"Confusion matrix (rows = your label, columns = {scorer})")
    print(cm.to_string(), "\n")

    acc = np.trace(cm.values) / n
    rows = []
    for c in CLASSES:
        tp = cm.loc[c, c]
        prec = tp / cm[c].sum() if cm[c].sum() else np.nan
        rec = tp / cm.loc[c].sum() if cm.loc[c].sum() else np.nan
        f1 = 2 * prec * rec / (prec + rec) if (prec + rec) > 0 else np.nan
        rows.append((c, round(prec, 2), round(rec, 2), round(f1, 2), int(cm.loc[c].sum())))
    rep = pd.DataFrame(rows, columns=["class", "precision", "recall", "f1", "support"])
    print(rep.to_string(index=False))
    print(f"\nAccuracy: {acc:.3f}   Macro-F1: {rep.f1.mean():.3f}")

    pe = (cm.sum(axis=1) * cm.sum(axis=0)).sum() / n ** 2
    kappa = (acc - pe) / (1 - pe) if pe < 1 else np.nan
    print(f"Cohen's kappa (you vs {scorer}): {kappa:.3f}")

    polar = d[(d.manual != "neutral") & (d[col] != "neutral")]
    if len(polar):
        print(f"Polarity only (pos vs neg, both non-neutral, n={len(polar)}): "
              f"{(polar.manual == polar[col]).mean():.3f}")

    d = d.assign(ok=d.manual == d[col])
    print("Accuracy by event:", d.groupby("event_id").ok.mean().round(2).to_dict())
    print("Share labelled negative by event, you vs " + scorer + ":")
    print(pd.DataFrame({"you": d.groupby("event_id").manual.apply(lambda s: round((s == "negative").mean(), 2)),
                        scorer: d.groupby("event_id")[col].apply(lambda s: round((s == "negative").mean(), 2))}).to_string())


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--scorer", default="vader", choices=["vader", "roberta", "both"])
    args = ap.parse_args()

    sheet = pd.read_csv(PRIVATE / "validation_sheet.csv", dtype=str).fillna("")
    scores = pd.read_csv(PRIVATE / "comments_sentiment.csv", dtype={"comment_id": str})

    sheet["is_english"] = sheet["is_english"].str.strip().str.lower().map(LANG).fillna("")
    ll = sheet[sheet.is_english.isin(["y", "n"])]
    print(f"Rows with is_english filled: {len(ll)} of {len(sheet)}")
    if len(ll):
        print(f"Language check: {100 * (ll.is_english == 'y').mean():.1f}% of comments labelled English by the "
              f"script really are English ({(ll.is_english == 'n').sum()} were not)")

    sheet["manual"] = sheet["manual_sentiment"].str.strip().str.lower().map(MAP)
    bad = sheet[(sheet.manual_sentiment.str.strip() != "") & sheet.manual.isna()]
    if len(bad):
        print("Unrecognised labels (use pos / neg / neu):", bad.manual_sentiment.unique().tolist())

    for scorer in (["vader", "roberta"] if args.scorer == "both" else [args.scorer]):
        evaluate(sheet, scores, scorer)
    print("\nRough reading: kappa below ~0.4 means weak agreement; say so in the limitations.")


if __name__ == "__main__":
    main()