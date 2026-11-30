"""
H4: do sentiment and engagement of YouTube discussion differ before vs after fact-check publication, within an event?

Run after sentiment_youtube.py (and with data/clean/factcheck_dataset.csv in place):
    python src/analysis/h4_before_after_factcheck.py

Reads  data/processed/youtube/public/sentiment_public.csv   (English sample, VADER scores, no text)
       data/processed/youtube/public/comments_public.csv     (all in-window comments, for engagement only)
       data/clean/factcheck_dataset.csv
Writes reports/h4_results.md, reports/figures/h4_before_after.png

Design (fixed before looking at the results, so state it as pre-specified in the paper)
  PRIMARY  Split each event at the date of its FIRST de-duplicated fact-check on or after the event onset.
           Compare comments posted before vs after that date (Mann-Whitney U, rank-biserial r).
           Outcomes: VADER compound (sentiment), likes and replies per comment (engagement).
           CIs for the difference: cluster bootstrap (videos resampled), because comments on one video are not independent.
  LOCAL    Every comment within +/-3 days of its nearest fact-check (day 0 excluded): 'before' vs 'after'.
           This handles events with many fact-checks (Sindoor) where the first-fact-check split leaves almost nothing before.
  PLACEBO  The primary comparison repeated with the split moved by -28, -14, -7, +7, +14, +28 days.
           If the real split is not unusual, a before/after difference is just time drift, not a fact-check effect.
  A side with fewer than MIN_N comments is not tested; the table says so.

What this cannot show: fact-checks are not randomly timed, comments are not linked to the claim being checked, and
likes accumulate with comment age (older 'before' comments have had longer to collect likes). Associations only.
"""
from pathlib import Path

import matplotlib
import numpy as np
import pandas as pd
from scipy import stats

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
PUBLIC = ROOT / "data" / "processed" / "youtube" / "public"
FC = ROOT / "data" / "clean" / "factcheck_dataset.csv"
OUT = ROOT / "reports"
FIG = OUT / "figures"
EVENTS = {"neet_cjp": "E1_CJP", "sir_13crore": "E2_SIR", "sindoor": "E3_SINDOOR"}
ONSET = {"E1_CJP": "2026-05-03", "E2_SIR": "2026-09-01", "E3_SINDOOR": "2025-05-07"}  # same as factcheck_h1_h2_h5.py
MIN_N = 30
LOCAL_DAYS = 3
BOOT = 2000
SEED = 7
SHIFTS = [-28, -14, -7, 7, 14, 28]
rng = np.random.default_rng(SEED)


def md_table(df):
    cols = list(df.columns)
    lines = ["| " + " | ".join(map(str, cols)) + " |", "|" + "---|" * len(cols)]
    for _, r in df.iterrows():
        lines.append("| " + " | ".join(str(x) for x in r) + " |")
    return "\n".join(lines)


def fmt_p(p):
    return "<0.001" if p < 0.001 else f"{p:.3f}"


def holm(pvals):
    p = np.asarray(pvals, dtype=float)
    order = np.argsort(p)
    adj = np.empty_like(p)
    running = 0.0
    for rank, idx in enumerate(order):
        running = max(running, (len(p) - rank) * p[idx])
        adj[idx] = min(1.0, running)
    return adj


def to_date(ts):
    t = pd.to_datetime(ts, utc=True, errors="coerce").dt.tz_convert("Asia/Kolkata")
    return t.dt.tz_localize(None).dt.normalize()


def load_factchecks():
    fc = pd.read_csv(FC, parse_dates=["review_date"])
    fc["dup_key"] = fc["near_dup_group"].fillna(fc["claim_id"])
    fc = fc.sort_values("review_date").drop_duplicates("dup_key", keep="first")
    return fc[fc.event_id.isin(ONSET)].copy()


def diff_stat(df, col, kind):
    """after minus before, for the chosen kind of summary."""
    a, b = df.loc[df.side == "after", col], df.loc[df.side == "before", col]
    if kind == "mean":
        return a.mean() - b.mean()
    if kind == "share":      # share of comments with value > 0 (engagement) or < 0 (negative)
        return (a > 0).mean() - (b > 0).mean()
    raise ValueError(kind)


