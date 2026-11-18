# 14 Performance Is the Issue_ Using SQL Effectively

## Chapter concepts carried over from the source

- SQL performance is about scaling behavior and access paths, not just whether a query looks short or simple.

- Big-O notation is useful for reasoning about how runtime grows with data size, but practical performance also depends on memory, disks, caching, and parallelism.

- The same declarative SQL can be executed through very different physical plans such as scans, parallel scans, or index-driven lookups.

- Performance measurement is an evidence problem: repeated runs, cache effects, hardware context, concurrency, and execution plans all matter.

- Database engines are genuinely different, especially in how they optimize constructs such as common table expressions and distinct aggregation.

- Performance Improvement 101 in the chapter is mostly about avoiding unnecessary work: fewer tables, fewer columns, fewer rows, fewer deduplication steps, and earlier filtering.

- Indexes are the core practical performance tool in relational databases, with B-tree indexes being the primary focus for the analytical queries in this chapter.

- Index use is strongest when predicates are sargable: consistent types, no functions on indexed columns, and no arithmetic or implicit conversion that hides the raw value.

- Composite indexes must reflect how equality filters, range filters, grouping, sorting, and joins interact in the actual workload.

- OR conditions, naive anti-joins, row-multiplying joins, and COUNT(*) = 0 patterns often create avoidable performance problems that can be rewritten more effectively.

- Window functions are not only expressive; they often replace repeated correlated work with ordered set processing that scales much better.

- The chapter's larger lesson is that SQL tuning remains a form of data analysis: compare alternatives, inspect evidence, and match the physical strategy to the business question.




## Source coverage map

- Code Pattern 1 covers: Query Engines and Performance > Order Notation for Understanding Performance; Query Engines and Performance > A Simple Example > Performance of the Query.

- Code Pattern 2 covers: Query Engines and Performance > DATABASES REALLY ARE DIFFERENT.

- Code Pattern 3 covers: Query Engines and Performance > Performance Improvement 101.

- Code Pattern 4 covers: Using Indexes Effectively > What Are Indexes?; Using Indexes Effectively > Simple Examples of Indexes > Equality in a Where Clause; Using Indexes Effectively > Simple Examples of Indexes > Variations on the Theme of Equality.

- Code Pattern 5 covers: Using Indexes Effectively > Simple Examples of Indexes > ORDER BY; Using Indexes Effectively > Simple Examples of Indexes > Aggregation.

- Code Pattern 6 covers: Using Indexes Effectively > Limitations on Indexes; Using Indexes Effectively > THRASHING: WHEN INDEXES GO BAD.

- Code Pattern 7 covers: Using Indexes Effectively > Effectively Using Composite Indexes > Composite Indexes for a Query with One Table.

- Code Pattern 8 covers: Using Indexes Effectively > Effectively Using Composite Indexes > Composite Indexes for a Query with Joins.

- Code Pattern 9 covers: When OR Is a Bad Thing > Sometimes UNION ALL Is Better Than OR; When OR Is a Bad Thing > Sometimes LEFT OUTER JOIN Is Better Than OR; When OR Is a Bad Thing > Sometimes Multiple Conditional Expressions Are Better.

- Code Pattern 10 covers: Pros and Cons: Different Ways of Expressing the Same Thing > What States Are Not Recognized in Orders?.

- Code Pattern 11 covers: Pros and Cons: Different Ways of Expressing the Same Thing > A GROUP BY Conundrum.

- Code Pattern 12 covers: Pros and Cons: Different Ways of Expressing the Same Thing > Be Careful With COUNT(*) = 0.

- Code Pattern 13 covers: Window Functions > Where Window Functions Are Appropriate.

- Code Pattern 14 covers: Window Functions > Clever Use of Window Functions > Number of Active Subscribers.

- Code Pattern 15 covers: Window Functions > Clever Use of Window Functions > Number of Active Households with a Twist.

- Code Pattern 16 covers: Window Functions > Clever Use of Window Functions > Number of Maximum Prices.

- Code Pattern 17 covers: Window Functions > Clever Use of Window Functions > Most Recent Holiday.





## Code Pattern 1: Order Growth And Access Paths

### Research question

- How should query performance be described as data volume grows?

- Why can two very small-looking SQL statements behave very differently at scale?

### Source-backed commentary

- The chapter starts by framing SQL performance in terms of complexity and access paths rather than just raw elapsed time.

- `TOP 1` without an `ORDER BY` is an illustrative "constant-time-ish" example, not a deterministic business query.

- The `MAX()` example introduces the central idea of the chapter: the same declarative SQL can be executed as a full scan, a parallel scan, or an index lookup.

- In SQL Server, understanding the execution plan matters more than judging a query only by how short it looks.

### Adaptation note

- The source uses hypothetical tables `t` and `table t`; the executable notebook maps the same ideas onto `OrderLines` so the patterns run against SQLBook.

### Code block 1

Illustrative example of a query that can stop after very little work.

```sql

SELECT TOP 1 ol.*
FROM OrderLines ol;

```

### Code block 2

Simple aggregate whose performance depends heavily on the access path chosen by the optimizer.

```sql

SELECT MAX(ol.TotalPrice) AS max_totalprice
FROM OrderLines ol;

```

### Python analytical workflows

- Benchmark the same query over increasing table sizes and fit a log-log regression to estimate how runtime scales with `n`.

- Compare actual execution plans, logical reads, and CPU time for scan-based versus index-based versions of the same query.

- Build a simple complexity simulation in Python to contrast `O(1)`, `O(n)`, and `O(n log n)` growth curves.




## Code Pattern 2: Engine Differences And CTE Optimization

### Research question

- When does a CTE help readability but risk worse performance?

- How do engine-specific optimizer choices affect `COUNT(DISTINCT)` and derived expressions?

### Source-backed commentary

- The author is warning that logically equivalent SQL can be optimized differently across database engines.

- Non-recursive CTEs are often inlined in SQL Server, but the chapter emphasizes that not every engine treats them the same way.

- The recency example is about whether the optimizer can push filters into the base table access path rather than materializing intermediate results.

- The `COUNT(DISTINCT PaymentType)` example reminds us that distinct aggregation is often sort-heavy or hash-heavy and therefore performance-sensitive.

- The chapter's printed "equivalent" version uses the alias `recency` in the `WHERE` clause; that is not valid at the same query level in SQL Server, so the SQL Server-safe rewrite repeats the expression.

### Adaptation note

- The chapter uses `GETDATE()` for recency, but SQLBook orders end in 2016. The notebook uses `CAST('2016-10-01' AS date)` as a stable reference date so the recency filters return informative output.

### Code block 1

CTE version of a recency filter over `Orders`.

