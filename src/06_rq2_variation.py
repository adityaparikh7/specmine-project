"""RQ2: how does the missing-file rate vary across task kinds, change status and repositories?

Input: data/derived/refs_with_intent.parquet (stage 2) and data/derived/repo_features.parquet
(stage 4). Analyzable refs only. Outcome `missing` = the named file is absent at the anchor
commit, exactly as in RQ1. Every 95% interval resamples REPOSITORIES (lib/stats.py), with
the same draws for every table, so differences between cells get intervals too.

A. Task kind (ticked tasks). create, modify, delete, move (source), move (target), other,
   archived and in progress. For delete tasks and move sources the file SHOULD be gone,
   so `mismatch` (the file is not in the state the task claims) is reported beside `missing`.
B. Change status x checkbox (create and modify). Archived vs in-progress changes, ticked vs
   unticked tasks, with the archived-minus-in-progress gap for ticked tasks.
C. Repository characteristics (ticked create and modify tasks in archived changes, the RQ1
   headline population). For each feature (language, stars, size, files, OpenSpec changes,
   spec commits, age, owner type): the create and modify rate per band, and the create excess
   over the modify noise floor per band. Per-repository medians beside the pooled rates.
D. Logistic regression on the same population, cluster-robust by repository:
     model 1  missing ~ create + all repository features             (which features matter,
                                                                     holding the others fixed)
     model 2  model 1 + create x each feature                        (does the EXCESS vary, or
                                                                     only the noise floor?)
   Odds ratios with 95% intervals and one joint Wald test per feature.
E. Robustness of the headline excess (archived, ticked, create - modify): all repositories,
   established only (10+ stars), full paths only, exact matches only, without the 1% of
   repositories with the most refs, every repository weighted equally, and without
   "all-missing" repositories (every ticked create/modify ref missing, 20+ refs: typically
   spec-only repositories whose code lives elsewhere, a cause RQ3 examines). C and D are
   repeated without them as well.

Writes tables/rq2_*.csv, tables/rq2.md and logs/06_rq2_variation.json.
"""
import sys
import time
import warnings
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))  # so `import lib` works

import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
import statsmodels.formula.api as smf  # noqa: E402

from lib import checks, stats  # noqa: E402
from lib.io import is_sample, load_config, output_dir, read_derived, write_csv, write_log, write_text  # noqa: E402
from lib.rules import repo_bins as rb  # noqa: E402
from lib.rules.task_kinds import SHOULD_BE_GONE, all_missing_repos, task_kind  # noqa: E402

KINDS = ["create", "modify", "delete", "move (source)", "move (target)", "other"]

# feature column -> (label in the tables, band order; None = order by size, reference band first)
FEATURES = {
    "language_group": ("Language", None),
    "star_band": ("Stars", None),
    "size_band": ("Size (KB)", rb.SIZE_LABELS),
    "files_band": ("Files in tree", rb.band_labels(rb.FILES)),
    "changes_band": ("OpenSpec changes", rb.band_labels(rb.CHANGES)),
    "commits_band": ("Spec commits", rb.band_labels(rb.SPEC_COMMITS)),
    "age_band": ("Repository age", rb.AGE_LABELS),
    "owner_type": ("Owner type", ["User", "Organization"]),
}
# Features in the regression: one per characteristic the plan names (files, spec commits and
# age are alternatives to size and activity, and too correlated with them to enter together).
MODEL_FEATURES = ["language_group", "star_band", "size_band", "changes_band", "owner_type"]
ALL_MISSING_MIN_REFS = 20  # a repository needs this many ticked create/modify refs to be flagged all-missing


# ---------------------------------------------------------------------------- helpers

def band_order(df, col, order):
    """Bands in display order; the first is the regression reference."""
    if order is None:
        star = load_config()["star_bands"]
        if col == "star_band":
            order = rb.band_labels(star)
        else:  # languages: most repositories first, 'Other' last
            counts = df.drop_duplicates("repo_name")[col].value_counts()
            order = [x for x in counts.index if x != "Other"] + (["Other"] if "Other" in counts.index else [])
    return [x for x in order if x in set(df[col])]


