"""
H3: does the sentiment of public (English) discussion differ across the three events?

Run after sentiment_youtube.py:
    pip install pandas numpy scipy matplotlib
    python src/analysis/h3_sentiment_events.py

Reads  data/processed/youtube/public/sentiment_public.csv   (no comment text, so anyone can re-run it)
       data/processed/youtube/private/validation_sheet.csv  (optional: your 100 hand labels)
Writes data/processed/youtube/public/h3_results.md, h3_descriptives.csv, h3_pairwise.csv
       reports/figures/h3_sentiment_by_event.png

Tests
  * Kruskal-Wallis on VADER compound score across events (effect size: epsilon-squared)
  * Pairwise Mann-Whitney U with Holm correction (effect size: rank-biserial r)
  * Chi-square on positive/neutral/negative shares (effect size: Cramer's V)
  * Video-level check: comments within a video are not independent, so also compare per-video mean
    scores and give cluster-bootstrap CIs (videos resampled)
  * Sensitivity: same test within news channels only, commentary creators only, and without party channels
  * Hand-label check: events compared on YOUR labels (n ~ 100), free of VADER's measurement bias
With ~2,000 comments per event, tiny p-values are easy to get; read the effect sizes and CIs first.
"""
import argparse
import itertools
from pathlib import Path

import matplotlib
import numpy as np
import pandas as pd
from scipy import stats

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
PUBLIC = ROOT / "data" / "processed" / "youtube" / "public"
PRIVATE = ROOT / "data" / "processed" / "youtube" / "private"
FIG = ROOT / "reports" / "figures"
EVENTS = ["neet_cjp", "sir_13crore", "sindoor"]
MAP = {"pos": "positive", "positive": "positive", "+": "positive", "p": "positive",
       "neg": "negative", "negative": "negative", "-": "negative",
       "neu": "neutral", "neutral": "neutral", "0": "neutral"}
LANG = {"y": "y", "yes": "y", "eng": "y", "english": "y", "en": "y"}


def md_table(df):
    cols = list(df.columns)
    lines = ["| " + " | ".join(map(str, cols)) + " |", "|" + "---|" * len(cols)]
    for _, r in df.iterrows():
        lines.append("| " + " | ".join(str(x) for x in r) + " |")
    return "\n".join(lines)


def fmt_p(p):
    return "<0.001" if p < 0.001 else f"{p:.3f}"


def holm(pvals):
    """Holm-Bonferroni adjusted p-values."""
    p = np.asarray(pvals, dtype=float)
    order = np.argsort(p)
    adj = np.empty_like(p)
    running = 0.0
    for rank, idx in enumerate(order):
        running = max(running, (len(p) - rank) * p[idx])
        adj[idx] = min(1.0, running)
    return adj


def kruskal(groups):
    H, p = stats.kruskal(*groups)
    n = sum(len(g) for g in groups)
    return H, p, H / (n - 1)  # epsilon-squared


def rank_biserial(x, y):
    u, p = stats.mannwhitneyu(x, y, alternative="two-sided")
    return u, p, 2 * u / (len(x) * len(y)) - 1  # >0: x tends to score higher than y


def cramers_v(table):
    chi2, p, dof, _ = stats.chi2_contingency(table)
    n = table.values.sum()
    return chi2, p, dof, np.sqrt(chi2 / (n * (min(table.shape) - 1)))


