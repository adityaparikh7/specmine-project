# RQ2: How does the missing-file rate vary across tasks, change status and repositories?

Rebuild everything on this page with `python run.py rq1` then `python run.py rq2` (about 1 minute
on the full SpecMine v1.0 data). Numbers come from `tables/rq2_*.csv` (all of them in
`tables/rq2.md`) and `logs/04_repo_features.json`, `logs/06_rq2_variation.json`.

## Data

RQ2 uses RQ1's analyzable refs (`data/derived/refs_with_intent.parquet`: 405,368 refs in 6,802
repositories) and adds one row of repository features per repository (stage 4,
`src/04_repo_features.py` → `data/derived/repo_features.parquet`). Every analyzable ref's
repository has all features.

| Characteristic | Measure (source) | Bands |
|---|---|---|
| Language | `repo_language` (spec_files) | top 10 by repositories, the rest "Other" |
| Popularity | `repo_stars` (spec_files) | 0, 1–9, 10–99, 100+ (config.yaml) |
| Size | `repo_size_kb` (spec_files); files in the tree (repo_trees) | <1 MB … 100 MB+; 0–99 … 2,000+ |
| Activity | OpenSpec changes = tasks.md files (openspec_artifact_files); spec commits in the window (spec_file_commits, deduplicated); age at snapshot | 1–2, 3–9, 10–29, 30+; 0–1 … 20+; <3 months, 3–12 months, 1 year+ |
| Owner | `owner_type` (spec_files) | User, Organization |

Bands are fixed, readable cut points (`src/lib/rules/repo_bins.py`, tested), not quartiles.
The repositories are young and small: median 0 stars, 1.6 MB, 218 files, 5 OpenSpec changes,
122 days old. 499 of 6,802 have 10+ stars ("established").

**Outcome, intervals, noise floor** as in RQ1: `missing` = the named file is absent at the
anchor commit; 95% intervals from 1,000 bootstrap resamples of repositories; the modify
missing rate is the noise floor and the **excess** (create − modify) estimates unwritten files.
For repository characteristics the population is RQ1's headline: ticked create and modify
tasks in archived changes (193,700 refs, 4,547 repositories). The archived create and modify
rates reproduce RQ1 exactly (6.8% and 4.4%; checked by the script).

**All-missing repositories.** 11 repositories have 20+ ticked create/modify refs and *every one*
of them names a missing file. They are typically spec-only repositories whose code lives
somewhere else (the "lives in another repository" cause RQ3 traces). One of them alone holds
1,413 headline refs. Together they hold **25%** of all missing modify refs in the headline
population, which is why RQ1's noise-floor interval is wide (3.1–6.7%). Without them the noise
floor is 3.3%. Every repository result below is reported with and without them
(rule: `src/lib/rules/task_kinds.py`, tested).

## Result 1: task kind — the claim fails in different ways

A ticked task is *not as claimed* when its file is missing although it should exist (create,
modify, move target), or still there although it should be gone (delete, move source).

| Task kind (ticked) | File should be | Archived: n | Archived: not as claimed | In progress: not as claimed |
|---|---|---:|---:|---:|
| create | present | 90,715 | **6.8%** (6.0–7.7) | 21.9% (19.7–24.5) |
| modify (noise floor) | present | 102,985 | 4.4% (3.1–6.7) | 4.7% (4.0–5.5) |
| move (target) | present | 2,166 | 8.7% (5.9–12.1) | 14.1% (6.9–22.7) |
| delete | gone | 7,457 | **47.6%** (44.4–50.4) | 54.1% (48.7–59.2) |
| move (source) | gone | 4,231 | **82.8%** (79.0–85.8) | 76.2% (69.3–82.4) |
| other (no clear verb) | unclear | 68,829 | 8.3% missing (7.3–9.7) | 19.5% missing (17.4–21.7) |

- Tasks that should *produce* a file are rarely wrong: create 6.8%, move target 8.7%, both a few
  points above the modify noise floor.