def cells(df, by, weights, repos, outcome="missing"):
    """Pooled rate, 95% interval, n, repositories and per-repository median for every group.

    Returns (table, bootstrap matrix draws x groups, groups); groups and table rows align."""
    totals = stats.repo_totals(df, by, outcome)
    boot, groups = stats.cell_rates(totals, by, weights, repos)
    lo, hi = stats.ci(boot)
    point = df.groupby(by, observed=True)[outcome].agg(n="size", rate="mean").reset_index()
    nrepo = df.groupby(by, observed=True)["repo_name"].nunique().rename("repos").reset_index()
    med = stats.per_repo_median(df, by, outcome).rename(columns={"median": "repo_median",
                                                                  "repos": "median_over_repos"})
    t = groups.assign(ci_lo=lo, ci_hi=hi).merge(point, how="left").merge(nrepo, how="left")
    t = t.merge(med, how="left")
    return t, boot, groups


def column_of(groups, **key):
    """Index of the group matching every column=value in key, or None."""
    sel = np.ones(len(groups), dtype=bool)
    for col, val in key.items():
        sel &= (groups[col] == val).to_numpy()
    idx = np.flatnonzero(sel)
    return int(idx[0]) if len(idx) else None


def difference(boot, groups, t, a, b):
    """Point difference and 95% interval of rate(a) - rate(b); a and b are dicts of group keys."""
    ja, jb = column_of(groups, **a), column_of(groups, **b)
    if ja is None or jb is None:
        return np.nan, np.nan, np.nan
    lo, hi = stats.ci(boot[:, ja] - boot[:, jb])
    return t.loc[ja, "rate"] - t.loc[jb, "rate"], lo, hi


def pct(x):
    return "" if pd.isna(x) else f"{100 * x:.1f}%"


def pts(x):
    return "" if pd.isna(x) else f"{100 * x:+.1f}"


def interval(lo, hi, points=False):
    if pd.isna(lo):
        return ""
    f = pts if points else (lambda v: f"{100 * v:.1f}")
    return f"({f(lo)} to {f(hi)})"


def md_table(header, rows):
    out = ["| " + " | ".join(header) + " |",
           "|" + "|".join("---:" if h.startswith(("n", "repos", "Δ")) or "%" in h else "---" for h in header) + "|"]
    out += ["| " + " | ".join(str(c) for c in r) + " |" for r in rows]
    return "\n".join(out)


# ---------------------------------------------------------------------------- A. task kind

def by_task_kind(refs, weights, repos):
    d = refs[(refs["task_done"] == 1) & refs["kind"].isin(KINDS)].copy()
    # not as claimed (lib/rules/task_kinds.not_as_claimed, vectorized): present when it should be gone, else missing
    d["mismatch"] = np.where(d["kind"].isin(SHOULD_BE_GONE), 1 - d["missing"], d["missing"]).astype("int8")
    t, _, _ = cells(d, ["status", "kind"], weights, repos)
    m, _, _ = cells(d, ["status", "kind"], weights, repos, outcome="mismatch")
    m = m[["status", "kind", "rate", "ci_lo", "ci_hi"]].rename(
        columns={"rate": "mismatch", "ci_lo": "mismatch_ci_lo", "ci_hi": "mismatch_ci_hi"})
    t = t.merge(m)
    t["kind"] = pd.Categorical(t["kind"], KINDS, ordered=True)
    t = t.sort_values(["status", "kind"]).reset_index(drop=True)
    t["file_should_be"] = np.where(t["kind"].isin(SHOULD_BE_GONE), "gone", "present")
    t.loc[t["kind"] == "other", "file_should_be"] = "unclear"
    return t