def cluster_boot_ci(df, col, kind):
    """Resample videos with replacement; percentile CI of the after-minus-before difference in means.
    Vectorised with per-video sums and counts, so 2,000 draws take a fraction of a second."""
    vids = df["video_id"].to_numpy()
    uniq, inv = np.unique(vids, return_inverse=True)
    k = len(uniq)
    is_a = (df["side"] == "after").to_numpy()
    v = df[col].to_numpy(dtype=float)
    sa = np.bincount(inv[is_a], weights=v[is_a], minlength=k)
    na = np.bincount(inv[is_a], minlength=k).astype(float)
    sb = np.bincount(inv[~is_a], weights=v[~is_a], minlength=k)
    nb = np.bincount(inv[~is_a], minlength=k).astype(float)
    w = rng.multinomial(k, np.full(k, 1 / k), size=BOOT).astype(float)   # BOOT x k video weights
    with np.errstate(divide="ignore", invalid="ignore"):
        d = (w @ sa) / (w @ na) - (w @ sb) / (w @ nb)
    d = d[np.isfinite(d)]
    if len(d) < BOOT * 0.5:
        return np.nan, np.nan
    return np.percentile(d, [2.5, 97.5])


def compare(df, col, kind="mean"):
    """df has columns side ('before'/'after'), video_id and col. Returns dict of results or None if too small."""
    d = df.dropna(subset=[col])
    nb, na = int((d.side == "before").sum()), int((d.side == "after").sum())
    if min(nb, na) < MIN_N:
        return {"n_before": nb, "n_after": na, "tested": False}
    x, y = d.loc[d.side == "after", col], d.loc[d.side == "before", col]
    u, p = stats.mannwhitneyu(x, y, alternative="two-sided")
    r = 2 * u / (len(x) * len(y)) - 1
    est = diff_stat(d, col, kind)
    lo, hi = cluster_boot_ci(d, col, kind)
    return {"n_before": nb, "n_after": na, "tested": True, "diff": est, "ci_lo": lo, "ci_hi": hi,
            "p": p, "r": r, "median_before": y.median(), "median_after": x.median()}


def assign_sides(c, split):
    c = c.copy()
    c["side"] = np.where(c["day"] < split, "before", "after")
    return c


def assign_local(c, fc_dates):
    """Nearest fact-check per comment day; keep |offset| <= LOCAL_DAYS and offset != 0."""
    f = np.sort(np.asarray(fc_dates, dtype="datetime64[D]"))
    days = c["day"].to_numpy().astype("datetime64[D]")
    pos = np.clip(np.searchsorted(f, days), 1, len(f) - 1) if len(f) > 1 else np.zeros(len(days), int)
    cand = np.stack([f[np.clip(pos - 1, 0, len(f) - 1)], f[np.clip(pos, 0, len(f) - 1)]])
    off = (days - cand).astype(int)                      # offset to each candidate
    pick = np.abs(off).argmin(axis=0)
    offset = off[pick, np.arange(len(days))]
    c = c.copy()
    c["offset"] = offset
    c = c[(c.offset != 0) & (c.offset.abs() <= LOCAL_DAYS)]
    c["side"] = np.where(c.offset < 0, "before", "after")
    return c


def row(label, event, outcome, res, p_holm=None):
    if not res["tested"]:
        return [event, outcome, label, res["n_before"], res["n_after"], "not tested (n < %d)" % MIN_N, "", "", ""]
    return [event, outcome, label, res["n_before"], res["n_after"],
            f"{res['diff']:+.3f} [{res['ci_lo']:+.3f}, {res['ci_hi']:+.3f}]",
            f"{res['r']:+.2f}", fmt_p(res["p"]), fmt_p(p_holm) if p_holm is not None else ""]