```sql

WITH o AS (
    SELECT
        o.*,
        DATEDIFF(day, o.OrderDate, CAST('2016-10-01' AS date)) AS recency
    FROM Orders o
)
SELECT o.*
FROM o
WHERE recency < 100
  AND State = 'FL';

```

### Code block 2

SQL Server-safe rewrite of the author's substitution example.

```sql

SELECT
    o.*,
    DATEDIFF(day, o.OrderDate, CAST('2016-10-01' AS date)) AS recency
FROM Orders o
WHERE DATEDIFF(day, o.OrderDate, CAST('2016-10-01' AS date)) < 100
  AND State = 'FL';

```

### Code block 3

Distinct-count aggregation whose implementation can vary substantially by engine.

```sql

SELECT OrderDate, COUNT(DISTINCT PaymentType)
FROM Orders
GROUP BY OrderDate;

```

### Python analytical workflows

- Run A/B benchmarks for CTEs, derived tables, and temp-table rewrites of the same logic.

- Profile cardinality by `OrderDate` and `PaymentType` to estimate where `COUNT(DISTINCT)` may spill or sort heavily.

- Compare execution plans under different indexes, especially on `OrderDate`, `State`, and `PaymentType`.




## Code Pattern 3: Performance Improvement 101

### Research question

- How much unnecessary work can simple SQL patterns create?

- Which generic query-writing heuristics usually improve performance before any indexing work begins?

### Source-backed commentary

- The join-to-count example shows that even a correct join can be wasteful if the second table contributes nothing to the answer.

- The `HAVING` versus `WHERE` example shows the value of filtering rows before aggregation rather than after it.

- This section also includes broader heuristics without dedicated code blocks: keep types consistent, avoid `DISTINCT` unless it is semantically required, prefer `UNION ALL` over `UNION` when deduplication is not needed, and use outer joins only when business logic actually requires them.

- The deeper point is that performance often improves when the SQL is closer to the real business question: fewer rows, fewer columns, fewer tables, and fewer unnecessary operators.

### Code block 1

Counts orders with an unnecessary join to `Customers`.

```sql

SELECT COUNT(*) AS NumOrders
FROM Orders o
JOIN Customers c
    ON o.CustomerId = c.CustomerId;

```

### Code block 2

The same business answer without the extra join.

```sql

SELECT COUNT(*) AS NumOrders
FROM Orders o;

```

### Code block 3

Filters states beginning with `A` after grouping, which usually means more work than necessary.

```sql

SELECT stab, COUNT(*)
FROM ZipCensus zc
GROUP BY stab
HAVING stab LIKE 'A%';

```

### Code block 4

Pushes the row filter down into `WHERE` before aggregation.

```sql

SELECT stab, COUNT(*)
FROM ZipCensus zc
WHERE stab LIKE 'A%'
GROUP BY stab;

```

### Python analytical workflows

- Build a query anti-pattern checklist and record elapsed time, CPU time, and logical reads before and after each rewrite.

- Compare row counts at each pipeline stage to quantify how much extra work late filtering creates.

- Use plan-shape audits to flag unnecessary joins, unnecessary deduplication, and late aggregation filters in a query library.








## Code Pattern 4: Index Creation And Basic Equality Access

### Research question

- How are indexes created, and what basic query patterns can use them effectively?

- When can a single-column index support equality, range, and index-only work?

### Source-backed commentary

- The author first introduces index syntax and then moves immediately into B-tree behavior, because B-tree indexes are the main performance tool for ordinary analytical SQL.

- Equality on an indexed column is the simplest and strongest case for index usage.

- When a second predicate references a non-indexed column, SQL Server can still seek on the indexed part and apply the rest as a residual filter.

- If the query only needs counts or only references indexed columns, the optimizer may be able to answer it from the index alone.

- The final fragment in this pattern shows that B-tree indexes also support `>`, `BETWEEN`, and `IN`, not just `=`.

### Adaptation note

- The source includes generic DDL templates and predicate fragments. The notebook demonstrates the same ideas with safe temp-table indexes and executable range-count queries instead of modifying the base SQLBook schema.

### Code block 1

Generic index creation syntax from the chapter.

```sql

SET NOCOUNT ON;
IF OBJECT_ID('tempdb..#idx_generic') IS NOT NULL DROP TABLE #idx_generic;
SELECT TOP (1000)
    OrderLineId,
    OrderId,
    TotalPrice,
    NumUnits
INTO #idx_generic
FROM OrderLines;
CREATE INDEX idx_generic_orderid ON #idx_generic(OrderId);
SELECT
    i.name AS index_name,
    STRING_AGG(c.name, ', ') WITHIN GROUP (ORDER BY ic.key_ordinal) AS indexed_columns
FROM tempdb.sys.indexes i
JOIN tempdb.sys.index_columns ic
    ON i.object_id = ic.object_id
   AND i.index_id = ic.index_id
JOIN tempdb.sys.columns c
    ON ic.object_id = c.object_id
   AND ic.column_id = c.column_id
WHERE i.object_id = OBJECT_ID('tempdb..#idx_generic')
  AND i.name = 'idx_generic_orderid'
GROUP BY i.name;

```

### Code block 2

Creates an index on the foreign key from `OrderLines` to `Orders`.

```sql

SET NOCOUNT ON;
IF OBJECT_ID('tempdb..#idx_orderid_demo') IS NOT NULL DROP TABLE #idx_orderid_demo;
SELECT TOP (1000)
    OrderLineId,
    OrderId,
    TotalPrice,
    NumUnits
INTO #idx_orderid_demo
FROM OrderLines;
CREATE INDEX idx_OrderLines_OrderId ON #idx_orderid_demo(OrderId);
SELECT
    i.name AS index_name,
    c.name AS indexed_column
FROM tempdb.sys.indexes i
JOIN tempdb.sys.index_columns ic
    ON i.object_id = ic.object_id
   AND i.index_id = ic.index_id
JOIN tempdb.sys.columns c
    ON ic.object_id = c.object_id
   AND ic.column_id = c.column_id
WHERE i.object_id = OBJECT_ID('tempdb..#idx_orderid_demo')
  AND i.name = 'idx_OrderLines_OrderId';

```

### Code block 3

Creates an index on `TotalPrice` for later equality, range, sort, and aggregate examples.

```sql

SET NOCOUNT ON;
IF OBJECT_ID('tempdb..#idx_totalprice_demo') IS NOT NULL DROP TABLE #idx_totalprice_demo;
SELECT TOP (1000)
    OrderLineId,
    OrderId,
    TotalPrice,
    NumUnits
INTO #idx_totalprice_demo
FROM OrderLines;
CREATE INDEX idx_OrderLines_TotalPrice ON #idx_totalprice_demo(TotalPrice);
SELECT
    i.name AS index_name,
    c.name AS indexed_column
FROM tempdb.sys.indexes i
JOIN tempdb.sys.index_columns ic
    ON i.object_id = ic.object_id
   AND i.index_id = ic.index_id
JOIN tempdb.sys.columns c
    ON ic.object_id = c.object_id
   AND ic.column_id = c.column_id
WHERE i.object_id = OBJECT_ID('tempdb..#idx_totalprice_demo')
  AND i.name = 'idx_OrderLines_TotalPrice';

```

