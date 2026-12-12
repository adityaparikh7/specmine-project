"""Stage 4: one row of repository features for every repository with analyzable refs (RQ2).

Reads data/derived/refs_with_intent.parquet (stage 2) for the list of repositories,
and these SpecMine tables for their features:
  spec_files               the GitHub repository object (one row per repository,
                           latest repo_updated_at; data report S2: the columns agree anyway)
  repo_trees               files in the repository tree (n_entries)
  openspec_artifact_files  tasks.md files = OpenSpec changes in the repository
  spec_file_commits        distinct commits touching spec files, inner-joined to spec_files and
                           deduplicated on (repo_name, commit_sha) (data report decisions 1 and C1),
                           committed_at inside the config window (C2)

Features (raw value and band, bands from lib/rules/repo_bins.py):
  language     repo_language; the config's top N languages by repository count, the rest 'Other'
  popularity   repo_stars, star bands from config.yaml (0, 1-9, 10-99, 100+)
  size         repo_size_kb (<1 MB ... 100 MB+); n_files (files in the tree) as a second measure
  activity     n_changes (OpenSpec changes, the main measure); spec_commits and age_days as alternatives
  other        owner_type (User / Organization); established = 10+ stars

Writes data/derived/repo_features.parquet and logs/04_repo_features.json.
"""
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))  # so `import lib` works

import pandas as pd  # noqa: E402

from lib import checks  # noqa: E402
from lib.db import connect  # noqa: E402
from lib.io import load_config, read_derived, write_derived, write_log  # noqa: E402
from lib.rules import repo_bins as rb  # noqa: E402

ESTABLISHED_STARS = 10


def main():
    started = time.time()
    config = load_config()
    con = connect()

    # 1. The repositories RQ2 studies: those with at least one analyzable ref.
    refs = read_derived("refs_with_intent")
    repos = pd.DataFrame({"repo_name": sorted(refs.loc[refs["analyzable"], "repo_name"].unique())})
    con.register("study_repos", repos)

    # 2. The GitHub repository object, one row per repository.
    meta = con.execute("""
        select repo_name,
               arg_max(repo_language, repo_updated_at)  as language,
               arg_max(repo_stars, repo_updated_at)     as stars,
               arg_max(repo_size_kb, repo_updated_at)   as size_kb,
               arg_max(owner_type, repo_updated_at)     as owner_type,
               arg_max(repo_created_at, repo_updated_at) as created_at,
               arg_max(repo_pushed_at, repo_updated_at)  as pushed_at
        from spec_files join study_repos using (repo_name)
        group by repo_name""").df()

    # 3. Size in files, OpenSpec changes, spec commits.
    files = con.execute("""select repo_name, n_entries as n_files
                           from repo_trees join study_repos using (repo_name)""").df()
    changes = con.execute("""select repo_name, count(*) as n_changes
                             from openspec_artifact_files join study_repos using (repo_name)
                             where kind = 'tasks.md'
                             group by repo_name""").df()
    start, end = str(config["window"]["start"]), str(config["window"]["end"])
    commits = con.execute(f"""
        select f.repo_name, count(distinct c.commit_sha) as spec_commits
        from spec_file_commits c
        join spec_files f using (file_url_sha16)
        join study_repos r on r.repo_name = f.repo_name
        where left(c.committed_at, 10) between '{start}' and '{end}'  -- ISO text, so text order is date order
        group by f.repo_name""").df()

    feats = (repos.merge(meta, how="left").merge(files, how="left")
             .merge(changes, how="left").merge(commits, how="left"))
    feats["n_changes"] = feats["n_changes"].fillna(0).astype(int)
    feats["spec_commits"] = feats["spec_commits"].fillna(0).astype(int)
    snapshot = pd.Timestamp(config["snapshot_date"], tz="UTC")
    feats["age_days"] = (snapshot - pd.to_datetime(feats["created_at"], utc=True, errors="coerce")).dt.days

    # 4. Bands.
    top = (feats["language"].value_counts().head(config["top_languages"]).index.tolist())
    feats["language_group"] = feats["language"].map(lambda x: rb.language_group(x, top))
    feats["star_band"] = feats["stars"].map(lambda x: rb.band(x, config["star_bands"]))
    feats["size_band"] = feats["size_kb"].map(lambda x: rb.band(x, rb.SIZE_KB, rb.SIZE_LABELS))
    feats["files_band"] = feats["n_files"].map(lambda x: rb.band(x, rb.FILES))
    feats["changes_band"] = feats["n_changes"].map(lambda x: rb.band(x, rb.CHANGES))
    feats["commits_band"] = feats["spec_commits"].map(lambda x: rb.band(x, rb.SPEC_COMMITS))
    feats["age_band"] = feats["age_days"].map(lambda x: rb.band(x, rb.AGE_DAYS, rb.AGE_LABELS))
    feats["established"] = feats["stars"] >= ESTABLISHED_STARS

    # 5. Checks: one row per repository, and every repository found in spec_files.
    checks.check("one row per repository", feats["repo_name"].is_unique)
    checks.check("every repository has spec_files metadata", feats["stars"].notna().all(),
                 f"{int(feats['stars'].isna().sum())} without")
    checks.check("every repository has a star band", feats["star_band"].notna().all())

    write_derived(feats, "repo_features")
    band_cols = ["language_group", "star_band", "size_band", "files_band", "changes_band",
                 "commits_band", "age_band", "owner_type", "established"]
    counts = {
        "repositories": len(feats),
        "top_languages": top,
        "established": int(feats["established"].sum()),
        "missing_values": {c: int(feats[c].isna().sum()) for c in band_cols},
        "bands": {c: feats[c].value_counts(dropna=False).to_dict() for c in band_cols},
        "medians": {c: float(feats[c].median()) for c in
                    ["stars", "size_kb", "n_files", "n_changes", "spec_commits", "age_days"]},
    }
    write_log("04_repo_features", counts, started)
    for k, v in counts.items():
        print(f"{k}: {v}")


if __name__ == "__main__":
    main()