def cluster_boot_diff(df_a, df_b, reps, rng):
    """95% CI for mean(a) - mean(b), resampling VIDEOS (the unit that makes comments dependent)."""
    def per_video(df):
        g = df.groupby("video_id")["vader_compound"].agg(["sum", "count"])
        return g["sum"].to_numpy(), g["count"].to_numpy()
    sa, ca = per_video(df_a)
    sb, cb = per_video(df_b)
    diffs = np.empty(reps)
    for i in range(reps):
        ia = rng.integers(0, len(sa), len(sa))
        ib = rng.integers(0, len(sb), len(sb))
        diffs[i] = sa[ia].sum() / ca[ia].sum() - sb[ib].sum() / cb[ib].sum()
    return np.percentile(diffs, [2.5, 97.5])


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--min-comments-per-video", type=int, default=5)
    ap.add_argument("--boot-reps", type=int, default=2000)
    ap.add_argument("--seed", type=int, default=42)
    args = ap.parse_args()
    rng = np.random.default_rng(args.seed)

    df = pd.read_csv(PUBLIC / "sentiment_public.csv")
    df = df[df.event_id.isin(EVENTS)].copy()
    out = ["# H3: sentiment across events (VADER, English sample)", ""]

    # ---------- descriptives ----------
    desc = []
    for e in EVENTS:
        g = df[df.event_id == e]
        desc.append({
            "event": e, "n_comments": len(g), "n_videos": g.video_id.nunique(),
            "mean": round(g.vader_compound.mean(), 3), "median": round(g.vader_compound.median(), 3),
            "% positive": round(100 * (g.vader_label == "positive").mean(), 1),
            "% neutral": round(100 * (g.vader_label == "neutral").mean(), 1),
            "% negative": round(100 * (g.vader_label == "negative").mean(), 1),
        })
    desc = pd.DataFrame(desc)
    desc.to_csv(PUBLIC / "h3_descriptives.csv", index=False)
    out += ["## Descriptives", md_table(desc), ""]

    # ---------- omnibus tests ----------
    groups = [df[df.event_id == e].vader_compound.to_numpy() for e in EVENTS]
    H, p, eps2 = kruskal(groups)
    tbl = pd.crosstab(df.event_id, df.vader_label).reindex(index=EVENTS)
    chi2, pchi, dof, V = cramers_v(tbl)
    out += ["## Omnibus tests (all comments in the sample)",
            f"- Kruskal-Wallis on compound score: H = {H:.2f}, p = {fmt_p(p)}, epsilon-squared = {eps2:.4f}",
            f"- Chi-square on positive/neutral/negative shares: chi2({dof}) = {chi2:.1f}, p = {fmt_p(pchi)}, "
            f"Cramer's V = {V:.3f}",
            "- Rough scale for effect sizes: epsilon-squared < 0.01 negligible, 0.01-0.06 small, 0.06-0.14 medium; "
            "Cramer's V 0.1 small, 0.3 medium.", ""]

    # ---------- pairwise ----------
    rows = []
    for a, b in itertools.combinations(EVENTS, 2):
        xa = df[df.event_id == a].vader_compound.to_numpy()
        xb = df[df.event_id == b].vader_compound.to_numpy()
        u, pu, r = rank_biserial(xa, xb)
        lo, hi = cluster_boot_diff(df[df.event_id == a], df[df.event_id == b], args.boot_reps, rng)
        rows.append({"pair": f"{a} vs {b}", "mean diff": round(xa.mean() - xb.mean(), 3),
                     "video-bootstrap 95% CI": f"[{lo:.3f}, {hi:.3f}]",
                     "rank-biserial r": round(r, 3), "U": round(u), "p_raw": pu})
    pw = pd.DataFrame(rows)
    pw["p_holm"] = holm(pw.p_raw)
    pw_out = pw.copy()
    pw_out["p_raw"] = pw_out.p_raw.map(fmt_p)
    pw_out["p_holm"] = pw_out.p_holm.map(fmt_p)
    pw.to_csv(PUBLIC / "h3_pairwise.csv", index=False)
    out += ["## Pairwise Mann-Whitney U (Holm-corrected)", md_table(pw_out),
            "Positive mean diff / r means the first event scores higher (more positive) than the second. "
            "A CI that includes 0 means the difference could be chance once videos are treated as the unit.", ""]

    # ---------- video-level ----------
    vm = df.groupby(["event_id", "video_id"]).vader_compound.agg(["mean", "size"]).reset_index()
    vm = vm[vm["size"] >= args.min_comments_per_video]
    vgroups = [vm[vm.event_id == e]["mean"].to_numpy() for e in EVENTS]
    if all(len(g) > 1 for g in vgroups):
        Hv, pv, ev = kruskal(vgroups)
        vdesc = vm.groupby("event_id")["mean"].agg(["size", "median"]).round(3).reindex(EVENTS)
        out += [f"## Video-level check (per-video mean score, videos with >= {args.min_comments_per_video} sampled comments)",
                f"- Videos per event: {vdesc['size'].to_dict()}; median of video means: {vdesc['median'].to_dict()}",
                f"- Kruskal-Wallis across events: H = {Hv:.2f}, p = {fmt_p(pv)}, epsilon-squared = {ev:.3f}",
                "- This test treats each video as one observation, so it is the more conservative one.", ""]
    else:
        out += ["## Video-level check", "Not enough videos per event for this check.", ""]

    # ---------- sensitivity by channel type ----------
    scen = {"all channels": df,
            "news channels only": df[df.channel_type == "news"],
            "commentary creators only": df[df.channel_type == "commentary_creator"],
            "without party/official channels": df[df.channel_type != "party_official"]}
    srows = []
    for name, d in scen.items():
        gs = [d[d.event_id == e].vader_compound.to_numpy() for e in EVENTS]
        if min(len(g) for g in gs) < 30:
            srows.append({"subset": name, "n (neet/sir/sindoor)": "/".join(str(len(g)) for g in gs),
                          "H": "n/a", "p": "n/a", "epsilon2": "n/a", "medians": "too few comments"})
            continue
        Hs, ps, es = kruskal(gs)
        srows.append({"subset": name, "n (neet/sir/sindoor)": "/".join(str(len(g)) for g in gs),
                      "H": round(Hs, 2), "p": fmt_p(ps), "epsilon2": round(es, 4),
                      "medians": "/".join(f"{np.median(g):.2f}" for g in gs)})
    out += ["## Sensitivity: does the result depend on who is commenting where?",
            md_table(pd.DataFrame(srows)), ""]

    # ---------- hand-label check ----------
    sheet_path = PRIVATE / "validation_sheet.csv"
    if sheet_path.exists():
        s = pd.read_csv(sheet_path, dtype=str).fillna("")
        s["manual"] = s.manual_sentiment.str.strip().str.lower().map(MAP)
        s["eng"] = s.is_english.str.strip().str.lower().map(LANG)
        s = s[(s.eng == "y") & s.manual.notna() & s.event_id.isin(EVENTS)]
        if len(s) >= 30:
            mt = pd.crosstab(s.event_id, s.manual).reindex(index=EVENTS, columns=["negative", "neutral", "positive"],
                                                           fill_value=0)
            obs = stats.chi2_contingency(mt, correction=False)[0]
            ev_arr, lab_arr = s.event_id.to_numpy(), s.manual.to_numpy()
            perm = []
            for _ in range(5000):
                perm_ev = rng.permutation(ev_arr)
                perm.append(stats.chi2_contingency(pd.crosstab(perm_ev, lab_arr)
                                                   .reindex(index=EVENTS, columns=mt.columns, fill_value=0),
                                                   correction=False)[0])
            pperm = (np.sum(np.array(perm) >= obs) + 1) / (len(perm) + 1)
            share = (mt.div(mt.sum(axis=1), axis=0) * 100).round(0).astype(int)
            out += ["## Hand-label check (your labels, free of VADER's bias)",
                    f"n = {len(s)} English comments, about {len(s) // 3} per event.",
                    md_table(mt.reset_index().rename(columns={"event_id": "event"})), "",
                    f"Permutation chi-square test: p = {fmt_p(pperm)}. With ~30 per event this has low power: "
                    "a non-significant result here does not show there is no difference.",
                    f"Shares (%): {share.to_dict('index')}", ""]

    out += ["## How to read this",
            "- VADER agreed with the hand labels only moderately (kappa 0.31) and its errors were not equal across "
            "events (it overcounted negativity for Sindoor, undercounted it for NEET). A difference between events "
            "can therefore come partly from the instrument. Compare the hand-label check with the main result.",
            "- Sentiment here is tone, not stance, and covers English-language commenters only.",
            "- The sample has the same number of comments per event by design, so comment counts say nothing about "
            "which event drew more discussion.",
            "- All of this is association. It does not show that the events cause different sentiment."]
    (PUBLIC / "h3_results.md").write_text("\n".join(out), encoding="utf-8")
    print("\n".join(out))

    # ---------- figure ----------
    FIG.mkdir(parents=True, exist_ok=True)
    fig, ax = plt.subplots(1, 2, figsize=(11, 4.2))
    ax[0].boxplot(groups, showmeans=True, showfliers=False)
    ax[0].set_xticklabels(EVENTS)
    ax[0].set_ylabel("VADER compound score")
    ax[0].set_title("Sentiment score by event")
    ax[0].axhline(0, color="grey", lw=0.6)
    shares = (pd.crosstab(df.event_id, df.vader_label, normalize="index") * 100).reindex(EVENTS)
    bottom = np.zeros(len(EVENTS))
    for lab, colour in (("negative", "#c0504d"), ("neutral", "#bfbfbf"), ("positive", "#4f81bd")):
        vals = shares.get(lab, pd.Series(0, index=EVENTS)).to_numpy()
        ax[1].bar(EVENTS, vals, bottom=bottom, label=lab, color=colour)
        bottom += vals
    ax[1].set_ylabel("% of sampled comments")
    ax[1].set_title("Label shares by event")
    ax[1].legend()
    fig.tight_layout()
    fig.savefig(FIG / "h3_sentiment_by_event.png", dpi=200)
    print(f"\nFigure saved to {FIG / 'h3_sentiment_by_event.png'}")


if __name__ == "__main__":
    main()