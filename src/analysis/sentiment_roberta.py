"""
Context-aware sentiment with a pretrained social-media model (3 classes).

Run after sentiment_youtube.py:
    pip install transformers torch pandas
    python src/analysis/sentiment_roberta.py            # CPU
    python src/analysis/sentiment_roberta.py --device mps   # Apple-silicon GPU, if it works for you

Model: cardiffnlp/twitter-roberta-base-sentiment-latest (about 500 MB, downloaded on the first run).
Adds these columns to data/processed/youtube/private/comments_sentiment.csv (and the public copy, without text):
    roberta_label, roberta_neg, roberta_neu, roberta_pos, roberta_score (= pos - neg, from -1 to 1)

Why: VADER reads words and misses sarcasm and laughing emojis; a model trained on social-media text
handles context better. Judge it with check_validation.py --scorer roberta, on the same hand labels.
"""
import argparse
import re
import sys
from pathlib import Path

import pandas as pd

try:
    from transformers import pipeline
except ImportError:
    sys.exit("Missing dependency. Run: pip install transformers torch")

ROOT = Path(__file__).resolve().parents[2]
PRIVATE = ROOT / "data" / "processed" / "youtube" / "private"
PUBLIC = ROOT / "data" / "processed" / "youtube" / "public"
MODEL = "cardiffnlp/twitter-roberta-base-sentiment-latest"
URL_RE = re.compile(r"https?://\S+|www\.\S+")
MENTION_RE = re.compile(r"@\S+")
LEGACY = {"LABEL_0": "negative", "LABEL_1": "neutral", "LABEL_2": "positive"}


def prep(t):
    """Preprocessing the model card recommends: mentions -> @user, links -> http."""
    return MENTION_RE.sub("@user", URL_RE.sub("http", str(t)))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--device", default="cpu", help="cpu (default) or mps / cuda")
    ap.add_argument("--chunk", type=int, default=500, help="comments per progress step")
    ap.add_argument("--batch-size", type=int, default=32)
    args = ap.parse_args()

    path = PRIVATE / "comments_sentiment.csv"
    if not path.exists():
        sys.exit("Run sentiment_youtube.py first (it creates comments_sentiment.csv).")
    df = pd.read_csv(path)
    texts = [prep(t) for t in df["text"]]

    device = -1 if args.device == "cpu" else args.device
    pipe = pipeline("text-classification", model=MODEL, tokenizer=MODEL, top_k=None,
                    truncation=True, max_length=128, device=device)

    rows = []
    for i in range(0, len(texts), args.chunk):
        out = pipe(texts[i:i + args.chunk], batch_size=args.batch_size)
        for scores in out:
            rows.append({LEGACY.get(s["label"], s["label"]).lower(): s["score"] for s in scores})
        print(f"  scored {min(i + args.chunk, len(texts)):,} / {len(texts):,}")

    r = pd.DataFrame(rows)
    df["roberta_neg"], df["roberta_neu"], df["roberta_pos"] = r["negative"], r["neutral"], r["positive"]
    df["roberta_label"] = r[["negative", "neutral", "positive"]].idxmax(axis=1)
    df["roberta_score"] = df["roberta_pos"] - df["roberta_neg"]

    df.to_csv(path, index=False)
    drop = [c for c in ("text", "video_title", "channel_title") if c in df.columns]
    df.drop(columns=drop).to_csv(PUBLIC / "sentiment_public.csv", index=False)

    print("\nRoBERTa label by event (%)")
    print((pd.crosstab(df.event_id, df.roberta_label, normalize="index") * 100).round(1).to_string())
    print(f"\nUpdated {path}")


if __name__ == "__main__":
    main()
