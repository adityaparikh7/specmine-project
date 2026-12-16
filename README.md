# specmine-project

Code for the CS520 SpecMine project (team Scrumdog Millionaires). In spec-driven
development, each OpenSpec change has a `tasks.md` checklist, and people tick a task
when it is done. We ask whether ticked tasks that name a code file point to a file
that really exists, using SpecMine v1.0 (the MSR 2027 Mining Challenge dataset):

- **RQ1 (How often).** How often does a ticked task name a file that does not exist,
  after allowing for measurement errors? And how much can the checkbox be trusted?
- **RQ2 (Where).** Which tasks, changes and repositories have more missing files?
- **RQ3 (AI credit).** How often do spec commits openly credit an AI agent, and do
  those changes have more missing files?

Every table and figure is rebuilt from the dataset by the scripts here, in a few
minutes on a laptop. Everything runs the same way on Windows and macOS.

## Results at a glance

The analysis set is 405,368 task-to-file references in 6,802 repositories. "Finished"
means the change is archived. Edit (modify) tasks name files that should already
exist, so their missing rate is the error rate of the measurement.

- **RQ1.** In finished changes, about 7 out of 100 ticked create tasks name a missing
  file (6.8%), against about 4 out of 100 edit tasks (4.4%). So roughly 2 to 3 out of
  100 ticked create tasks claim a file that was never written (+2.4 points, 95% CI
  +0.8 to +3.4). The gap holds with full paths only and with exact matches only.
- **Checkbox.** Within the same change, unticked create tasks are missing their file
  more often than ticked ones (17.7% vs 6.7%, finished changes), so the tick means
  something. But 80% of unticked create tasks point to a file that does exist: most
  unticked boxes are work done but not ticked.
- **RQ2.** The kind of task and whether the change is finished matter most. Ticked
  create tasks in unfinished changes are missing about three times as often (21.9%).
  Stars, activity and age do not change the create-minus-edit gap, and a small share
  of repositories holds most of the misses (the top 10% hold 74.9% of missing create
  references in finished changes).
- **RQ3.** About 1 in 4 spec commits openly credits an AI agent (24.0% of 349,153;
  32.6% if the Caffeine app builder is counted), Claude most often. Changes that
  credit an agent do not name missing files more often: the finished-change gap is
  +2.5 points with credit and +2.4 without (difference +0.1, 95% CI −1.6 to +2.3).

## Setup (once)

1. **Python environment.** Install Miniconda or Anaconda, then from this folder:

   ```bash
   conda env create -f environment.yml
   conda activate specmine
   ```

2. **The dataset.** Download SpecMine v1.0 from Zenodo, unzip it, and drag the
   whole folder into this repository's `data/` folder. The folder name does not
   matter, and dragging only the 10 `.parquet` files (into, say, `data/raw/`)
   works too. You need the `.parquet` files; the CSVs, `specs.jsonl.gz` and the
   MySQL dump are not used. The dataset is never committed to git.

   ```text
   data/
     SpecMine-v1.0/            <- the folder you dragged in (any name)
       data/spec_files.parquet ... (the 10 tables)
       schema.sql, DATA_DICTIONARY.md
     MANIFEST.csv              <- committed: fingerprints of the 10 tables
     sample/                   <- committed: a small slice for tests
     derived/                  <- made by the pipeline (stages 1-4)
   ```

3. **Check it.**

   ```bash
   python run.py check-data
   ```

   This finds the tables, checks their row counts, and compares them with
   `data/MANIFEST.csv`, so everyone runs on identical data.

## Reproducing the results

```bash
python run.py rq1     # stages 1-2, RQ1 table, checkbox analysis, Figures 1-2  -> reports/rq1.md
python run.py rq2     # stage 4, RQ2 tables, Figures 3-4                        -> reports/rq2.md
python run.py rq3     # stage 3, RQ3 tables, Figure 5                           -> tables/table4_rq3.md
```

Run `rq1` first: `rq2` and `rq3` read its output in `data/derived/`. On the full
dataset each step takes under a minute. `python run.py all` runs every step,
including the checks and tests below. Add `--sample` to `rq1`, `rq2`, `rq3` or
`checks` to run on the small committed sample in a few seconds (outputs go to
`_sample/` folders, so the real results are not overwritten).

Each script checks its own counts (for example, that the analysis set has 405,368
references) and stops if a check fails. Each one also writes a log with its counts
and run time to `logs/`.