### Code block 4

Simple equality predicate on an indexed column.

```sql

SELECT TOP 1 ol.*
FROM OrderLines ol
WHERE ol.TotalPrice = 0;

```

### Code block 5

Same equality predicate without `TOP`, showing the general seek pattern more explicitly.

```sql

SELECT ol.*
FROM OrderLines ol
WHERE ol.TotalPrice = 0;

```

### Code block 6

Adds a second predicate that may be evaluated after the seek.

```sql

SELECT ol.*
FROM OrderLines ol
WHERE ol.TotalPrice = 0
  AND ol.NumUnits > 1;

```

### Code block 7

Index-only style counting pattern over the indexed key.

```sql

SELECT COUNT(*)
FROM OrderLines ol
WHERE ol.TotalPrice = 0;

```

### Code block 8

Predicate fragments that are also compatible with B-tree navigation.

```sql

SELECT
    SUM(CASE WHEN TotalPrice > 0 THEN 1 ELSE 0 END) AS gt_zero_rows,
    SUM(CASE WHEN TotalPrice BETWEEN 100 AND 200 THEN 1 ELSE 0 END) AS between_100_200_rows,
    SUM(CASE WHEN TotalPrice IN (0, 20, 100) THEN 1 ELSE 0 END) AS in_list_rows
FROM OrderLines;

```

### Python analytical workflows

- Profile value distributions and selectivity histograms for `TotalPrice` to estimate when a seek stops being attractive.

- Compare scan, seek-plus-lookup, and index-only plans across low-, medium-, and high-selectivity values.

- Build a break-even chart for equality and range predicates using logical reads and elapsed time.





## Code Pattern 5: Index Support For Ordering And Aggregation

### Research question

- How can indexes help `ORDER BY`, `TOP`, `WITH TIES`, `GROUP BY`, and `MIN`/`MAX` queries?

- When does ordered access avoid a separate sort or full scan?

### Source-backed commentary

- Ordered indexes are useful not only for filtering but also for top-N retrieval and ordered aggregates.

- `TOP ... ORDER BY` is often much faster when the engine can walk an index from one end rather than sorting a large intermediate result.

- `WITH TIES` extends the same idea to include all rows sharing the boundary value.

- Grouping by an indexed key can allow streaming aggregation, and `MIN`/`MAX` can often be answered from the edge of the index structure.

### Code block 1

Fetches the two highest-priced order lines.

```sql

SELECT TOP 2 ol.*
FROM OrderLines ol
ORDER BY ol.TotalPrice DESC;

```

### Code block 2

Subquery approach for returning all rows tied at the top two prices.

```sql

SELECT ol.*
FROM OrderLines ol
WHERE ol.TotalPrice IN (
    SELECT TOP 2 ol.TotalPrice
    FROM OrderLines ol
    ORDER BY ol.TotalPrice DESC
);

```

### Code block 3

SQL Server's more direct syntax for the same tie-aware logic.

```sql

SELECT TOP 2 WITH TIES ol.*
FROM OrderLines ol
ORDER BY ol.TotalPrice DESC;

```

### Code block 4

Lowest non-free order lines, again using ordered access.

```sql

SELECT TOP 1 WITH TIES ol.*
FROM OrderLines ol
WHERE ol.TotalPrice > 0
ORDER BY ol.TotalPrice ASC;

```

### Code block 5

Aggregation by the indexed key.

```sql

SELECT ol.TotalPrice, COUNT(*)
FROM OrderLines ol
GROUP BY ol.TotalPrice;

```

### Code block 6

Simple aggregate that can often be answered from the first leaf entries of the index.

```sql

SELECT MIN(ol.TotalPrice)
FROM OrderLines ol;

```

### Python analytical workflows

- Compare top-k latency as `k` increases to see where index walking stops outperforming sorting.

- Measure tie frequency to decide whether `WITH TIES` materially changes row counts and runtime.

- Use group-cardinality analysis to evaluate when streaming aggregation on an ordered index is likely to help.

## Code Pattern 6: Sargability Limits And Index Thrashing

### Research question

- Which transformations make predicates non-sargable and therefore harder to optimize with indexes?

- When can using an index actually be slower than scanning and sorting?

### Source-backed commentary

- This section is a classic sargability checklist: do not wrap indexed columns in functions, do not force type conversions on them, and avoid arithmetic on them in `WHERE`.

- The `LIKE 'Q%'` example is meant to contrast a sargable prefix predicate with a non-sargable function call.

- The date example is intended to show a range predicate that leaves the column untouched; however, the printed chapter fragment appears inconsistent for a literal "today" filter. In SQL Server, the usual "today" pattern is `dte >= CAST(GETDATE() AS DATE) AND dte < DATEADD(day, 1, CAST(GETDATE() AS DATE))`.

- The final example introduces "thrashing": an index can be a bad choice when it causes too many random lookups or when a scan-plus-sort is cheaper.

### Adaptation note

- Several source examples are predicate fragments rather than full queries. The notebook wraps them in executable SQL Server demos so the row counts and comparisons can be inspected directly.

### Code block 1

Non-sargable date predicate because the indexed column is wrapped in `CAST()`.

```sql

SET NOCOUNT ON;
IF OBJECT_ID('tempdb..#date_demo') IS NOT NULL DROP TABLE #date_demo;
SELECT TOP (5000)
    CAST(OrderDate AS datetime2) AS dte
INTO #date_demo
FROM Orders
ORDER BY OrderDate DESC;
CREATE INDEX idx_date_demo_dte ON #date_demo(dte);
SELECT COUNT(*) AS rows_today
FROM #date_demo
WHERE CAST(dte AS date) = CAST('2016-09-20' AS date);

```

### Code block 2

Range-style rewrite intended to preserve index use by leaving the column bare.

```sql

SET NOCOUNT ON;
IF OBJECT_ID('tempdb..#date_demo') IS NOT NULL DROP TABLE #date_demo;
SELECT TOP (5000)
    CAST(OrderDate AS datetime2) AS dte
INTO #date_demo
FROM Orders
ORDER BY OrderDate DESC;
CREATE INDEX idx_date_demo_dte ON #date_demo(dte);
SELECT COUNT(*) AS rows_today
FROM #date_demo
WHERE dte < CAST('2016-09-21' AS date)
  AND dte >= CAST('2016-09-20' AS date);

```

### Code block 3

Prefix search that can usually use an index, contrasted with a function call that usually cannot.