def md_task_kind(t):
    rows = []
    for r in t.itertuples():
        rows.append([r.status, r.kind, f"{r.n:,}", f"{r.repos:,}", r.file_should_be,
                     f"{pct(r.rate)} {interval(r.ci_lo, r.ci_hi)}",
                     "" if r.file_should_be == "unclear" else f"{pct(r.mismatch)} {interval(r.mismatch_ci_lo, r.mismatch_ci_hi)}"])
    return md_table(["status", "task kind", "n refs", "repos", "file should be", "missing % (95% CI)",
                     "not as claimed % (95% CI)"], rows)


# ---------------------------------------------------------------------------- B. status x checkbox

def by_status_checkbox(refs, weights, repos):
    d = refs[refs["intent"].isin(["create", "modify"])].copy()
    d["box"] = np.where(d["task_done"] == 1, "ticked", "unticked")
    t, boot, groups = cells(d, ["intent", "status", "box"], weights, repos)
    gaps = []
    for intent in ["create", "modify"]:
        for box in ["ticked", "unticked"]:
            diff, lo, hi = difference(boot, groups, t, {"intent": intent, "status": "in progress", "box": box},
                                      {"intent": intent, "status": "archived", "box": box})
            gaps.append({"intent": intent, "box": box, "comparison": "in progress - archived",
                         "diff": diff, "ci_lo": lo, "ci_hi": hi})
        for status in ["archived", "in progress"]:
            diff, lo, hi = difference(boot, groups, t, {"intent": intent, "status": status, "box": "unticked"},
                                      {"intent": intent, "status": status, "box": "ticked"})
            gaps.append({"intent": intent, "box": status, "comparison": "unticked - ticked",
                         "diff": diff, "ci_lo": lo, "ci_hi": hi})
    return t, pd.DataFrame(gaps)


def md_status_checkbox(t, gaps):
    rows = [[r.intent, r.status, r.box, f"{r.n:,}", f"{r.repos:,}", f"{pct(r.rate)} {interval(r.ci_lo, r.ci_hi)}"]
            for r in t.itertuples()]
    g = [[r.intent, r.comparison, r.box, f"{pts(r.diff)} pts {interval(r.ci_lo, r.ci_hi, True)}"]
         for r in gaps.itertuples()]
    return (md_table(["intent", "status", "checkbox", "n refs", "repos", "missing % (95% CI)"], rows)
            + "\n\n" + md_table(["intent", "comparison", "within", "Δ (95% CI)"], g))


# ---------------------------------------------------------------------------- C. repository features

def by_feature(head, weights, repos):
    """One row per (feature, band): create rate, modify rate, excess, all with intervals."""
    out = []
    for col, (label, order) in FEATURES.items():
        t, boot, groups = cells(head, [col, "intent"], weights, repos)
        for level in band_order(head, col, order):
            row = {"feature": col, "label": label, "band": level,
                   "repos": int(head.loc[head[col] == level, "repo_name"].nunique())}
            for intent in ["create", "modify"]:
                j = column_of(groups, **{col: level, "intent": intent})
                if j is None:
                    continue
                r = t.loc[j]
                row.update({f"{intent}_n": int(r.n), f"{intent}_rate": r.rate, f"{intent}_ci_lo": r.ci_lo,
                            f"{intent}_ci_hi": r.ci_hi, f"{intent}_repo_median": r.repo_median})
            diff, lo, hi = difference(boot, groups, t, {col: level, "intent": "create"},
                                      {col: level, "intent": "modify"})
            row.update({"excess": diff, "excess_ci_lo": lo, "excess_ci_hi": hi})
            out.append(row)
    return pd.DataFrame(out)