| Stage | Script | What it does | Writes |
|---|---|---|---|
| 1 | `src/01_prepare_refs.py` | Keeps references that can be checked (anchor commit, complete file listing) and tags parser noise | `data/derived/refs_annotated.parquet` |
| 2 | `src/02_classify_intent.py` | Finds each reference's task line in its `tasks.md` and labels the verb: create, modify, delete, move, other | `data/derived/refs_with_intent.parquet` |
| 3 | `src/03_agent_credit.py` | Labels each spec commit: agent-credited, likely human or unknown | `data/derived/agent_credit_*.parquet` |
| 4 | `src/04_repo_features.py` | One row of repository features (language, stars, size, activity, age, owner) | `data/derived/repo_features.parquet` |
| RQ1 | `src/05_rq1_prevalence.py` | Missing rates for create vs modify, finished vs unfinished, three matching versions, repository bootstrap intervals | `tables/table1_rq1.*` |
| RQ1 | `src/07_checkbox.py` | Ticked vs unticked tasks, including within the same change | `tables/checkbox*` |
| RQ2 | `src/06_rq2_variation.py` | Task kind, status x checkbox, repository bands, logistic regression, robustness, concentration | `tables/rq2*` |
| RQ3 | `src/09_rq3_credit.py` | How often agents are credited, by tool and over time, and missing rates with and without credit | `tables/table4_rq3*` |
| Figures | `src/figures_rq1.py`, `figures_rq2.py`, `figures_rq3.py` | Figures 1-5 | `figures/` |

The written results with all numbers are in `reports/rq1.md`, `reports/rq2.md` and
`tables/table4_rq3.md`.

## Exploring the data

```bash
python run.py explore     # about 15 seconds
```

| Script | What it makes | Open this |
|---|---|---|
| `src/explore/show_tables.py` | One page per table: what it holds, every column with its meaning, how often it is filled in, example values, and 3 sample rows | `reports/tables/README.md` |
| `src/explore/sample_csv.py` | 50 random rows of every table as CSV (long text cut to 300 characters) | `data/sample_csv/` |
| `src/explore/rq_sample.py` | A connected sample of 300 repositories (75 per star band) with only the tables and columns RQ1-RQ3 use | `data/rq_sample/README.md` |

The RQs use `openspec_code_refs`, `openspec_artifact_files`, `repo_trees`,
`spec_files`, `spec_file_commits` and (one RQ3 count of agent branch names)
`pull_requests`. The CSVs open directly in Excel.

## Checks and tests

```bash
python run.py checks            # profiles, joins, known caveats, data report
python run.py checks --sample   # the same on the small committed sample (a few seconds)
python run.py test              # unit tests
```

The checks (in `src/checks/`) confirm the counts and caveats the analysis relies on,
and write `reports/data_report.md`. Every rule (noise paths, task verbs, task kinds,
repository bands, agent credit) is one Python function with unit tests in `tests/`.
GitHub Actions runs the tests and the sample checks on Windows, macOS and Linux for
every pull request. On macOS the `Makefile` offers some steps as shortcuts
(`make explore`, `make checks`, ...).

## Layout

```text
run.py             runs the steps: check-data, explore, checks, rq1, rq2, rq3, test, all
config.yaml        settings: seed, study window, star bands, expected row counts, sample sizes
src/01_..09_*.py   the pipeline stages and RQ analyses (table above)
src/figures_*.py   Figures 1-5
src/lib/io.py      finds the dataset in data/, paths, UTF-8 file helpers, write_log
src/lib/db.py      connect(): DuckDB with one view per table (queries read the Parquet files)
src/lib/stats.py   repository bootstrap intervals
src/lib/checks.py  small checks that stop a script and say what failed
src/lib/rules/     ref_noise, intent_rules, task_kinds, openspec_paths, repo_bins, agent_rules
src/explore/       check_data.py and the three exploration scripts
src/checks/        the deeper checks and the data report
tables/            every result table (CSV, plus .md summaries)
figures/           Figures 1-5 (PNG and PDF)
reports/           rq1.md, rq2.md, data_report.md, one page per table
tests/             unit tests
```

## How the scripts are written

The code stays plain and easy to follow:

- One script per step, with a docstring saying what it reads and writes, and
  numbered comments for its steps. No classes and no command-line arguments;
  settings live in `config.yaml`. Any script also runs on its own, for example
  `python src/05_rq1_prevalence.py`.
- `con = connect()` gives DuckDB views over the Parquet files. Use SQL to pick
  columns and filter the big tables, then plain pandas once the data is small.
- Use `pathlib` paths, and the `write_text` / `write_csv` helpers in `lib/io.py`,
  so files are saved as UTF-8 on Windows too.
- Intervals come from 1,000 bootstrap resamples of repositories (seed 520), so
  reruns give the same numbers.

## Limits to keep in mind

- Only OpenSpec has task-to-file references, so all results are about OpenSpec.
- "Missing" means the file is not at the path (or a name match) at the anchor commit.
  A file that was renamed or moved can count as missing; the edit-task rate measures
  this kind of error.
- Delete and move tasks depend on verb rules that misread some lines ("migrate X to
  use Y"), so their rates in RQ2 are upper bounds.
- Agent credit is what commits show (bot authors, `Co-authored-by` trailers,
  "Generated with" lines). Agents that leave no trace are not seen, so the RQ3 share
  is a lower bound.
- RQ1 (`05`) and RQ2 (`06`) draw their bootstrap resamples over slightly different
  sets of repositories, so the same interval can differ by 0.1 point between
  `tables/table1_rq1.csv` and `tables/rq2_robustness.csv` (for example +0.8 vs +0.7
  for the lower end of the RQ1 gap).