```sql

SELECT
    SUM(CASE WHEN County LIKE 'Q%' THEN 1 ELSE 0 END) AS like_prefix_rows,
    SUM(CASE WHEN LEFT(County, 1) = 'Q' THEN 1 ELSE 0 END) AS left_prefix_rows
FROM ZipCensus;

```

### Code block 4

Examples of arithmetic and implicit conversion interfering with index use.

```sql

SELECT
    SUM(CASE WHEN TotalPrice + 0 = 0 THEN 1 ELSE 0 END) AS arithmetic_rows,
    SUM(CASE WHEN TotalPrice = '0' THEN 1 ELSE 0 END) AS implicit_conversion_rows
FROM OrderLines;

```

### Code block 5

Query used to discuss when an index-based access path can become worse than scanning.

```sql

SELECT TOP 50 ol.*
FROM OrderLines ol
ORDER BY ol.TotalPrice DESC;

```

### Python analytical workflows

- Run a sargability audit that compares function-on-column predicates with constant-on-column rewrites.

- Benchmark scan-versus-seek crossover points as selectivity changes.

- Build a read-versus-write tradeoff matrix for candidate indexes to identify likely thrashing scenarios.

## Code Pattern 7: Composite Indexes On A Single Table

### Research question

- How should composite index order reflect equality filters, range filters, grouping, and sorting on a single table?

- How does that logic extend to more analytical SQL with nested aggregation?

### Source-backed commentary

- Composite indexes work best when their leading columns match the most selective or most structurally important predicates.

- If both conditions are equality conditions, multiple index orders can work reasonably well; once a range condition appears, leading-column order matters much more.

- For grouped queries, putting the filtering columns first and the grouping columns next often creates a more optimizer-friendly access path.

- For sort-heavy queries, index order has to match both the `WHERE` clause and the `ORDER BY` clause to avoid extra work.

- The more complex `Subscribers` query reinforces the same principle: in SQL Server, start with the hard filter (`StartDate`) and then the grouping key (`Market`) rather than trying to index every expression directly.

### Code block 1

Equality conditions on two columns of the same table.

```sql

SELECT ol.*
FROM OrderLines ol
WHERE ol.TotalPrice = 0
  AND ol.NumUnits = 2;

```

### Code block 2

Range condition on the second predicate changes which composite order is best.

```sql

SELECT ol.*
FROM OrderLines ol
WHERE ol.TotalPrice = 0
  AND ol.NumUnits >= 2;

```

### Code block 3

Grouping by `TotalPrice` on the same table.

```sql

SELECT ol.TotalPrice, COUNT(*)
FROM OrderLines ol
GROUP BY ol.TotalPrice;

```

### Code block 4

Filter first, then group by `NumUnits`.

```sql

SELECT ol.NumUnits, COUNT(*)
FROM OrderLines ol
WHERE ol.TotalPrice = 0
GROUP BY ol.NumUnits;

```

### Code block 5

Range filter weakens the benefit of carrying grouping order through the index.

```sql

SELECT ol.NumUnits, COUNT(*)
FROM OrderLines ol
WHERE ol.TotalPrice > 0
GROUP BY ol.NumUnits;

```

### Code block 6

Filter plus descending sort on another column.

```sql

SELECT ol.*
FROM OrderLines ol
WHERE ol.TotalPrice = 0
ORDER BY ol.NumUnits DESC;

```

### Code block 7

Similar shape, but the range filter changes the index design pressure.

```sql

SELECT ol.*
FROM OrderLines ol
WHERE ol.TotalPrice > 0
ORDER BY ol.NumUnits DESC;

```

### Code block 8

More complex analytical query whose likely useful composite keys start with `StartDate` and then `Market`.

```sql

SELECT Market,
       stoprate - 1.96 * stderr AS conflower,
       stoprate + 1.96 * stderr AS confupper,
       stoprate,
       stderr,
       numstarts,
       numstops
FROM (
    SELECT Market,
           SQRT(stoprate * (1 - stoprate) / numstarts) AS stderr,
           stoprate,
           numstarts,
           numstops
    FROM (
        SELECT Market,
               COUNT(*) AS numstarts,
               SUM(CASE WHEN StopType IS NOT NULL THEN 1 ELSE 0 END) AS numstops,
               AVG(CASE WHEN StopType IS NOT NULL THEN 1.0 ELSE 0 END) AS stoprate
        FROM Subscribers
        WHERE StartDate IN ('2005-12-26')
        GROUP BY Market
    ) s
) s;

```

### Python analytical workflows

- Build a candidate-index matrix that scores proposed composite keys against the query's filter, grouping, and ordering clauses.

- Use selectivity heatmaps for pairs of columns such as `TotalPrice` and `NumUnits`.

- Compare estimated versus actual row counts to see whether the chosen leading key aligns with real data distribution.

## Code Pattern 8: Composite Indexes Across Joins

### Research question

- How do composite indexes interact with joins?

- When one side of a join is selective, what should drive the plan?

### Source-backed commentary

- Equijoins can benefit from indexes on either or both sides; non-equi joins usually have fewer efficient index options.

- If the `WHERE` clause filters only table `A`, then `A` is a strong driving-table candidate.

- In SQL Server, that often means indexing the filtering column first and the join key second on the driving table.

- Multi-table analytical queries need a portfolio of indexes across the participating tables rather than a single "perfect" index.

### Adaptation note

- The source introduces generic tables `A` and `B`. The notebook maps those join-order ideas to `Orders` and `Customers` so the examples remain executable in SQLBook.

### Code block 1

Minimal equijoin pattern used to discuss join-driven index choices.

```sql

SELECT TOP 50 o.*, c.*
FROM Orders o
JOIN Customers c
    ON o.CustomerId = c.CustomerId;

```

### Code block 2

Join where filtering on `A.OtherCol` makes `A` the natural driving table.

```sql

SELECT TOP 50 o.*, c.*
FROM Orders o
JOIN Customers c
    ON o.CustomerId = c.CustomerId
WHERE o.State = 'MA';

```

### Code block 3

Three-table analytical query from an earlier chapter, revisited from an indexing perspective.

```sql

SELECT YEAR(o.OrderDate) AS yr,
       MONTH(o.OrderDate) AS mon,
       AVG(CASE WHEN p.GroupName = 'CALENDAR' AND p.FullPrice < 100
                THEN ol.UnitPrice END) AS avgcallt100,
       AVG(CASE WHEN p.GroupName = 'BOOK' AND p.FullPrice < 100
                THEN ol.UnitPrice END) AS avgbooklt100
FROM Orders o
JOIN OrderLines ol
    ON o.OrderId = ol.OrderId
JOIN Products p
    ON ol.ProductId = p.ProductId
WHERE p.GroupName IN ('CALENDAR', 'BOOK')
GROUP BY YEAR(o.OrderDate), MONTH(o.OrderDate)
ORDER BY yr, mon;

```

