"""Eyeball random comments per language label, to judge whether the labels are sensible.

Run from anywhere:  python3 src/processing/peek_language.py
Needs data/processed/youtube/private/comments_clean.csv (made by clean_youtube.py).
"""
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
c = pd.read_csv(ROOT / "data/processed/youtube/private/comments_clean.csv",
                usecols=["text", "lang_label"])

for label in ["other_latin", "hinglish", "too_short", "en"]:
    s = c[c.lang_label == label]
    print(f"\n=== {label} ({len(s):,} comments) ===")
    for t in s.sample(min(25, len(s)), random_state=1).text:
        print("-", str(t).replace("\n", " ")[:140])