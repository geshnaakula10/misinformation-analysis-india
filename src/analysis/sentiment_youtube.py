"""
Score sentiment on the balanced English sample, and prepare the validation sheet.

Run from anywhere (after clean_youtube.py):
    pip install pandas vaderSentiment
    python src/analysis/sentiment_youtube.py

Reads   data/processed/youtube/private/comments_sample.csv
Writes  data/processed/youtube/private/comments_sentiment.csv   (has text)
        data/processed/youtube/public/sentiment_public.csv      (no text: safe to commit)
        data/processed/youtube/private/validation_sheet.csv     (only if it does not exist yet;
                                                                  an existing sheet is never overwritten)

Sentiment = VADER compound score. Standard cut-offs: >= 0.05 positive, <= -0.05 negative, else neutral.
VADER scores the TONE of the words. It does not know whether a comment agrees or disagrees with a claim.
"""
import argparse
import re
import sys
from pathlib import Path

import pandas as pd

try:
    from vaderSentiment.vaderSentiment import SentimentIntensityAnalyzer
except ImportError:
    sys.exit("Missing dependency. Run: pip install vaderSentiment")

ROOT = Path(__file__).resolve().parents[2]
PRIVATE = ROOT / "data" / "processed" / "youtube" / "private"
PUBLIC = ROOT / "data" / "processed" / "youtube" / "public"
URL_RE = re.compile(r"https?://\S+|www\.\S+")
MENTION_RE = re.compile(r"@\S+")


def label(score, threshold=0.05):
    if score >= threshold:
        return "positive"
    if score <= -threshold:
        return "negative"
    return "neutral"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--validation-size", type=int, default=100)
    ap.add_argument("--seed", type=int, default=42)
    args = ap.parse_args()

    df = pd.read_csv(PRIVATE / "comments_sample.csv")
    an = SentimentIntensityAnalyzer()

    def score(t):
        t = MENTION_RE.sub(" ", URL_RE.sub(" ", str(t)))
        return an.polarity_scores(t)["compound"]

    df["vader_compound"] = df["text"].map(score)
    df["vader_label"] = df["vader_compound"].map(label)

    df.to_csv(PRIVATE / "comments_sentiment.csv", index=False)
    pub_cols = [c for c in df.columns if c not in ("text", "video_title", "channel_title")]
    df[pub_cols].to_csv(PUBLIC / "sentiment_public.csv", index=False)

    # ---- quick summary ----
    print("\nSentiment by event (VADER)")
    summ = df.groupby("event_id").agg(
        n=("comment_id", "size"),
        positive=("vader_label", lambda s: round(100 * (s == "positive").mean(), 1)),
        neutral=("vader_label", lambda s: round(100 * (s == "neutral").mean(), 1)),
        negative=("vader_label", lambda s: round(100 * (s == "negative").mean(), 1)),
        mean_compound=("vader_compound", "mean"),
        median_compound=("vader_compound", "median"),
    ).round(3)
    print(summ.to_string())

    if "channel_type" in df.columns:
        print("\nMean compound by event x channel type (n in brackets)")
        g = df.groupby(["event_id", "channel_type"]).agg(n=("comment_id", "size"),
                                                          mean=("vader_compound", "mean")).round(3)
        print(g.to_string())

    # ---- validation sheet (never overwrite a sheet you may already have labelled) ----
    sheet = PRIVATE / "validation_sheet.csv"
    if sheet.exists():
        print(f"\n{sheet.name} already exists, leaving it untouched.")
    else:
        per_event = [args.validation_size // df.event_id.nunique()] * df.event_id.nunique()
        for i in range(args.validation_size - sum(per_event)):
            per_event[i] += 1
        parts = [g.sample(n=min(k, len(g)), random_state=args.seed)
                 for (_, g), k in zip(df.groupby("event_id"), per_event)]
        v = pd.concat(parts).sample(frac=1, random_state=args.seed)[["comment_id", "event_id", "text"]]
        v["is_english"] = ""        # type y or n
        v["manual_sentiment"] = ""  # type pos, neg or neu (leave blank if is_english = n)
        v["notes"] = ""
        v.to_csv(sheet, index=False)
        print(f"\nWrote {sheet} with {len(v)} comments to label. The VADER label is deliberately NOT in it.")


if __name__ == "__main__":
    main()
    