### Python analytical workflows

- Compare join order and runtime under different selectivity assumptions for `A.OtherCol` or `Products.GroupName`.

- Use join-cardinality diagnostics to identify where row multiplication is coming from.

- Evaluate alternative covering indexes on `Orders`, `OrderLines`, and `Products` using execution-plan comparisons.

## Code Pattern 9: Rewriting OR Conditions

### Research question

- When is `OR` harmless, and when does it break a potentially good index strategy?

- Which rewrites preserve selective access paths for more complicated `OR` logic?

### Source-backed commentary

- Simple `OR` conditions on a single indexed column are often manageable for the optimizer.

- The trouble starts when `OR` combines multiple multi-column conditions, especially across joins.

- Splitting a wide `OR` into `UNION ALL` branches often makes the access path clearer and more seek-friendly.

- `OR` inside a join predicate is another classic anti-pattern; splitting one join into two left joins can be much more indexable.

- The final example shows that even a logically tidy `OR` in a subquery may be better expressed as separate conditions if different columns are independently indexed.

### Code block 1

Simple same-column `OR` predicate.

```sql

SELECT o.*
FROM Orders o
WHERE State = 'MA'
   OR State = 'NY';

```

### Code block 2

Composite `OR` predicate over `(State, City)`.

```sql

SELECT o.*
FROM Orders o
WHERE (o.State = 'MA' AND o.City = 'BOSTON')
   OR (o.State = 'FL' AND o.City = 'MIAMI');

```

### Code block 3

Same idea, but now joined to `OrderLines` and filtered on positive prices.

```sql

SELECT ol.*
FROM Orders o
JOIN OrderLines ol
    ON o.OrderId = ol.OrderId
WHERE ((o.State = 'MA' AND o.City = 'BOSTON')
    OR (o.State = 'FL' AND o.City = 'MIAMI'))
  AND ol.TotalPrice > 0;

```

### Code block 4

`UNION ALL` rewrite that lets each branch use its own selective access path.

```sql

SELECT ol.*
FROM Orders o
JOIN OrderLines ol
    ON o.OrderId = ol.OrderId
WHERE o.State = 'MA'
  AND o.City = 'BOSTON'
  AND ol.TotalPrice > 0
UNION ALL
SELECT ol.*
FROM Orders o
JOIN OrderLines ol
    ON o.OrderId = ol.OrderId
WHERE o.State = 'FL'
  AND o.City = 'MIAMI'
  AND ol.TotalPrice > 0;

```

### Code block 5

Single join with an `OR` predicate across `ShipDate` and `BillDate`.

```sql

SELECT c.hol_national, ol.*
FROM OrderLines ol
JOIN Calendar c
    ON (ol.ShipDate = c.Date OR ol.BillDate = c.Date)
   AND c.hol_national <> '';

```

### Code block 6

Split-join rewrite using two `LEFT JOIN`s and a final filter.

```sql

SELECT COALESCE(cs.hol_national, cb.hol_national) AS hol_national, ol.*
FROM OrderLines ol
LEFT JOIN Calendar cs
    ON ol.ShipDate = cs.Date
   AND cs.hol_national <> ''
LEFT JOIN Calendar cb
    ON ol.BillDate = cb.Date
   AND cb.hol_national <> ''
WHERE cs.Date IS NOT NULL
   OR cb.Date IS NOT NULL;

```

### Code block 7

Subquery whose `OR` compares two different income columns.

```sql

SELECT o.*
FROM Orders o
WHERE o.ZipCode IN (
    SELECT zcta5
    FROM ZipCensus zc
    WHERE MedianHHInc > 250000
       OR MedianFamInc > 250000
);

```

### Code block 8

Equivalent logic expressed as separate subqueries.

```sql

SELECT *
FROM Orders o
WHERE o.ZipCode IN (
    SELECT zcta5
    FROM ZipCensus
    WHERE MedianHHInc > 250000
)
   OR o.ZipCode IN (
    SELECT zcta5
    FROM ZipCensus
    WHERE MedianFamInc > 250000
);

```

### Python analytical workflows

- Benchmark the original `OR` form against `UNION ALL` and split-join rewrites using the same parameter values.

- Measure duplicate risk before converting an `OR` query to `UNION ALL`.

- Profile branch selectivity so each rewritten branch can be indexed and tuned separately.

## Code Pattern 10: Anti-Joins For Unrecognized States

### Research question

- How do we find states in `Orders` that are not recognized in `ZipCensus`?

- Why do pre-distinct, anti-join, and `NOT EXISTS` rewrites outperform a naive anti-subquery?

### Source-backed commentary

- The naive `NOT IN` version has to consider every order row and is also vulnerable to `NULL` semantics in general SQL practice.

- Taking the distinct states from `Orders` first drastically reduces the size of the driving set.

- `NOT EXISTS` is the most robust anti-semi-join expression in SQL Server because it is both readable and optimizer-friendly.

- The `LEFT JOIN` version is logically equivalent when written carefully and is useful for understanding the relationship between anti-joins and set difference.

- The final pair of queries shows that the size of a logical intermediate result can often be reasoned about analytically instead of being physically materialized.

### Code block 1

Most obvious anti-reference query.

```sql

SELECT DISTINCT o.State
FROM Orders o
WHERE o.State NOT IN (
    SELECT stab
    FROM ZipCensus
);

```

### Code block 2

Reduces the driving set to distinct states before the anti-check.

```sql

SELECT o.State
FROM (
    SELECT DISTINCT o.State
    FROM Orders o
) o
WHERE o.State NOT IN (
    SELECT stab
    FROM ZipCensus
);

```

### Code block 3

`NOT EXISTS` version of the same logic.

```sql

SELECT o.State
FROM (
    SELECT DISTINCT o.State
    FROM Orders o
) o
WHERE NOT EXISTS (
    SELECT 1
    FROM ZipCensus zc
    WHERE zc.stab = o.State
);

```

### Code block 4

Anti-join expressed with `LEFT JOIN`.

```sql

SELECT o.State
FROM (
    SELECT DISTINCT o.State
    FROM Orders o
) o
LEFT JOIN (
    SELECT DISTINCT zc.stab
    FROM ZipCensus zc
) zc
    ON o.State = zc.stab
WHERE stab IS NULL;

```

### Code block 5

Less efficient `LEFT JOIN` form that starts from the full `Orders` table.

```sql

SELECT DISTINCT o.State
FROM Orders o
LEFT JOIN ZipCensus zc
    ON o.State = zc.stab
WHERE stab IS NULL;

```

### Code block 6

Counts the size of the logical intermediate result from the full left join.

