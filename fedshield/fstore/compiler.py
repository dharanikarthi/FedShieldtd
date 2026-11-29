"""Compile feature definitions into one DuckDB query (offline store) for any event source.

    sql = compile_sql(features, events_sql, as_of=None)

`as_of` makes the query point-in-time: only events strictly before the cutoff are used, either one
timestamp for everyone or a per-account cutoff table (account, cutoff). Each feature compiles to a
fragment; fragments of the same kind share one pass over the data.
"""
from fedshield.fstore.specs import Feature

AGG = {
    "count": "count(*) FILTER (WHERE {w})",
    "sum": "coalesce(sum({v}) FILTER (WHERE {w}), 0)",
    "mean": "avg({v}) FILTER (WHERE {w})",
    "median": "median({v}) FILTER (WHERE {w})",
    "std": "stddev_samp({v}) FILTER (WHERE {w})",
    "max": "max({v}) FILTER (WHERE {w})",
    "min": "min({v}) FILTER (WHERE {w})",
    "count_distinct": "count(DISTINCT {v}) FILTER (WHERE {w})",
    "share": "avg(({w})::INT)",
    "share_known": "avg(({w})::INT) FILTER (WHERE {v} IS NOT NULL)",
}


def fragment(f: Feature):
    """The SQL expression for one feature (aggregate / peak inner column / derived)."""
    if f.kind == "aggregate":
        w = f.where or "TRUE"
        return AGG[f.agg].format(v=f.value or "amt", w=w)
    if f.kind == "peak":
        inner = (f"sum(CASE WHEN {f.where or 'TRUE'} THEN 1 ELSE 0 END)" if f.agg == "count"
                 else f"sum(CASE WHEN {f.where or 'TRUE'} THEN {f.value} ELSE 0 END)")
        return (f"{inner} OVER (PARTITION BY account ORDER BY ts "
                f"RANGE BETWEEN INTERVAL {f.window} PRECEDING AND CURRENT ROW)")
    if f.kind == "derived":
        return f.expr
    if f.kind == "daily":
        return "max(n)"
    raise ValueError(f.kind)


def compile_sql(features, events_sql, as_of=None, as_of_table=None):
    agg = [f for f in features if f.kind == "aggregate"]
    peak = [f for f in features if f.kind == "peak"]
    daily = [f for f in features if f.kind == "daily"]
    der = [f for f in features if f.kind == "derived"]
    if as_of_table:            # registered (account, cutoff) table: per-account point in time
        cut = f"JOIN {as_of_table} c ON c.account = e.account WHERE e.ts < c.cutoff"
    elif as_of:
        cut = f"WHERE e.ts < TIMESTAMP '{as_of}'"
    else:
        cut = ""
    ctes = [f"ev AS (SELECT e.* FROM ({events_sql}) e {cut})"]
    joins = []
    ctes.append("acc AS (SELECT DISTINCT account FROM ev)")
    if agg:
        cols = ",\n    ".join(f"{fragment(f)} AS {f.name}" for f in agg)
        ctes.append(f"agg AS (SELECT account,\n    {cols}\n  FROM ev GROUP BY account)")
        joins.append("agg")
    if peak:
        cols = ",\n    ".join(f"{fragment(f)} AS {f.name}" for f in peak)
        ctes.append(f"win AS (SELECT account,\n    {cols}\n  FROM ev)")
        red = ", ".join(f"max({f.name}) AS {f.name}" for f in peak)
        ctes.append(f"peak AS (SELECT account, {red} FROM win GROUP BY account)")
        joins.append("peak")
    if daily:
        ctes.append("dly AS (SELECT account, day, count(*) n FROM ev GROUP BY 1, 2)")
        red = ", ".join(f"{fragment(f)} AS {f.name}" for f in daily)
        ctes.append(f"dailyf AS (SELECT account, {red} FROM dly GROUP BY account)")
        joins.append("dailyf")
    sel = ["acc.account"] + [f"{j}.* EXCLUDE (account)" for j in joins]
    body = "SELECT " + ", ".join(sel) + " FROM acc " + " ".join(f"LEFT JOIN {j} USING (account)" for j in joins)
    if der:
        dcols = ", ".join(f"{fragment(f)} AS {f.name}" for f in der)
        return "WITH " + ",\n".join(ctes) + f",\nbase AS ({body})\nSELECT *, {dcols} FROM base"
    return "WITH " + ",\n".join(ctes) + "\n" + body