- Tasks that should *remove* a file are mostly "wrong": nearly half of ticked delete tasks and
  four in five ticked move sources still find the file at the anchor commit. Reading a sample of
  these lines shows that much of it is the intent rules, not the developers:
  - **move:** "migrate" is the commonest verb among move sources whose file is still there (1,152 of
    3,503), and it is mostly used in place ("Migrate `edit.vue` to use `UiPageHeader`"). Other lines
    move a *symbol* out of a file ("Move `getCardPulseClass` from `SessionCard.tsx` into …") or rename
    locals inside it.
  - **delete:** many are "remove X *from* `file`" in another language ("从 `tests/x.py` 移除 … import",
    "remover dados do `mockData.ts`"); the English context rule that turns these into modify does not
    cover them yet.
  - Some are genuine: "Delete `plugins/…/frontend.js`" ticked while the file is still there.

  **Delete and move results are therefore an upper bound**; fixing the "migrate" and non-English
  "remove from" rules in `intent_rules.py` and RQ3's hand-inspected sample would tighten them.
- So RQ1's question ("does a ticked task name a file that does not exist?") is the right
  question for create and modify tasks only; for delete and move the absence of the file is the
  *success* case.

![Figure 3](../figures/fig3_rq2_task_kind.png)

## Result 2: change status and checkbox — timing matters for create tasks only

| | Create: ticked | Create: unticked | Modify: ticked | Modify: unticked |
|---|---:|---:|---:|---:|
| Archived (finished) | **6.8%** | 20.0% | 4.4% | 6.5% |
| In progress | **21.9%** | 53.4% | 4.7% | 9.2% |
| In progress − archived (95% CI) | **+15.2 pts** (+12.8 to +17.9) | +33.4 (+28.2 to +38.6) | +0.3 (−2.3 to +1.9) | +2.7 (+0.5 to +4.8) |

- Ticked create tasks in in-progress changes name a missing file **three times as often** as in
  finished changes. Modify tasks do not move at all (+0.3 pts). A file that should already exist
  is equally findable whenever we look; a file still to be written is not. This is the timing
  effect RQ1 expected: in-progress changes are anchored before their code has landed.
- The checkbox gap holds within both statuses (create: unticked − ticked = +13.2 pts archived,
  +31.4 pts in progress), so the checkbox carries signal whatever the change status.

## Result 3: repository characteristics — the excess is stable; the noise floor is not

Ticked create and modify tasks in archived changes. Excess = create − modify in the same band.
Full table with intervals and per-repository medians: `tables/rq2.md`, section C.