```sql

SELECT COUNT(*)
FROM Orders o
LEFT JOIN ZipCensus zc
    ON o.State = zc.stab;

```

### Code block 7

Computes the same intermediate row count analytically from grouped counts.

```sql

SELECT SUM(os.cnt * COALESCE(zcs.cnt, 1))
FROM (
    SELECT o.State, COUNT(*) AS cnt
    FROM Orders o
    GROUP BY o.State
) os
LEFT JOIN (
    SELECT zc.stab, COUNT(*) AS cnt
    FROM ZipCensus zc
    GROUP BY zc.stab
) zcs
    ON os.State = zcs.stab;

```

### Python analytical workflows

- Treat the result as a domain-validation report and track invalid-reference categories over time.

- Compare cardinality of the full table versus the distinct driving set to quantify why the rewrite helps.

- Add null-safety tests so anti-join logic is validated under dirty reference data as well as clean data.

## Code Pattern 11: Group By Inflation And Pre-Aggregation

### Research question

- How do joins inflate counts and create misleading `GROUP BY` answers?

- When is pre-aggregation or a correlated subquery the better query shape?

### Source-backed commentary

- Joining `Orders` to `ZipCensus` on state duplicates rows before aggregation because each order matches multiple ZIP rows from the same state.

- `COUNT(DISTINCT)` fixes correctness but can be much more expensive than avoiding the duplication in the first place.

- Pre-aggregating one or both sides of the join often improves both correctness and performance.

- Correlated subqueries are not automatically bad; when the outer grouped result is already small, they can be perfectly reasonable.

- The final predicate fragment shows how a selective filter can make the correlated-subquery version even more attractive.

### Adaptation note

- The chapter includes a final selective `WHERE` fragment. The notebook turns that fragment into a complete correlated-subquery variant so its filtered behavior can be benchmarked.

### Code block 1

Naive grouped join that overcounts because of row multiplication.

```sql

SELECT o.State,
       COUNT(o.OrderId) AS NumOrders,
       COUNT(zc.zcta5) AS NumZip
FROM Orders o
LEFT JOIN ZipCensus zc
    ON zc.stab = o.State
GROUP BY o.State;

```

### Code block 2

Corrects the counts with `COUNT(DISTINCT)`.

```sql

SELECT o.State,
       COUNT(DISTINCT o.OrderId) AS NumOrders,
       COUNT(DISTINCT zc.zcta5) AS NumZip
FROM Orders o
LEFT JOIN ZipCensus zc
    ON zc.stab = o.State
GROUP BY o.State;

```

### Code block 3

Pre-aggregates `Orders` before the join.

```sql

SELECT o.State, o.NumOrders, COUNT(zc.zcta5) AS NumZips
FROM (
    SELECT o.State, COUNT(*) AS NumOrders
    FROM Orders o
    GROUP BY o.State
) o
LEFT JOIN ZipCensus zc
    ON zc.stab = o.State
GROUP BY o.State, o.NumOrders;

```

### Code block 4

Pre-aggregates both sides before joining.

```sql

SELECT o.State, o.NumOrders, COALESCE(zc.NumZips, 0) AS NumZips
FROM (
    SELECT o.State, COUNT(*) AS NumOrders
    FROM Orders o
    GROUP BY o.State
) o
LEFT JOIN (
    SELECT zc.stab, COUNT(*) AS NumZips
    FROM ZipCensus zc
    GROUP BY zc.stab
) zc
    ON zc.stab = o.State;

```

### Code block 5

Correlated subquery alternative that can work well when the grouped outer result is small.

```sql

SELECT o.State,
       COUNT(*) AS NumOrders,
       (
           SELECT COUNT(*)
           FROM ZipCensus zc
           WHERE zc.stab = o.State
       ) AS NumZips
FROM Orders o
GROUP BY o.State;

```

### Code block 6

Selective filter that makes the correlated-subquery approach even cheaper.

```sql

SELECT o.State,
       COUNT(*) AS NumOrders,
       (
           SELECT COUNT(*)
           FROM ZipCensus zc
           WHERE zc.stab = o.State
       ) AS NumZips
FROM Orders o
WHERE o.State LIKE 'N%'
GROUP BY o.State;

```

### Python analytical workflows

- Compute duplication factors before and after the join to quantify overcount risk.

- Build reconciliation checks that compare naive counts, distinct counts, and pre-aggregated counts.

- Benchmark grouped-query shapes separately for broad scans and highly selective subsets.

## Code Pattern 12: Zero-Count Anti-Existence Queries

### Research question

- What is the efficient SQL pattern for "find states with zero orders containing the most popular product"?

- Why is `COUNT(*) = 0` usually the wrong test for absence?

### Source-backed commentary

- The chapter's main lesson is that counting everything just to learn "none exist" is wasted work.

- `NOT EXISTS` is better because the engine can stop at the first match.

- Join-and-aggregate rewrites are valid but often do more work than an anti-semi-join.

- The source export appears to contain a typo (`MostPouplar`) and omits a closing parenthesis in the `NOT EXISTS` example; the corrected SQL below preserves the intended logic.

### Code block 1

Naive pattern that counts matching rows for each order and compares the count to zero.

```sql

WITH MostPopular AS (
    SELECT TOP 1 ProductId
    FROM OrderLines ol
    GROUP BY ProductId
    ORDER BY COUNT(*) DESC, ProductId DESC
)
SELECT DISTINCT o.State
FROM Orders o
WHERE (
    SELECT COUNT(*)
    FROM OrderLines ol
    WHERE o.OrderId = ol.OrderId
      AND ol.ProductId IN (
          SELECT p.ProductId
          FROM MostPopular p
      )
) = 0;

```

### Code block 2

Preferred anti-existence pattern.

```sql

WITH MostPop AS (
    SELECT TOP 1 ProductId
    FROM OrderLines ol
    GROUP BY ProductId
    ORDER BY COUNT(*) DESC, ProductId
)
SELECT DISTINCT o.State
FROM Orders o
WHERE NOT EXISTS (
    SELECT 1
    FROM OrderLines ol
    WHERE o.OrderId = ol.OrderId
      AND ol.ProductId IN (
          SELECT p.ProductId
          FROM MostPop p
      )
);

```

### Code block 3

Aggregation-and-join version of the same business question.

```sql

WITH MostPopular AS (
    SELECT TOP 1 ProductId
    FROM OrderLines ol
    GROUP BY ProductId
    ORDER BY COUNT(*) DESC, ProductId
)
SELECT o.State
FROM Orders o
JOIN OrderLines ol
    ON o.OrderId = ol.OrderId
LEFT JOIN MostPopular p
    ON p.ProductId = ol.ProductId
GROUP BY State
HAVING COUNT(p.ProductId) = 0;

```

### Code block 4