def md_feature(f, f_excl):
    """Per feature: rates and excess on everything, plus the modify rate and excess without all-missing repos."""
    parts = []
    excl = f_excl.set_index(["feature", "band"])
    for col, d in f.groupby("feature", sort=False):
        rows = []
        for r in d.itertuples():
            e = excl.loc[(col, r.band)] if (col, r.band) in excl.index else None
            rows.append([r.band, f"{r.repos:,}", f"{int(r.create_n):,}" if pd.notna(r.create_n) else "",
                         f"{pct(r.create_rate)} {interval(r.create_ci_lo, r.create_ci_hi)}",
                         f"{pct(r.modify_rate)} {interval(r.modify_ci_lo, r.modify_ci_hi)}",
                         f"{pts(r.excess)} {interval(r.excess_ci_lo, r.excess_ci_hi, True)}",
                         "" if e is None else pct(e.modify_rate),
                         "" if e is None else f"{pts(e.excess)} {interval(e.excess_ci_lo, e.excess_ci_hi, True)}"])
        parts.append(f"### {d['label'].iloc[0]}\n\n" + md_table(
            ["band", "repos", "n create", "create missing % (95% CI)", "modify missing % (95% CI)",
             "excess, pts (95% CI)", "modify % w/o all-missing", "excess w/o all-missing (95% CI)"], rows))
    return "\n\n".join(parts)


# ---------------------------------------------------------------------------- D. regression

def formula_terms(head):
    terms = []
    for col in MODEL_FEATURES:
        ref = band_order(head, col, FEATURES[col][1])[0]
        terms.append(f"C({col}, Treatment(reference={ref!r}))")
    return terms


def fit(formula, data):
    groups = pd.factorize(data["repo_name"])[0]
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        return smf.logit(formula, data).fit(disp=0, maxiter=200, cov_type="cluster",
                                            cov_kwds={"groups": groups})


def wald_by_feature(res, terms, interaction=False):
    """Joint Wald test for each feature's dummies (or its create interactions)."""
    out = []
    names = res.params.index
    for col, term in zip(MODEL_FEATURES, terms):
        if interaction:
            idx = [i for i, n in enumerate(names) if n.startswith("create:" + term)]
        else:
            idx = [i for i, n in enumerate(names) if n.startswith(term)]
        if not idx:
            continue
        r = np.zeros((len(idx), len(names)))
        for k, i in enumerate(idx):
            r[k, i] = 1
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            w = res.wald_test(r, scalar=True)
        out.append({"feature": col, "test": "create x feature" if interaction else "feature",
                    "df": len(idx), "chi2": float(w.statistic), "p": float(w.pvalue)})
    return out


def regression(head):
    """Models 1 and 2. On a small sample some bands have no missing file at all and the
    model cannot be estimated; then the tables are empty and info['error'] says why."""
    data = head.assign(create=(head["intent"] == "create").astype(int))
    terms = formula_terms(data)
    try:
        m1 = fit("missing ~ create + " + " + ".join(terms), data)
        m2 = fit("missing ~ create * (" + " + ".join(terms) + ")", data)
    except (np.linalg.LinAlgError, ValueError) as e:
        empty = pd.DataFrame(columns=["term", "odds_ratio", "ci_lo", "ci_hi", "p"])
        return empty, pd.DataFrame(columns=["feature", "test", "df", "chi2", "p"]), {
            "n": len(data), "repos": int(data["repo_name"].nunique()), "error": f"not estimable: {e}"}
    ci = m1.conf_int()
    odds = pd.DataFrame({"term": m1.params.index, "odds_ratio": np.exp(m1.params.to_numpy()),
                         "ci_lo": np.exp(ci[0].to_numpy()), "ci_hi": np.exp(ci[1].to_numpy()),
                         "p": m1.pvalues.to_numpy()})
    odds["term"] = odds["term"].str.replace(r"C\((\w+), Treatment\(reference=.*?\)\)\[T\.(.*)\]",
                                            r"\1 = \2", regex=True)
    wald = pd.DataFrame(wald_by_feature(m1, terms) + wald_by_feature(m2, terms, interaction=True))
    info = {"n": int(m1.nobs), "repos": int(data["repo_name"].nunique()),
            "pseudo_r2_model1": round(float(m1.prsquared), 4), "pseudo_r2_model2": round(float(m2.prsquared), 4),
            "references": {c: band_order(data, c, FEATURES[c][1])[0] for c in MODEL_FEATURES}}
    return odds, wald, info


