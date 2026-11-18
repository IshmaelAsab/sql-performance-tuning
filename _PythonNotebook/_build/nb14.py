from nbtools import NB


def build():
    nb = NB(14, "consolidated_exports")
    nb.md("""
    # 14 Consolidated exports for Power BI

    ## Introduction and hypotheses
    This notebook gathers what notebooks 02 to 13 produced into the five files Power BI will load in Phase 4, and assembles the hypothesis register
    and the pattern scorecard. It tests no new hypothesis. Its acceptance rules are structural:

    | Check | Rule |
    |---|---|
    | X1 | All 13 hypotheses (H1 to H13) have exactly one verdict |
    | X2 | All 17 code patterns have a headline speed-up with an interval |
    | X3 | In every result set, each item text and each series text has exactly one sort order (required by Power BI sort-by-column) |
    | X4 | Every export is UTF-8 CSV with ISO dates and is listed in a manifest with row count and SHA-256 |

    ## Review
    The plan (Section 6.4) defines the hand-over: `benchmark_results.csv` (pattern x variant x engine), `pattern_summary.csv` (one row per pattern),
    `hypothesis_results.csv` (one row per hypothesis), `analytics_results.csv` (long table of plotted points) and `scaling_curves.csv`.

    ## Methodology
    * Every notebook wrote four files to `outputs\\`: `bench_NN`, `runs_NN`, `hyp_NN`, `results_NN`. They are concatenated here; nothing is recomputed.
    * The scorecard classifies each pattern's headline speed-up: large (10x or more), material (2x to 10x), small (1.2x to 2x), none (below 1.2x). The class uses the lower end of the bootstrap interval, so a wide interval cannot inflate it.
    * Correctness findings are listed next to the speed-ups: a pattern can be fast and wrong.
    """)
    nb.setup()
    nb.md("## Analysis\n### 1. Collect the notebook outputs")
    nb.code("""
    def collect(prefix):
        files = sorted(f for f in C.OUT.glob(f"{prefix}_[0-9][0-9].csv") if f.stem[-2:] != "14")   # never this notebook's own output
        return pd.concat([pd.read_csv(f) for f in files], ignore_index=True), [f.name for f in files]
    bench_df, f1 = collect("bench"); runs_df, f2 = collect("runs"); hyp_df, f3 = collect("hyp"); res_df, f4 = collect("results")
    print(f"benchmark rows {len(bench_df):,} from {len(f1)} notebooks | timed runs {len(runs_df):,} | hypotheses {len(hyp_df)} | result points {len(res_df):,} in {res_df['result_set'].nunique()} result sets")
    bench_df.groupby(["notebook", "engine"]).agg(tests=("test", "nunique"), variants=("variant", "size"), median_ms_total=("median_ms", "sum")).unstack("engine").fillna(0).astype(int)
    """)
    nb.md("### 2. Hypothesis register")
    nb.code("""
    hyp_df["n"] = hyp_df["id"].str[1:].astype(int)
    hyp = hyp_df.sort_values("n").drop(columns="n").reset_index(drop=True)
    assert list(hyp["id"]) == [f"H{i}" for i in range(1, 14)], f"hypotheses present: {list(hyp['id'])}"
    hyp["sort"] = range(1, len(hyp) + 1)
    hyp["verdict_sort"] = hyp["verdict"].map({"Supported": 1, "Partly supported": 2, "Rejected": 3})
    hyp.to_csv(C.OUT / "hypothesis_results.csv", index=False, encoding="utf-8")
    print(hyp["verdict"].value_counts().to_dict())
    hyp[["id", "pillar", "statement", "statistic", "verdict"]]
    """)
    nb.md("### 3. Pattern scorecard")
    nb.code("""
    head = res_df[res_df["result_set"] == "pattern_headline"].pivot_table(index="item", columns="series", values="value", aggfunc="first")
    head.index = head.index.astype(int)
    label = res_df[res_df["result_set"] == "pattern_headline"].drop_duplicates("item").assign(item=lambda d: d["item"].astype(int)).set_index("item")["unit"]
    assert sorted(head.index) == list(range(1, 18)), f"patterns with a headline: {sorted(head.index)}"
    HYP = {1: "H1", 2: "H2", 3: "H3", 4: "H4", 5: "H4", 6: "H5", 7: "H6, H12", 8: "H6", 9: "H7", 10: "H9", 11: "H8", 12: "H9", 13: "", 14: "H10", 15: "H10", 16: "H11", 17: "H11, H13"}
    FINDING = {
        3: "The join the reference calls unnecessary changes the answer: it drops 3,424 orders with no customer record.",
        10: "With one NULL in the reference list, NOT IN returns no states at all; NOT EXISTS still returns the 41 unrecognised states.",
        11: "Counting after the state join inflates order counts about 1,157 times.",
        12: "The reference's per-order absence queries list states with some order lacking the product, not states with none.",
        14: "The printed event query subtracts stops of subscribers with no start date; restricted to valid dates it equals the calendar method.",
        15: "The printed event query removes a household one day early (day 365 instead of 366).",
        16: "The printed window query counts each product's first ship date as a record; the correlated query does not.",
    }
    ACTION = {
        1: "Give 'latest / largest / top-N' queries an index on the ordering column; describe queries by growth class.",
        2: "Use CTEs freely where the engine inlines them; re-benchmark when the platform changes.",
        3: "Remove joins the question does not need, and test each join's effect on the count; filter in WHERE.",
        4: "Index columns used in highly selective filters; expect nothing from an index on a low-selectivity filter.",
        5: "Use ordered indexes for top-N, MIN/MAX and grouping on the indexed column.",
        6: "Keep the column bare in every predicate; store data in the type it is compared in.",
        7: "Design composite indexes from the workload and test candidates; put equality columns first; with a range filter, lead with the column read in order (group or sort).",
        8: "Index join keys; put the filter column first on the driving table.",
        9: "Do not rewrite OR by habit; rewrite only where the plan shows a scan or nested-loop join, and prove equivalence.",
        10: "Use NOT EXISTS for NULL safety; on a row store index the looked-up column (unindexed it was slower than NOT IN here); never NOT IN against a nullable column.",
        11: "Aggregate to the join grain before joining; reconcile grouped counts to the base table.",
        12: "State the grain of an absence question explicitly; prefer NOT EXISTS for correctness, and measure, since a pre-filtered anti-join can be faster.",
        13: "Use window functions for share-of-total: one pass, no join to get wrong.",
        14: "Keep a daily event table of starts and stops and report the active base from it.",
        15: "Keep household entry and exit events (LAG / LEAD); validate against the calendar formulation.",
        16: "Replace per-row look-backs with running aggregates; define 'record' explicitly.",
        17: "Keep an indexed correlated lookup, or an as-of join where the engine has one, for 'most recent X as of each row'; the window carry-forward was slower here.",
    }
    def gain_class(lo):
        return "Large (10x or more)" if lo >= 10 else "Material (2x to 10x)" if lo >= 2 else "Small (1.2x to 2x)" if lo >= 1.2 else "None (below 1.2x)"
    verdict_of = hyp.set_index("id")["verdict"].to_dict()
    rows = []
    for p in range(1, 18):
        b = bench_df[bench_df["pattern_no"] == p]
        lo = head.loc[p, "ci_low"]
        rows.append(dict(pattern_no=p, pattern=f"{p:02d} {C.PATTERN_NAMES[p]}", pillar=C.PILLARS[p], pillar_sort=int(C.PILLARS[p][1]),
                         headline_comparison=label[p], speedup=head.loc[p, "speedup"], ci_low=lo, ci_high=head.loc[p, "ci_high"],
                         gain_class=gain_class(lo), gain_sort={"L": 1, "M": 2, "S": 3, "N": 4}[gain_class(lo)[0]],
                         tests=int(b["test"].nunique()), variants_timed=int(len(b)), engines=", ".join(sorted(b["engine"].unique())),
                         hypotheses=HYP[p], hypothesis_verdicts="; ".join(f"{h} {verdict_of[h]}" for h in HYP[p].split(", ") if h),
                         correctness_finding=FINDING.get(p, ""), has_correctness_finding=int(p in FINDING), recommendation=ACTION[p]))
    summary = pd.DataFrame(rows)
    summary.to_csv(C.OUT / "pattern_summary.csv", index=False, encoding="utf-8")
    print(summary["gain_class"].value_counts().to_dict(), "| patterns with a correctness finding:", int(summary["has_correctness_finding"].sum()))
    summary[["pattern", "speedup", "ci_low", "ci_high", "gain_class", "hypothesis_verdicts", "has_correctness_finding"]].style.format({"speedup": "{:,.1f}x", "ci_low": "{:,.1f}", "ci_high": "{:,.1f}"})
    """)
    nb.code("""
    d = summary.sort_values("speedup").reset_index(drop=True)
    fig, ax = plt.subplots(figsize=(9.2, 6.8))
    col = {"L": C.OKABE["blue"], "M": C.OKABE["sky"], "S": C.OKABE["grey"], "N": C.OKABE["purple"]}
    fmtx = lambda v: f"{v:,.0f}x" if v >= 10 else f"{v:.1f}x"
    for i, r in d.iterrows():
        c = col[r["gain_class"][0]]
        ax.hlines(i, 1, r["speedup"], color=c, lw=2.2, alpha=0.5)
        ax.errorbar(r["speedup"], i, xerr=[[r["speedup"] - r["ci_low"]], [r["ci_high"] - r["speedup"]]], fmt="o", ms=8, color=c, ecolor="black", elinewidth=0.9, capsize=2)
        lab = fmtx(r["speedup"]) + (" *" if r["has_correctness_finding"] else "")
        if r["speedup"] >= 1:
            ax.annotate(lab, (r["ci_high"], i), xytext=(8, 0), textcoords="offset points", va="center", fontsize=9)
        else:
            ax.annotate(lab, (r["ci_low"], i), xytext=(-8, 0), textcoords="offset points", va="center", ha="right", fontsize=9)
    ax.set_yticks(range(len(d))); ax.set_yticklabels(d["pattern"]); ax.set_ylim(-0.7, len(d) - 0.3)
    ax.set_xscale("log"); ax.axvline(1, color="black", lw=0.9)
    ax.set_xlim(min(0.05, d["ci_low"].min() / 5), d["ci_high"].max() * 20)
    ax.set_xlabel("Speed-up, naive / recommended (log scale; below 1 = recommended slower)"); ax.grid(axis="y", visible=False)
    ax.set_title("Speed-up by code pattern (95% interval)", loc="left")
    handles = [plt.Line2D([], [], marker="o", ls="", ms=8, color=col[k]) for k in "LMSN"] + [plt.Line2D([], [], ls="", marker="$*$", ms=8, color="black")]
    ax.legend(handles, ["10x or more", "2x to 10x", "1.2x to 2x", "below 1.2x", "correctness finding"], title="Gain class (lower bound)", loc="lower right", fontsize=8, title_fontsize=8, frameon=True)
    viz.save(fig, "14_pattern_scorecard")
    """)
    nb.md("### 4. Benchmark tables")
    nb.code("""
    bench_out = bench_df.copy()
    bench_out["pattern"] = bench_out["pattern_no"].map(lambda p: f"{p:02d} {C.PATTERN_NAMES[p]}")
    bench_out["pillar"] = bench_out["pattern_no"].map(C.PILLARS)
    bench_out["variant_type_sort"] = bench_out["variant_type"].map({"naive": 1, "tuned": 2, "alt": 3})
    bench_out["engine_sort"] = bench_out["engine"].map({"SQLite": 1, "DuckDB": 2})
    bench_out["row_id"] = range(1, len(bench_out) + 1)
    bench_out["result_match"] = bench_out["result_match"].map({True: "Same result", False: "Different result"}).fillna("Not compared")
    bench_out.to_csv(C.OUT / "benchmark_results.csv", index=False, encoding="utf-8")
    runs_df.to_csv(C.OUT / "benchmark_runs.csv", index=False, encoding="utf-8")
    sc = res_df[res_df["result_set"] == "scaling_curve"].rename(columns={"item": "n_rows", "series": "access_path", "value": "median_ms", "series_sort": "access_path_sort"})[["access_path", "access_path_sort", "n_rows", "median_ms"]]
    ex = res_df[res_df["result_set"] == "scaling_exponent"].pivot_table(index="item", columns="series", values="value", aggfunc="first").rename(columns={"slope": "scaling_exponent", "ci_low": "exponent_ci_low", "ci_high": "exponent_ci_high"})
    sc = sc.merge(ex, left_on="access_path", right_index=True, how="left")
    sc["n_rows"] = sc["n_rows"].astype(int)
    sc.to_csv(C.OUT / "scaling_curves.csv", index=False, encoding="utf-8")
    print(f"benchmark_results {len(bench_out):,} rows | benchmark_runs {len(runs_df):,} rows | scaling_curves {len(sc)} rows")
    bench_out["result_match"].value_counts().to_frame("variants")
    """)
    nb.md("### 5. Analytics results (long table) and the sort-order rule")
    nb.code("""
    res = res_df[~res_df["result_set"].isin(["pattern_headline"])].copy()
    # exactly one sort order per item text and per series text within a result set
    for col_, sort_ in (("item", "item_sort"), ("series", "series_sort")):
        first = res.groupby(["result_set", col_], sort=False).cumcount() == 0
        order = res[first].groupby("result_set").cumcount() + 1
        fallback = dict(zip(zip(res.loc[first, "result_set"], res.loc[first, col_]), order))
        given = res.groupby(["result_set", col_])[sort_].transform("first")
        res[sort_] = given.where(given.notna(), [fallback[k] for k in zip(res["result_set"], res[col_])]).astype(int)
        # if two different texts share a sort value that is fine; one text with two sort values is not
        assert (res.groupby(["result_set", col_])[sort_].nunique() == 1).all()
    res["item_key"] = res["result_set"] + " | " + res["item"]          # unique text per (result set, item) for sort-by-column
    res["series_key"] = res["result_set"] + " | " + res["series"]
    res.to_csv(C.OUT / "analytics_results.csv", index=False, encoding="utf-8")
    sets = res.groupby("result_set").agg(points=("value", "size"), items=("item", "nunique"), series=("series", "nunique"), notebook=("notebook", "first")).reset_index().sort_values(["notebook", "result_set"])
    sets
    """)
    nb.md("### 6. Output dictionary and manifest")
    nb.code("""
    DOC = {
        "benchmark_results.csv": "One row per query variant, engine and data size: median runtime, interquartile range, result-equivalence flag, plan type.",
        "benchmark_runs.csv": "One row per individual timed run behind benchmark_results.csv.",
        "pattern_summary.csv": "One row per code pattern (17): headline speed-up with interval, gain class, hypothesis verdicts, correctness finding, recommendation.",
        "hypothesis_results.csv": "One row per hypothesis (13): statement, decision rule, statistic, verdict, evidence.",
        "analytics_results.csv": "Long table of plotted points: result_set, item, series, value, sort orders, unit.",
        "scaling_curves.csv": "Median runtime by access path and table size, with the fitted scaling exponent.",
        "data_dictionary.csv": "Columns of the parquet layers and event tables (from notebook 01).",
    }
    recs = []
    for f, text in DOC.items():
        t = pd.read_csv(C.OUT / f)
        for c_ in t.columns:
            recs.append(dict(file=f, file_description=text, column=c_, dtype=str(t[c_].dtype), non_null=int(t[c_].notna().sum()), example=str(t[c_].dropna().iloc[0])[:60] if t[c_].notna().any() else ""))
    pd.DataFrame(recs).to_csv(C.OUT / "output_dictionary.csv", index=False, encoding="utf-8")
    man = io.manifest(C.OUT, "*.csv")
    img = io.manifest(C.IMG, "*.png", rows={p.name: 1 for p in C.IMG.glob("*.png")})
    print(f"{len(man)} CSV files in outputs\\\\_manifest.csv; {len(img)} figures in images\\\\_manifest.csv")
    man[man["file"].isin(DOC)]
    """)
    nb.md("## Conclusion")
    nb.code("""
    x1 = list(hyp["id"]) == [f"H{i}" for i in range(1, 14)]
    x2 = len(summary) == 17 and summary[["speedup", "ci_low", "ci_high"]].notna().all().all()
    x3 = bool((res.groupby(["result_set", "item"])["item_sort"].nunique() == 1).all() and (res.groupby(["result_set", "series"])["series_sort"].nunique() == 1).all())
    x4 = all((C.OUT / f).exists() for f in DOC) and set(DOC) <= set(man["file"])
    checks = pd.DataFrame([("X1", "13 hypotheses, one verdict each", x1), ("X2", "17 patterns with a headline speed-up and interval", x2),
                           ("X3", "One sort order per item and series text", x3), ("X4", "Exports written and listed in the manifest", x4)], columns=["check", "rule", "passed"])
    assert checks["passed"].all()
    for _, c_ in checks.iterrows():
        B.result("export_checks", c_["check"], "passed", int(c_["passed"]))
    display(checks)
    hyp[["id", "statement", "verdict"]].style.apply(lambda s: ["font-weight: bold"] * len(s), subset=["verdict"])
    """)
    nb.md("""
    The exports are complete and structurally valid. The hypothesis register above is the single list of verdicts for the solution; the scorecard chart ranks the 17 patterns by
    measured speed-up and marks those where the faster form also changed the answer.

    ## Recommendations
    * Load the five hand-over files into Power BI through one folder parameter (Phase 4); relate `benchmark_results` and `pattern_summary` to the `Pattern` table on `pattern_no`.
    * Sort `item` by `item_sort` and `series` by `series_sort` within a result set; use `item_key` and `series_key` when a visual mixes result sets.
    * Read the scorecard with the correctness column: where a finding is listed, the first action is to fix the query's meaning, then its speed.

    **Data caveats.** Speed-ups are ratios measured on two embedded engines on one laptop. They rank the patterns and show orders of magnitude; they are not forecasts for SQL Server.
    Headline comparisons differ in table size and in whether an index is present, as each label states, so compare classes rather than exact multiples across patterns.
    """)
    nb.close()
    return nb