Variant that first isolates only orders containing the most popular product and then anti-joins against them.

```sql

WITH MostPopular AS (
    SELECT TOP 1 ProductId
    FROM OrderLines ol
    GROUP BY ProductId
    ORDER BY COUNT(*) DESC, ProductId
)
SELECT o.State
FROM Orders o
LEFT JOIN (
    SELECT ol.OrderId
    FROM OrderLines ol
    JOIN MostPopular p
        ON p.ProductId = ol.ProductId
) ol
    ON o.OrderId = ol.OrderId
GROUP BY o.State
HAVING MAX(ol.OrderId) IS NULL;

```

### Python analytical workflows

- Compare anti-existence plans with aggregation-based plans using logical reads and runtime.

- Build a state-by-product exclusion matrix to generalize the pattern to more than one product.

- Measure early-exit behavior by testing popular versus rare products.

## Code Pattern 13: Window Shares By State

### Research question

- How do we compute each ZIP code's share of its state's population?

- When is a window function cleaner than a join to a derived aggregate?

### Source-backed commentary

- The author is using a very common analytic problem to show where window functions shine.

- The join-to-state-total version works, but it needs an extra aggregation layer and an extra join.

- The window-function version keeps the row-level detail while still using the partition total.

- For SQL Server, this pattern is often the cleanest way to normalize each row by a group total.

### Code block 1

Join-based approach using a derived state-total table.

```sql

SELECT zc.zcta5, zc.TotPop / s.StatePop
FROM ZipCensus zc
JOIN (
    SELECT zc.Stab, SUM(1.0 * zc.TotPop) AS StatePop
    FROM ZipCensus zc
    GROUP BY zc.Stab
) s
    ON zc.Stab = s.Stab;

```

### Code block 2

Window-function rewrite that keeps the same row-level output.

```sql

SELECT zc.zcta5,
       zc.TotPop * 1.0 / SUM(zc.TotPop) OVER (PARTITION BY zc.Stab)
FROM ZipCensus zc;

```

### Python analytical workflows

- Build state-share charts, Lorenz-style concentration plots, or top-ZIP concentration summaries.

- Detect outlier ZIP codes whose population share is unusually large for their state.

- Use the normalized shares as features in downstream clustering or regional segmentation work.

## Code Pattern 14: Active Subscribers By Day

### Research question

- How many subscribers are active on each day in a date range?

- Why can an event-based window solution beat a calendar-table correlated subquery?

### Source-backed commentary

- The calendar-table query is easy to read but expensive because it re-evaluates the active-subscriber condition for every day.

- The clever rewrite converts starts into `+1` events and stops into `-1` events, then uses a running sum.

- This is one of the chapter's strongest examples of SQL becoming both more expressive and more performant through window logic.

- The extra overlap filter trims away starts and stops that cannot affect the requested time window.

### Adaptation note

- The source's final overlap predicate is a fragment. The notebook turns it into a full query that counts the subscribers whose active interval intersects the reporting window.

### Code block 1

Calendar-based correlated counting approach.

```sql

SELECT c.date,
       (
           SELECT COUNT(*)
           FROM Subscribers s
           WHERE StartDate <= c.Date
             AND (StopDate > c.Date OR StopDate IS NULL)
       ) AS NumActives
FROM Calendar c
WHERE c.Date BETWEEN '2006-01-01' AND '2006-01-07';

```

### Code block 2

Event-table plus running-sum solution.

```sql

SELECT s.*
FROM (
    SELECT s.date,
           SUM(SUM(inc)) OVER (ORDER BY s.Date) AS NumActives
    FROM (
        SELECT StartDate AS date, 1 AS inc
        FROM Subscribers
        UNION ALL
        SELECT COALESCE(StopDate, '2006-12-31'), -1 AS inc
        FROM Subscribers
    ) s
    GROUP BY s.Date
) s
WHERE s.Date BETWEEN '2006-01-01' AND '2006-01-07';

```

### Code block 3

Filter to keep only rows whose active interval overlaps the requested period.

```sql

SELECT COUNT(*) AS overlapping_subscribers
FROM Subscribers
WHERE StartDate <= '2006-01-07'
  AND (StopDate >= '2006-01-01' OR StopDate IS NULL);

```

### Python analytical workflows

- Turn the daily active counts into a retention or subscriber-base time series.

- Decompose the active-base movement into start events versus stop events.

- Use the event table as input for forecasting, changepoint detection, or anomaly detection.

## Code Pattern 15: Active Households Over Rolling Windows

### Research question

- How can we count active households when activity is defined over a rolling 365-day window?

- How do we avoid double-counting households with multiple orders close together?

### Source-backed commentary

- The calendar-table distinct-count version is conceptually simple but expensive.

- The smarter version detects when a household enters and exits an "active" interval using `LAG()` and `LEAD()`.

- Once those entry and exit events are known, the same cumulative-sum trick from the subscriber example applies.

- This pattern is a strong example of SQL window functions replacing repeated date-range scans.

### Adaptation note

- The event-table rewrite is filtered back to the same seven-day reporting window as the calendar-based version so the two outputs are directly comparable in the notebook.

### Code block 1

Naive distinct-household count over a calendar table.

```sql

SELECT d.Date,
       (
           SELECT COUNT(DISTINCT c.HouseholdId)
           FROM Orders o
           JOIN Customers c
               ON o.CustomerId = c.CustomerId
           WHERE d.Date BETWEEN o.OrderDate AND DATEADD(day, 365, o.OrderDate)
       ) AS NumActives
FROM Calendar d
WHERE d.Date BETWEEN '2009-10-04' AND '2009-10-10';

```

### Code block 2

Window-function/event-interval rewrite.

```sql

WITH oc AS (
    SELECT
        o.*,
        c.HouseholdId,
        LAG(o.OrderDate) OVER (
            PARTITION BY c.HouseholdId
            ORDER BY o.OrderDate
        ) AS prev_OrderDate,
        LEAD(o.OrderDate) OVER (
            PARTITION BY c.HouseholdId
            ORDER BY o.OrderDate
        ) AS next_OrderDate
    FROM Orders o
    JOIN Customers c
        ON o.CustomerId = c.CustomerId
),
changes AS (
    SELECT oc.OrderDate AS thedate, 1 AS inc
    FROM oc
    WHERE prev_OrderDate IS NULL
       OR DATEADD(day, 365, prev_OrderDate) < oc.OrderDate
    UNION ALL
    SELECT DATEADD(day, 365, oc.OrderDate) AS thedate, -1 AS inc
    FROM oc
    WHERE next_OrderDate IS NULL
       OR DATEADD(day, -365, next_OrderDate) > oc.OrderDate
),
totals AS (
    SELECT
        thedate,
        SUM(inc) AS net_change,
        SUM(SUM(inc)) OVER (ORDER BY thedate) AS NumActives
    FROM changes
    GROUP BY thedate
)
SELECT *
FROM totals
WHERE thedate BETWEEN '2009-10-04' AND '2009-10-10'
ORDER BY thedate;

```