def main():
    sent = pd.read_csv(PUBLIC / "sentiment_public.csv")
    sent["ts"] = pd.to_datetime(sent["published_at"], utc=True, errors="coerce")
    sent["day"] = to_date(sent["published_at"])
    sent["compound"] = sent["vader_compound"]
    sent["is_neg"] =(sent["vader_label"] == "negative").astype(int)
    sent["likes"] = np.log1p(sent["like_count"].fillna(0))
    sent["replies"] = np.log1p(sent["reply_count"].fillna(0))
    sent["liked"] = (sent["like_count"].fillna(0) > 0).astype(int)

    full = None
    try:
        cp = pd.read_csv(PUBLIC / "comments_public.csv", usecols=["event_id", "video_id", "published_at", "like_count",
                                                                   "reply_count", "in_window", "is_short"])
        cp = cp[cp.in_window & ~cp.is_short].copy()
        cp["day"] = to_date(cp["published_at"])
        cp["likes"] = np.log1p(cp["like_count"].fillna(0))
        cp["replies"] = np.log1p(cp["reply_count"].fillna(0))
        full = cp
    except Exception as e:  # noqa: BLE001
        print("Could not read comments_public.csv for the full-population engagement check:", e)

    fc = load_factchecks()
    md = ["# H4: sentiment and engagement before vs after fact-check publication", ""]
    md.append(f"Difference = after minus before, with a cluster-bootstrap 95% CI (videos resampled, {BOOT} draws). "
              "r = rank-biserial correlation from Mann-Whitney U (positive: 'after' comments score higher). "
              "Sentiment is the VADER compound score on the English sample; likes and replies are log(1+count).")
    md.append("")

    splits, prim_rows, prim_res = {}, [], {}
    for key, ev in EVENTS.items():
        c = sent[sent.event_id == key].dropna(subset=["day"])
        f = fc[(fc.event_id == ev) & (fc.review_date >= pd.Timestamp(ONSET[ev])) &
               (fc.review_date <= c.day.max())]
        splits[ev] = (f, c)
    md.append("## Reference dates (first de-duplicated fact-check on or after event onset)")
    ref = []
    for ev, (f, c) in splits.items():
        first = f.review_date.min() if len(f) else pd.NaT
        ref.append([ev, len(f), first.date() if pd.notna(first) else "none",
                    c.day.min().date(), c.day.max().date(), len(c)])
    md.append(md_table(pd.DataFrame(ref, columns=["event", "fact-checks in range", "first fact-check",
                                                  "first comment", "last comment", "sample comments"])))
    md.append("")

    outcomes = [("compound", "VADER compound", "mean"), ("is_neg", "share negative", "mean"),
                ("likes", "log likes", "mean"), ("replies", "log replies", "mean")]
    # ---------------- primary ----------------
    for col, name, kind in outcomes:
        for ev, (f, c) in splits.items():
            if len(f) == 0:
                prim_res[(ev, name)] = {"n_before": 0, "n_after": len(c), "tested": False}
                continue
            prim_res[(ev, name)] = compare(assign_sides(c, f.review_date.min()), col, kind)
    md.append("## Primary: split at the first fact-check")
    rows = []
    for col, name, kind in outcomes:
        tested = [(ev, prim_res[(ev, name)]) for ev in splits if prim_res[(ev, name)]["tested"]]
        adj = dict(zip([e for e, _ in tested], holm([r["p"] for _, r in tested]))) if tested else {}
        for ev in splits:
            rows.append(row("first fact-check", ev, name, prim_res[(ev, name)], adj.get(ev)))
    md.append(md_table(pd.DataFrame(rows, columns=["event", "outcome", "split", "n before", "n after",
                                                   "difference [95% CI]", "r", "p", "p (Holm, 3 events)"])))
    md.append("")

    # ---------------- local ----------------
    md.append(f"## Local: comments within {LOCAL_DAYS} days of their nearest fact-check (day 0 excluded)")
    rows = []
    for col, name, kind in outcomes:
        res_by_ev = {}
        for ev, (f, c) in splits.items():
            res_by_ev[ev] = (compare(assign_local(c, f.review_date.drop_duplicates()), col, kind)
                             if len(f) else {"n_before": 0, "n_after": 0, "tested": False})
        tested = [(e, r) for e, r in res_by_ev.items() if r["tested"]]
        adj = dict(zip([e for e, _ in tested], holm([r["p"] for _, r in tested]))) if tested else {}
        for ev, r in res_by_ev.items():
            rows.append(row(f"+/-{LOCAL_DAYS} d", ev, name, r, adj.get(ev)))
    md.append(md_table(pd.DataFrame(rows, columns=["event", "outcome", "split", "n before", "n after",
                                                   "difference [95% CI]", "r", "p", "p (Holm, 3 events)"])))
    md.append("")
    md.append("Comments near several fact-checks are counted once (nearest one). The test treats comments as independent; "
              "the bootstrap CI is the safer guide to uncertainty.")
    md.append("")

    # ---------------- placebo ----------------
    md.append("## Placebo: same comparison with the split date moved (VADER compound, difference after - before)")
    rows = []
    for ev, (f, c) in splits.items():
        if len(f) == 0:
            continue
        base = f.review_date.min()
        line = [ev]
        for s in [0] + SHIFTS:
            res = compare(assign_sides(c, base + pd.Timedelta(days=s)), "compound")
            line.append(f"{res['diff']:+.3f}" if res["tested"] else "n/a")
        rows.append(line)
    md.append(md_table(pd.DataFrame(rows, columns=["event", "actual split"] + [f"{s:+d} d" for s in SHIFTS])))
    md.append("")
    md.append("If the actual split's difference is no bigger than the shifted ones, the before/after gap reflects ordinary "
              "drift over time and not anything about the fact-check.")
    md.append("")

    # ---------------- full population engagement ----------------
    if full is not None:
        md.append("## Engagement on all in-window comments (any language; larger n)")
        rows = []
        for col, name in [("likes", "log likes"), ("replies", "log replies")]:
            res_by_ev = {}
            for key, ev in EVENTS.items():
                f = splits[ev][0]
                c = full[full.event_id == key].dropna(subset=["day"])
                res_by_ev[ev] = compare(assign_sides(c, f.review_date.min()), col) if len(f) else \
                    {"n_before": 0, "n_after": 0, "tested": False}
            tested = [(e, r) for e, r in res_by_ev.items() if r["tested"]]
            adj = dict(zip([e for e, _ in tested], holm([r["p"] for _, r in tested]))) if tested else {}
            for ev, r in res_by_ev.items():
                rows.append(row("first fact-check", ev, name, r, adj.get(ev)))
        md.append(md_table(pd.DataFrame(rows, columns=["event", "outcome", "split", "n before", "n after",
                                                       "difference [95% CI]", "r", "p", "p (Holm, 3 events)"])))
        md.append("")

    md.append("## How to read this")
    md.append("- Report the primary table first, then say whether the local and placebo results agree with it.")
    md.append("- A significant p with a CI close to zero and |r| < 0.1 is a tiny effect: with thousands of comments almost anything is significant.")
    md.append("- Where a side has fewer than %d comments (typically 'before' for Sindoor, whose first fact-check came within days of the event), "
              "the primary test could not be run; say so rather than reporting a result." % MIN_N)
    md.append("- Likes accumulate with age, so 'after' comments (newer) have had less time to collect likes. A fall in likes after a fact-check "
              "is partly mechanical. Replies and sentiment are less affected.")
    md.append("- Fact-checks are not randomly timed and comments are not tied to the specific claim being debunked. This is an association "
              "between timing and discussion, not evidence that fact-checks changed how people talk.")
    md.append("- VADER is weakly validated and its bias differs by event (see the validation results), so compare before and after "
              "within an event, as H4 does, and not across events.")

    OUT.mkdir(parents=True, exist_ok=True)
    FIG.mkdir(parents=True, exist_ok=True)
    (OUT / "h4_results.md").write_text("\n".join(md), encoding="utf-8")

    # ---------------- figure ----------------
    fig, axes = plt.subplots(3, 1, figsize=(9, 9), sharex=False)
    for ax, (ev, (f, c)) in zip(axes, splits.items()):
        daily = c.groupby("day").agg(m=("compound", "mean"), n=("compound", "size"))
        daily = daily[daily.n >= 5]
        ax.plot(daily.index, daily.m.rolling(7, min_periods=1, center=True).mean(), color="#1f77b4", lw=1.6,
                label="mean VADER compound (7-day smooth; days with >=5 comments)")
        for d in f.review_date.drop_duplicates():
            ax.axvline(d, color="#d62728", alpha=0.18, lw=0.8)
        if len(f):
            ax.axvline(f.review_date.min(), color="#d62728", lw=2, label="first fact-check")
        ax.axhline(0, color="grey", lw=0.6)
        ax.set_title(ev)
        ax.set_ylabel("mean compound")
        ax.legend(fontsize=7, loc="best")
    fig.suptitle("Sentiment around fact-check publication (red ticks = fact-checks)")
    fig.tight_layout()
    fig.savefig(FIG / "h4_before_after.png", dpi=150)
    print("\n".join(md))
    print(f"\nSaved {OUT / 'h4_results.md'} and {FIG / 'h4_before_after.png'}")


if __name__ == "__main__":
    main()

    