| Characteristic | Band | Create | Modify | Excess, all (95% CI) | Excess w/o all-missing (95% CI) |
|---|---|---:|---:|---:|---:|
| Stars | 0 | 6.8% | 5.6% | +1.2 (−1.8 to +3.1) | **+2.7** (+2.1 to +3.2) |
| | 1–9 | 6.8% | 3.2% | +3.6 (+2.7 to +4.6) | +3.5 (+2.7 to +4.5) |
| | 10–99 | 6.2% | 2.7% | +3.6 (+2.2 to +5.4) | +3.6 (+2.2 to +5.4) |
| | 100+ | 6.8% | 3.4% | +3.4 (+2.0 to +6.1) | +3.4 (+2.1 to +6.1) |
| Size | <1 MB | 5.8% | 3.4% | +2.4 (+1.5 to +3.6) | +2.4 (+1.5 to +3.6) |
| | 1–10 MB | 6.7% | 5.4% | +1.4 (−2.0 to +3.5) | +2.9 (+2.2 to +3.5) |
| | 10–100 MB | 6.6% | 3.2% | +3.4 (+2.6 to +4.4) | +3.4 (+2.5 to +4.3) |
| | 100 MB+ | **11.5%** | **5.8%** | +5.7 (+3.4 to +7.7) | +5.7 (+3.4 to +7.7) |
| OpenSpec changes | 1–2 | 7.0% | 4.3% | +2.8 (+0.6 to +5.1) | +2.8 (+0.6 to +5.1) |
| | 3–9 | 5.8% | 3.7% | +2.2 (+1.0 to +3.4) | +2.3 (+1.2 to +3.5) |
| | 10–29 | 6.5% | 3.6% | +2.9 (+2.1 to +3.7) | +2.8 (+2.0 to +3.5) |
| | 30+ | 7.3% | 4.9% | +2.4 (−0.1 to +4.1) | +3.5 (+2.8 to +4.2) |
| Age | <3 months | 5.7% | 3.3% | +2.5 (+1.9 to +3.1) | +2.4 (+1.9 to +3.0) |
| | 3–12 months | 7.6% | 5.4% | +2.2 (−0.7 to +4.0) | +3.4 (+2.7 to +4.1) |
| | 1 year+ | 7.4% | 3.1% | +4.3 (+3.1 to +5.6) | +4.3 (+3.1 to +5.6) |
| Owner | User | 6.3% | 3.3% | +3.0 (+2.5 to +3.5) | +3.0 (+2.5 to +3.5) |
| | Organization | 8.9% | 8.3% | +0.6 (−5.3 to +4.5) | +3.5 (+2.3 to +4.9) |
| Language | TypeScript | 6.2% | 3.2% | +3.0 (+2.4 to +3.7) | +3.0 (+2.4 to +3.7) |
| | Python | 5.2% | 3.0% | +2.2 (+1.4 to +3.2) | +2.2 (+1.3 to +3.2) |
| | Go | 6.1% | 2.7% | +3.4 (+2.2 to +4.8) | +3.4 (+2.2 to +4.8) |
| | JavaScript | 7.3% | 2.9% | +4.5 (+2.6 to +6.8) | +4.5 (+2.6 to +6.8) |
| | Rust | **4.6%** | **2.3%** | +2.3 (+1.2 to +3.3) | +2.3 (+1.2 to +3.3) |
| | C# / HTML / Java | 9–16% | 4–6% | +5.0 / +9.9 / +6.7 (wide) | +5.0 / +9.6 / +6.7 (wide) |
| | Shell / Swift | 46% / 25% | 78% / 21% | driven by 1–2 repositories | +0.8 / +4.6 (wide) |

**Logistic regression** (same population; missing ~ create + language + stars + size + OpenSpec
changes + owner type; standard errors clustered by repository; `tables/rq2.md` section D).
Joint Wald tests, without all-missing repositories (with them in brackets):

| Characteristic | Does the missing rate differ? | Does the *create excess* differ? |
|---|---|---|
| Language | **yes**, p < 0.001 [p < 0.001] | weakly, p = 0.016 [p < 0.001] |
| Popularity (stars) | no, p = 0.60 [0.19] | no, p = 0.14 [0.005] |
| Size | **yes**, p = 0.011 [0.016]: 100 MB+ OR 1.82 (1.23–2.67) | no, p = 0.97 [0.87] |
| Activity (OpenSpec changes) | no, p = 0.66 [0.71] | no, p = 0.47 [0.53] |
| Owner type | no, p = 0.69 [0.021] | no, p = 0.33 [0.013] |

Holding everything else fixed, a create task has about **twice the odds** of naming a missing file
as a modify task (OR 1.98, 1.80–2.17).

What this says:

- **Popularity and activity do not matter.** Star bands from 0 to 100+ and OpenSpec activity from
  1 to 30+ changes give the same excess, about +2.5 to +3.5 points, once the all-missing
  repositories are set aside. Established projects are not more careful than toy ones.
- **Size raises both rates, not the gap.** Repositories over 100 MB name missing files more often
  for create *and* modify tasks (11.5% / 5.8%), but their excess is in line with the rest
  (interaction p = 0.97). Bigger trees mean more paths that match imperfectly, not more unwritten files.
- **Language matters, mostly through the noise floor.** Rust and Python repositories have the lowest
  rates, while C#, Java, HTML and Swift are higher with wide intervals (few repositories). The excess
  varies only weakly by language once the all-missing repositories are out (p = 0.016).
