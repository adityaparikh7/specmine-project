"""Repository bands for RQ2: turn a number (stars, size, activity) into a readable group.

Fixed, human-readable cut points rather than quartiles, so a table row means
the same thing on the full data and on the sample, and reads as "100+ stars"
instead of "Q4". The cut points live here; config.yaml holds the star bands.

    band(42, [0, 1, 10, 100])            -> "10-99"
    band(250, [0, 1, 10, 100])           -> "100+"
    band(None, [0, 1, 10, 100])          -> None
    language_group("Go", ["Go", "Rust"]) -> "Go"
    language_group("Elm", ["Go"])        -> "Other"
"""
import math

# Cut points (lower bounds) for each banded repository feature.
SIZE_KB = [0, 1_000, 10_000, 100_000]          # repo_size_kb: <1 MB, 1-10 MB, 10-100 MB, 100 MB+
SIZE_LABELS = ["<1 MB", "1-10 MB", "10-100 MB", "100 MB+"]
FILES = [0, 100, 500, 2_000]                    # files in the repository tree (repo_trees.n_entries)
CHANGES = [1, 3, 10, 30]                        # OpenSpec changes (tasks.md files) in the repository
SPEC_COMMITS = [0, 2, 5, 20]                    # distinct commits touching spec files, in the window
AGE_DAYS = [0, 90, 365]                         # repository age at the snapshot
AGE_LABELS = ["<3 months", "3-12 months", "1 year+"]


def band_labels(bounds):
    """Readable labels for integer lower bounds: [0, 1, 10, 100] -> ['0', '1-9', '10-99', '100+']."""
    labels = []
    for lo, hi in zip(bounds, bounds[1:]):
        labels.append(str(lo) if hi - lo == 1 else f"{lo:,}-{hi - 1:,}")
    labels.append(f"{bounds[-1]:,}+")
    return labels


def band(value, bounds, labels=None):
    """The label of the band `value` falls in; None for a missing value or one below the first bound."""
    if value is None or (isinstance(value, float) and math.isnan(value)):
        return None
    labels = labels or band_labels(bounds)
    if len(labels) != len(bounds):
        raise ValueError("need one label per lower bound")
    found = None
    for lo, label in zip(bounds, labels):
        if value >= lo:
            found = label
    return found


def language_group(language, top):
    """The language itself if it is one of the `top` languages, else 'Other' (no language is 'Other' too)."""
    return language if isinstance(language, str) and language in top else "Other"