### Python analytical workflows

- Create rolling-active household dashboards and compare them with order-volume metrics.

- Validate interval construction by plotting entry and exit events for sample households.

- Use household active periods as features for churn, recency-frequency, or survival-style modeling.

## Code Pattern 16: Record-Setting Product Prices

### Research question

- On how many days does each product reach a new all-time maximum price?

- How can window functions turn a historical-max comparison into a change-detection problem?

### Source-backed commentary

- The correlated-subquery version asks, for each day, whether the day's price beats every earlier price for the same product.

- The window-function rewrite computes a cumulative maximum by product and date, then compares it with the previous cumulative maximum.

- This converts repeated "look back" work into a single ordered pass over each product's price history.

- The final grouped output is effectively a distribution of record-setting counts across products.

### Code block 1

Correlated-subquery solution for counting record-setting days.

```sql

SELECT ol.ProductId, COUNT(DISTINCT ol.ShipDate)
FROM OrderLines ol
WHERE ol.UnitPrice > (
    SELECT MAX(ol2.UnitPrice)
    FROM OrderLines ol2
    WHERE ol2.ProductId = ol.ProductId
      AND ol2.ShipDate < ol.ShipDate
)
GROUP BY ol.ProductId;

```

### Code block 2

Window-function solution using cumulative maximum and `LAG()`.

```sql

WITH ps AS (
    SELECT ProductId,
           ShipDate,
           MAX(MAX(UnitPrice)) OVER (
               PARTITION BY ProductId
               ORDER BY ShipDate
           ) AS maxup
    FROM OrderLines ol
    GROUP BY ProductId, ShipDate
)
SELECT cnt, COUNT(*), MIN(ProductId), MAX(ProductId)
FROM (
    SELECT ProductId, COUNT(*) AS cnt
    FROM (
        SELECT ps.*,
               LAG(maxup) OVER (
                   PARTITION BY ProductId
                   ORDER BY ShipDate
               ) AS prev_maxup
        FROM ps
    ) ps
    WHERE prev_maxup IS NULL
       OR prev_maxup <> maxup
    GROUP BY ProductId
) ps
GROUP BY cnt
ORDER BY cnt;

```

### Python analytical workflows

- Treat record-setting days as event data and study price-regime changes by product.

- Build empirical distributions of how often products reset their maximum prices.

- Feed record-event counts into anomaly detection or product-volatility scoring.

## Code Pattern 17: Most Recent Holiday Assignment

### Research question

- How do we assign each order the most recent national holiday before its order date?

- When is a window carry-forward strategy better than a correlated `TOP 1` lookup?

### Source-backed commentary

- The correlated `TOP 1` query is readable and often reasonable if the calendar table is small and well indexed.

- The window rewrite is conceptually richer: combine orders and holidays into one time-ordered stream, carry forward the latest holiday date, and then map the date back to the holiday name.

- This pattern is an example of converting a repeated lookup problem into ordered state propagation.

- The final query is longer than the correlated version, but it scales better when the correlated lookup would otherwise be repeated many times.

### Adaptation note

- The staged window-function rewrites are restricted to 2015 orders in the final notebook output so the intermediate tables stay readable while preserving the chapter's logic.

### Code block 1

Correlated lookup for the most recent national holiday.

```sql

SELECT o.OrderId,
       o.OrderDate,
       (
           SELECT TOP 1 c.HolidayName
           FROM Calendar c
           WHERE c.Date <= o.OrderDate
             AND c.HolidayType = 'national'
           ORDER BY c.Date DESC
       ) AS HolidayName
FROM Orders o
WHERE o.OrderDate BETWEEN '2015-01-01' AND '2015-12-31';

```

### Code block 2

First stage of the window rewrite: combine orders with holiday rows and carry forward the latest holiday date.

```sql

WITH oc AS (
    SELECT
        o.OrderId,
        o.OrderDate,
        NULL AS HolidayDate,
        NULL AS HolidayName
    FROM Orders o
    WHERE o.OrderDate BETWEEN '2015-01-01' AND '2015-12-31'
    UNION ALL
    SELECT
        NULL,
        [Date],
        [Date] AS HolidayDate,
        HolidayName
    FROM Calendar c
    WHERE c.HolidayType = 'national'
      AND c.Date <= '2015-12-31'
)
SELECT
    oc.OrderId,
    oc.OrderDate,
    MAX(oc.HolidayDate) OVER (ORDER BY oc.OrderDate, oc.OrderId) AS HolidayDate
FROM oc
WHERE oc.OrderId IS NOT NULL
ORDER BY oc.OrderDate, oc.OrderId;

```

### Code block 3

Second stage of the window rewrite: use the carried-forward date as a grouping key to recover the holiday name.

```sql

WITH oc AS (
    SELECT
        o.OrderId,
        o.OrderDate,
        NULL AS HolidayDate,
        NULL AS HolidayName
    FROM Orders o
    WHERE o.OrderDate BETWEEN '2015-01-01' AND '2015-12-31'
    UNION ALL
    SELECT
        NULL,
        [Date],
        [Date] AS HolidayDate,
        HolidayName
    FROM Calendar c
    WHERE c.HolidayType = 'national'
      AND c.Date <= '2015-12-31'
),
carried AS (
    SELECT
        OrderId,
        OrderDate,
        MAX(HolidayDate) OVER (ORDER BY OrderDate, OrderId) AS HolidayDate,
        HolidayName
    FROM oc
)
SELECT
    OrderId,
    OrderDate,
    HolidayDate,
    MAX(HolidayName) OVER (PARTITION BY HolidayDate) AS HolidayName
FROM carried
WHERE OrderId IS NOT NULL
ORDER BY OrderDate, OrderId;

```

### Python analytical workflows

- Measure lag-to-holiday for each order and analyze holiday proximity effects on demand.

- Align orders to holiday events for seasonality and event-study analysis.

- Use nearest-holiday features in forecasting or propensity models.

- SQL performance is fundamentally about how a declarative request is turned into a physical plan, not just about how compact the SQL text looks.

- Indexes, especially B-tree indexes, remain the most important practical performance tool for the kinds of analytical problems discussed in the book.

- Common query-writing habits matter: avoid unnecessary joins, avoid unnecessary `DISTINCT`, favor `UNION ALL` when deduplication is not required, and keep predicates sargable.

- Window functions are not just elegant syntax; they are often major performance tools because they replace repeated correlated work with ordered set processing.

- Performance tuning is still data analysis: measure repeatedly, compare alternatives, inspect execution plans, and treat runtime evidence as something to analyze rather than guess about.