def md_regression(odds, wald, info, odds_x=None, wald_x=None, info_x=None):
    if "error" in info:
        return f"Model {info['error']} (n = {info['n']:,} refs in {info['repos']:,} repositories)."
    if info_x is not None and "error" in info_x:
        odds_x = None
    rows = [[r.term, f"{r.odds_ratio:.2f}", f"({r.ci_lo:.2f} to {r.ci_hi:.2f})", f"{r.p:.3g}"]
            for r in odds.itertuples() if r.term != "Intercept"]
    w = [[r.feature, r.test, r.df, f"{r.chi2:.1f}", f"{r.p:.3g}"] for r in wald.itertuples()]
    refs = ", ".join(f"{k} = {v}" for k, v in info["references"].items())
    return (f"n = {info['n']:,} refs in {info['repos']:,} repositories; standard errors clustered by "
            f"repository. Reference bands: {refs}.\n\n"
            + md_table(["term (model 1)", "odds ratio", "95% CI", "p"], rows)
            + "\n\nJoint Wald tests (model 1: does the feature matter; model 2: does the create excess vary "
              "with it):\n\n" + md_table(["feature", "test", "df", "chi2", "p"], w)
            + ("" if odds_x is None else _md_regression_excl(odds, odds_x, wald_x, info_x)))


def _md_regression_excl(odds, odds_x, wald_x, info_x):
    both = odds.merge(odds_x, on="term", how="left", suffixes=("", "_x"))
    rows = [[r.term, f"{r.odds_ratio:.2f}", "" if pd.isna(r.odds_ratio_x) else
             f"{r.odds_ratio_x:.2f} ({r.ci_lo_x:.2f} to {r.ci_hi_x:.2f})", "" if pd.isna(r.p_x) else f"{r.p_x:.3g}"]
            for r in both.itertuples() if r.term != "Intercept"]
    w = [[r.feature, r.test, r.df, f"{r.chi2:.1f}", f"{r.p:.3g}"] for r in wald_x.itertuples()]
    return (f"\n\n**Without all-missing repositories** (n = {info_x['n']:,} refs in {info_x['repos']:,} "
            "repositories):\n\n" + md_table(["term (model 1)", "odds ratio, all", "odds ratio w/o all-missing (95% CI)", "p"], rows)
            + "\n\n" + md_table(["feature", "test", "df", "chi2", "p"], w))


# ---------------------------------------------------------------------------- E. robustness

def repo_weighted_excess(head, weights, repos):
    """Excess when every repository counts once: mean of per-repository rates, create minus modify."""
    index = {r: i for i, r in enumerate(repos)}
    rates = {}
    for intent in ["create", "modify"]:
        g = head[head["intent"] == intent].groupby("repo_name")["missing"].mean()
        idx = g.index.map(index).to_numpy()
        w = weights[:, idx]
        rates[intent] = (g.mean(), (w * g.to_numpy()).sum(1) / w.sum(1))
    diff = rates["create"][0] - rates["modify"][0]
    lo, hi = stats.ci(rates["create"][1] - rates["modify"][1])
    return rates["create"][0], rates["modify"][0], diff, lo, hi


