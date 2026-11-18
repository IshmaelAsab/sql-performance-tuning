"""Shared settings for the SQL performance notebooks."""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]          # _PythonNotebook
PROJECT = ROOT.parent
RAW = PROJECT / "_Data" / "raw"                      # offline extracts (read-only)
DATA = ROOT / "_Data"                                # parquet layers and embedded databases
OUT = ROOT / "outputs"
IMG = ROOT / "images"
DAX_REF = PROJECT / "_DaxValidation" / "reference" / "results"
DB_SQLITE = DATA / "sqlbook.sqlite"
DB_DUCK = DATA / "sqlbook.duckdb"

SEED = 42
REPEATS = 7            # timed runs per query variant
WARMUP = 1             # discarded runs before timing
SLOW_MS = 4000         # a variant slower than this is timed with SLOW_REPEATS runs
SLOW_REPEATS = 3
BOOT = 4000            # bootstrap resamples

ORDER_REF_DATE = "2016-10-01"      # reference date for order recency (as in the source)
SUB_REF_DATE = "2006-12-31"        # censoring date for open subscriptions (as in the source)

# Okabe-Ito colour-blind-safe palette; vermillion is reserved for alerts
OKABE = dict(orange="#E69F00", sky="#56B4E9", green="#009E73", yellow="#F0E442", blue="#0072B2",
             vermillion="#D55E00", purple="#CC79A7", black="#000000", grey="#7F7F7F")
ROLE_COLOUR = dict(naive=OKABE["orange"], tuned=OKABE["blue"], alt=OKABE["green"], other=OKABE["purple"])
SERIES = [OKABE["blue"], OKABE["orange"], OKABE["green"], OKABE["purple"], OKABE["sky"], OKABE["black"], OKABE["yellow"]]

PILLARS = {1: "P1 Scaling and access paths", 2: "P1 Scaling and access paths", 3: "P1 Scaling and access paths",
           4: "P2 Indexing and sargability", 5: "P2 Indexing and sargability", 6: "P2 Indexing and sargability",
           7: "P2 Indexing and sargability", 8: "P2 Indexing and sargability",
           9: "P3 Query rewrites and correctness", 10: "P3 Query rewrites and correctness", 11: "P3 Query rewrites and correctness",
           12: "P3 Query rewrites and correctness",
           13: "P4 Window functions and event logic", 14: "P4 Window functions and event logic", 15: "P4 Window functions and event logic",
           16: "P4 Window functions and event logic", 17: "P4 Window functions and event logic"}
PATTERN_NAMES = {1: "Order growth and access paths", 2: "Engine differences and CTEs", 3: "Performance improvement 101",
                 4: "Index creation and equality access", 5: "Indexes for ordering and aggregation", 6: "Sargability and thrashing",
                 7: "Composite indexes on one table", 8: "Composite indexes across joins", 9: "Rewriting OR conditions",
                 10: "Anti-joins for unrecognised states", 11: "Group-by inflation", 12: "Zero-count anti-existence",
                 13: "Window shares by state", 14: "Active subscribers by day", 15: "Active households over a rolling window",
                 16: "Record-setting product prices", 17: "Most recent holiday"}

for _d in (DATA, OUT, IMG):
    _d.mkdir(exist_ok=True)