- **Apparent effects of Shell, Organization, 0 stars, 1–10 MB, 30+ changes and 3–12 months were
  one repository.** All these bands contain the largest all-missing repository; without the 11
  all-missing repositories their noise floor drops to the 3% range and their excess matches the
  other bands (Figure 4: hollow vs filled points).

![Figure 4](../figures/fig4_rq2_repo_excess.png)

## Result 4: the RQ1 headline holds for established repositories

Archived, ticked, create − modify (`tables/rq2_robustness.csv`):

| Version | Repos | Create | Modify | Excess (95% CI) |
|---|---:|---:|---:|---|
| All repositories (RQ1) | 4,547 | 6.8% | 4.4% | +2.4 pts (+0.7 to +3.4) |
| Established only (10+ stars) | 369 | 6.4% | 2.9% | **+3.5 pts** (+2.5 to +4.9) |
| 100+ stars only | 105 | 6.8% | 3.4% | +3.4 pts (+2.0 to +6.1) |
| Full paths only | 4,073 | 5.8% | 3.4% | +2.4 pts (+1.5 to +3.0) |
| Exact matches only | 4,072 | 10.4% | 7.0% | +3.4 pts (+0.8 to +5.1) |
| Without the top 1% repositories by refs | 4,502 | 6.6% | 3.6% | +3.0 pts (+2.5 to +3.5) |
| Without the 11 all-missing repositories | 4,540 | 6.4% | 3.3% | +3.1 pts (+2.6 to +3.5) |
| Every repository weighted equally | 4,547 | 7.4% | 4.2% | +3.2 pts (+2.6 to +3.8) |

- In every version, create tasks name missing files **about 2.5 to 3.5 points** more often than
  the noise floor. The RQ1 estimate (+2.4) is the most conservative one, because the all-missing
  repositories inflate its noise floor.
- **Misses are concentrated**: 1,332 of 3,844 repositories have at least one missing archived create
  ref, and the top 10% of repositories hold 75% of those refs. The excess survives dropping the
  largest repositories and weighting every repository equally, so it is not an artefact of a few.

## Caveats

- **Characteristics are snapshot values** (stars, size, language at capture time, July 2026), not
  values at the time of each change. Most repositories are a few months old, so the gap is small.
- **Activity is spec activity.** SpecMine has no full commit history, so activity is measured by
  OpenSpec changes and spec-file commits. Archiving restarts a spec file's history (data report S4),
  which keeps spec-commit counts low; that is why OpenSpec changes is the main measure.
- **Features are correlated** (size, files, changes, commits). The regression uses one measure per
  characteristic; files, spec commits and age appear in the descriptive tables only.
- **Delete and move intents are the least reliable labels** (keyword rules); their "not as claimed"
  rates are upper bounds until RQ3's hand-inspected sample measures the label error.
- **All-missing rule** is a sensitivity analysis, not a cleaning step: the main numbers keep every
  repository so they stay comparable with RQ1. The rule uses the outcome itself, so results without
  those repositories are slightly optimistic by construction.
- **Small bands** (Shell, Swift, HTML, Java, C#; 100+ stars) have wide intervals; read their point
  estimates with care.

## Hand-off to RQ3

- `data/derived/repo_features.parquet` (one row per repository) can be joined to any ref table on `repo_name`.
- The 11 all-missing repositories (`lib/rules/task_kinds.all_missing_repos(refs)`) are prime
  candidates for the "lives in another repository" cause.
- Ticked delete and move-source tasks whose file is still present (48% / 83%) need the hand-inspected
  sample to separate label error from files really left behind.
- Scripts: `src/04_repo_features.py`, `src/06_rq2_variation.py`, `src/figures_rq2.py`; rules
  `src/lib/rules/repo_bins.py`, `src/lib/rules/task_kinds.py`; tests `tests/test_repo_bins.py`,
  `tests/test_task_kinds.py`.