def robustness(head, weights, repos, all_missing):
    big = head.groupby("repo_name").size()
    top1 = set(big.sort_values(ascending=False).index[:max(1, int(round(0.01 * len(big))))])
    versions = {
        "all repositories": head,
        "established only (10+ stars)": head[head["established"]],
        "100+ stars only": head[head["stars"] >= 100],
        "organization-owned only": head[head["owner_type"] == "Organization"],
        "full paths only": head[head["full_path"]],
        "exact matches only": head[(head["missing"] == 1) | (head["exact_match"] == True)],  # noqa: E712
        "without the top 1% repositories by refs": head[~head["repo_name"].isin(top1)],
        f"without the {len(all_missing)} all-missing repositories": head[~head["repo_name"].isin(all_missing)],
    }
    rows = []
    for name, d in versions.items():
        t, boot, groups = cells(d, ["intent"], weights, repos)
        diff, lo, hi = difference(boot, groups, t, {"intent": "create"}, {"intent": "modify"})
        c = t.set_index("intent")
        rows.append({"version": name, "repos": int(d["repo_name"].nunique()),
                     "create_n": int(c.loc["create", "n"]), "create_rate": c.loc["create", "rate"],
                     "modify_rate": c.loc["modify", "rate"], "excess": diff, "excess_ci_lo": lo, "excess_ci_hi": hi})
    cr, mr, diff, lo, hi = repo_weighted_excess(head, weights, repos)
    rows.append({"version": "every repository weighted equally", "repos": int(head["repo_name"].nunique()),
                 "create_n": int((head["intent"] == "create").sum()), "create_rate": cr, "modify_rate": mr,
                 "excess": diff, "excess_ci_lo": lo, "excess_ci_hi": hi})
    return pd.DataFrame(rows)


def md_robustness(r):
    rows = [[x.version, f"{x.repos:,}", f"{x.create_n:,}", pct(x.create_rate), pct(x.modify_rate),
             f"{pts(x.excess)} {interval(x.excess_ci_lo, x.excess_ci_hi, True)}"] for x in r.itertuples()]
    return md_table(["version", "repos", "n create", "create %", "modify %", "excess, pts (95% CI)"], rows)


def concentration(head):
    """How much of the archived, ticked, missing create refs a few repositories account for."""
    miss = head[(head["intent"] == "create") & (head["missing"] == 1)].groupby("repo_name").size()
    miss = miss.sort_values(ascending=False)
    n_repos = head.loc[head["intent"] == "create", "repo_name"].nunique()
    top10pct = max(1, int(round(0.1 * n_repos)))
    return {"create_repos": int(n_repos), "repos_with_a_missing_create": int(len(miss)),
            "share_from_top_10_repos": round(float(miss.head(10).sum() / miss.sum()), 4),
            "share_from_top_10pct_repos": round(float(miss.head(top10pct).sum() / miss.sum()), 4)}


# ---------------------------------------------------------------------------- main

def main():
    started = time.time()
    config = load_config()

    # 1. Population: analyzable refs with their repository features.
    refs = read_derived("refs_with_intent")
    refs = refs[refs["analyzable"]].copy()
    feats = read_derived("repo_features")
    n_before = len(refs)
    refs = refs.merge(feats, on="repo_name", how="inner", validate="many_to_one")
    checks.check("every analyzable ref has repository features", len(refs) == n_before,
                 f"{n_before - len(refs)} refs lost")
    refs["status"] = np.where(refs["archived"], "archived", "in progress")
    refs["kind"] = [task_kind(i, m) for i, m in zip(refs["intent"], refs["move_role"])]

    repos = np.array(sorted(refs["repo_name"].unique()))
    weights = stats.bootstrap_draws(repos, config["bootstrap_draws"], config["seed"])

    # The RQ1 headline population: ticked create/modify tasks in archived changes.
    head = refs[(refs["task_done"] == 1) & refs["archived"] & refs["intent"].isin(["create", "modify"])]

    # 2. The five analyses.
    kinds = by_task_kind(refs, weights, repos)
    status, gaps = by_status_checkbox(refs, weights, repos)
    all_missing = all_missing_repos(refs, ALL_MISSING_MIN_REFS)
    head_x = head[~head["repo_name"].isin(all_missing)]
    feature = by_feature(head, weights, repos)
    feature_x = by_feature(head_x, weights, repos)
    odds, wald, model_info = regression(head)
    odds_x, wald_x, model_info_x = regression(head_x)
    robust = robustness(head, weights, repos, all_missing)
    conc = concentration(head)
    conc["all_missing_repos"] = len(all_missing)
    conc["all_missing_headline_refs"] = int(head["repo_name"].isin(all_missing).sum())
    conc["share_of_missing_modify_from_all_missing"] = round(float(
        head.loc[(head["intent"] == "modify") & head["repo_name"].isin(all_missing), "missing"].sum()
        / head.loc[head["intent"] == "modify", "missing"].sum()), 4)

    # 3. Checks against RQ1: the same population must give the same headline numbers.
    c = robust.iloc[0]
    if not is_sample():
        rq1 = pd.read_csv(output_dir("tables") / "table1_rq1.csv")
        r1 = rq1[(rq1.version == "all") & (rq1.status == "archived")].set_index("intent")
        checks.check("archived create rate matches RQ1", abs(c.create_rate - r1.loc["create", "rate"]) < 1e-9,
                     f"{c.create_rate:.4f} vs {r1.loc['create', 'rate']:.4f}")
        checks.check("archived modify rate matches RQ1", abs(c.modify_rate - r1.loc["modify", "rate"]) < 1e-9)
    for f in FEATURES:
        sub = feature[feature.feature == f]
        checks.check(f"{f}: bands cover the headline population",
                     int(sub["create_n"].sum()) == int((head["intent"] == "create").sum()))

    # 4. Write tables.
    out = output_dir("tables")
    write_csv(kinds, out / "rq2_task_kind.csv")
    write_csv(status, out / "rq2_status_checkbox.csv")
    write_csv(gaps, out / "rq2_status_gaps.csv")
    write_csv(feature, out / "rq2_repo_features.csv")
    write_csv(feature_x, out / "rq2_repo_features_without_all_missing.csv")
    write_csv(odds, out / "rq2_regression_odds.csv")
    write_csv(wald, out / "rq2_regression_wald.csv")
    write_csv(odds_x, out / "rq2_regression_odds_without_all_missing.csv")
    write_csv(wald_x, out / "rq2_regression_wald_without_all_missing.csv")
    write_csv(robust, out / "rq2_robustness.csv")
    md = ["# RQ2 tables\n",
          "Generated by `src/06_rq2_variation.py`. Missing = the named file is absent at the anchor commit. "
          "95% intervals from 1,000 repository bootstrap resamples.\n",
          "## A. Task kind (ticked tasks)\n", md_task_kind(kinds),
          "\n## B. Change status x checkbox (create and modify)\n", md_status_checkbox(status, gaps),
          "\n## C. Repository characteristics (archived changes, ticked create and modify tasks)\n",
          f"All-missing repositories: {len(all_missing)} repositories in which every ticked create/modify ref "
          f"({ALL_MISSING_MIN_REFS}+ refs) names a missing file; they hold "
          f"{100 * conc['share_of_missing_modify_from_all_missing']:.1f}% of the missing modify refs below.\n",
          md_feature(feature, feature_x),
          "\n## D. Logistic regression (same population as C)\n",
          md_regression(odds, wald, model_info, odds_x, wald_x, model_info_x),
          "\n## E. Robustness of the headline excess\n", md_robustness(robust),
          "\n## Concentration\n",
          f"{conc['repos_with_a_missing_create']:,} of {conc['create_repos']:,} repositories have at least one "
          f"missing archived create ref; the top 10 repositories hold {100 * conc['share_from_top_10_repos']:.1f}% "
          f"of those refs and the top 10% hold {100 * conc['share_from_top_10pct_repos']:.1f}%.\n"]
    write_text(out / "rq2.md", "\n".join(md))

    counts = {"analyzable_refs": len(refs), "repos": len(repos), "headline_refs": len(head),
              "headline_repos": int(head["repo_name"].nunique()), "model": model_info,
              "model_without_all_missing": model_info_x, "concentration": conc}
    write_log("06_rq2_variation", counts, started)
    print("\n".join(md))


if __name__ == "__main__":
    main()
