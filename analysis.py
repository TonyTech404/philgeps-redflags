"""
Do textbook bid-rigging red flags catch the flood-control contractors?

Reproducible analysis behind the CivicTech Journal draft in article.md.

Data: BetterGov's PhilGEPS v2 dataset (CC0), one row per notice line item.
  https://huggingface.co/datasets/bettergovph/philgeps-v2
  file: philgeps-2000-2025-typed.parquet (~1.2 GB)

Run:
  pip install duckdb
  python analysis.py path/to/philgeps-2000-2025-typed.parquet

Writes results.json and the chart data in out/. Every number in the
article comes from results.json.
"""

import json
import pathlib
import sys

import duckdb

SRC = sys.argv[1]
OUT = pathlib.Path(__file__).with_name("out")
OUT.mkdir(exist_ok=True)

con = duckdb.connect()
con.execute("SET threads=8; SET memory_limit='10GB'")
one = lambda sql, *a: con.execute(sql, list(a)).fetchone()
rows = lambda sql, *a: con.execute(sql, list(a)).fetchall()

# ---------------------------------------------------------------------------
# 1. One row per award.
# The source repeats contract_amount on every line item, and some quarters
# were published twice, so summing raw rows double-counts. We collapse to one
# row per award_reference_no.
# ---------------------------------------------------------------------------
con.execute(f"""
CREATE TABLE aw AS
SELECT award_reference_no,
  any_value(bid_reference_no)                         notice,
  any_value(procuring_entity_name_key)                pe,
  any_value(awardee_organization_name_key)            sup,
  any_value(procurement_mode)                         mode,
  any_value(business_category)                        cat,
  any_value(approved_budget)::DOUBLE                  abc,
  any_value(contract_amount)::DOUBLE                  amt,
  any_value(award_date)                               adate
FROM read_parquet('{SRC}')
WHERE award_reference_no IS NOT NULL AND contract_amount > 0
GROUP BY award_reference_no
""")

# The same firm under two names: "EGB CONSTRUCTION CORPORATION (FORMERLY: EGB
# CONSTRUCTION)", both registered in Ilagan City, Isabela. Count them as one.
con.execute("UPDATE aw SET sup = 'EGB CONSTRUCTION CORPORATION' WHERE sup = 'EGB CONSTRUCTION'")

R = {}
R["source_rows"] = one(f"SELECT count(*) FROM read_parquet('{SRC}')")[0]
n, tr = one("SELECT count(*), sum(amt)/1e12 FROM aw WHERE year(adate) BETWEEN 2000 AND 2025")
R["awards_2000_2025"] = n
R["value_trillion_php_2000_2025"] = round(tr, 2)

# ---------------------------------------------------------------------------
# 2. The study population: public bidding, 2016-2025, with a usable budget.
# ratio = winning bid / approved budget for the contract (ABC).
# "Near budget" = the winning bid is within 0.5% of the ABC (0.995 <= r <= 1).
# ---------------------------------------------------------------------------
con.execute("""
CREATE TABLE pb AS
SELECT *, amt/abc AS r, year(adate) AS yr,
       (amt/abc BETWEEN 0.995 AND 1.0) AS near
FROM aw
WHERE mode = 'Public Bidding' AND abc > 0 AND year(adate) BETWEEN 2016 AND 2025
""")
# Notices with exactly one award: here the notice budget and the award are
# guaranteed to describe the same thing (no lots splitting one budget).
con.execute("""
CREATE TABLE pb1 AS
SELECT * FROM pb WHERE notice IN (SELECT notice FROM pb GROUP BY notice HAVING count(*) = 1)
""")

n, near, near_n, near_bn = one("""
SELECT count(*), avg(near::int), count(*) FILTER (WHERE near), sum(amt) FILTER (WHERE near)/1e9 FROM pb""")
R["public_bidding_awards_2016_2025"] = n
R["near_budget_share"] = round(near, 4)
R["near_budget_awards"] = near_n
R["near_budget_value_billion_php"] = round(near_bn, 1)
R["over_budget_share"] = round(one("SELECT avg((r > 1.0)::int) FROM pb")[0], 4)

n1, near1 = one("SELECT count(*), avg(near::int) FROM pb1")
R["robustness_single_award_notices"] = {"awards": n1, "near_budget_share": round(near1, 4)}

buckets = """CASE WHEN r > 1.0 THEN '7 over budget'
                  WHEN r = 1.0 THEN '6 exactly 100%'
                  WHEN r >= 0.995 THEN '5 99.5-99.99%'
                  WHEN r >= 0.98 THEN '4 98-99.5%'
                  WHEN r >= 0.90 THEN '3 90-98%'
                  WHEN r >= 0.70 THEN '2 70-90%'
                  ELSE '1 under 70%' END"""
R["ratio_buckets"] = {
    b: {"share": round(s, 4), "awards": c}
    for b, s, c in rows(f"""SELECT {buckets} b, count(*)/sum(count(*)) OVER () s, count(*) c
                            FROM pb GROUP BY 1 ORDER BY 1""")
}
R["ratio_buckets_single_award_notices"] = {
    b: round(s, 4)
    for b, s in rows(f"SELECT {buckets} b, count(*)/sum(count(*)) OVER () FROM pb1 GROUP BY 1 ORDER BY 1")
}

# Fine-grained histogram of the top of the range, for the chart.
hist = rows("""SELECT floor(r*1000)/10 AS pct, count(*) FROM pb
               WHERE r BETWEEN 0.90 AND 1.0 GROUP BY 1 ORDER BY 1""")
(OUT / "hist_90_100.csv").write_text("pct_of_budget,awards\n" + "".join(f"{p},{c}\n" for p, c in hist))

# 2021 is thin in the source (about 33k awards vs 300-600k in other years),
# so its rate is not comparable. The article says so.
R["awards_by_year_all_modes"] = dict(rows("SELECT year(adate), count(*) FROM aw WHERE year(adate) BETWEEN 2016 AND 2025 GROUP BY 1 ORDER BY 1"))
R["near_budget_by_year"] = {
    y: {"share": round(s, 4), "awards": c}
    for y, s, c in rows("SELECT yr, avg(near::int), count(*) FROM pb GROUP BY 1 ORDER BY 1")
}
R["near_budget_by_year_single_award_notices"] = {
    y: round(s, 4) for y, s in rows("SELECT yr, avg(near::int) FROM pb1 GROUP BY 1 ORDER BY 1")
}
R["near_budget_by_category"] = {
    c: {"share": round(s, 4), "awards": k}
    for c, s, k in rows("""SELECT cat, avg(near::int), count(*) FROM pb WHERE cat IS NOT NULL
                           GROUP BY 1 HAVING count(*) >= 5000 ORDER BY 2 DESC""")
}

# ---------------------------------------------------------------------------
# 3. The 15 contractors named by the President on Aug 11, 2025.
# Names as they appear in awardee_organization_name_key (checked by hand).
# ---------------------------------------------------------------------------
NAMED = [
    "LEGACY CONSTRUCTION CORPORATION",
    "ALPHA & OMEGA GEN. CONTRACTOR & DEVELOPMENT CORP.",
    "ST. TIMOTHY CONSTRUCTION CORPORATION",
    "QM BUILDERS",
    "EGB CONSTRUCTION CORPORATION",
    "TOPNOTCH CATALYST BUILDERS INC.",
    "CENTERWAYS CONSTRUCTION AND DEVELOPMENT INC.",
    "SUNWEST, INC.",
    "HI-TONE CONSTRUCTION & DEVELOPMENT CORPORATION",
    "TRIPLE 8 CONST. & SUPPLY INC.",
    "ROYAL CROWN MONARCH CONSTRUCTION & SUPPLIES CORP.",
    "WAWAO BUILDERS",
    "MG SAMIDAN CONSTRUCTION",
    "L.R. TIQUI BUILDERS, INC.",
    "ROAD EDGE TRADING AND DEVELOPMENT SERVICES",
]
con.execute("CREATE TABLE nm(sup VARCHAR)")
con.executemany("INSERT INTO nm VALUES (?)", [[x] for x in NAMED])

# Every contractor with at least 30 public-bidding construction awards.
con.execute("""
CREATE TABLE f AS
SELECT sup, count(*) n, sum(amt)/1e9 bn, avg(amt)/1e6 avg_m, count(DISTINCT pe) n_pe,
       median(r) med_r, avg(near::int) near, avg((r >= 0.95 AND r < 0.98)::int) b9598,
       sum(amt) FILTER (WHERE yr >= 2022) / NULLIF(sum(amt) FILTER (WHERE yr < 2022), 0) growth,
       sup IN (SELECT sup FROM nm) named
FROM pb WHERE cat = 'Construction Projects' AND sup IS NOT NULL
GROUP BY sup HAVING count(*) >= 30
""")
con.execute("ALTER TABLE f ADD COLUMN near_pctile DOUBLE")
con.execute("UPDATE f SET near_pctile = p.pr FROM (SELECT sup, percent_rank() OVER (ORDER BY near) pr FROM f) p WHERE f.sup = p.sup")

R["construction_contractors_30plus"] = one("SELECT count(*) FROM f")[0]
R["construction_contractors_median_near_share"] = round(one("SELECT median(near) FROM f")[0], 4)
R["named_firms"] = [
    {"name": s, "awards": n, "value_billion_php": round(bn, 2), "near_budget_share": round(nr, 4),
     "near_budget_percentile": round(p, 3), "median_ratio": round(mr, 4)}
    for s, n, bn, nr, p, mr in rows("""SELECT sup, n, bn, near, near_pctile, med_r FROM f
                                       WHERE named ORDER BY bn DESC""")
]
R["named_firms_found"] = len(R["named_firms"])

def compare(table):
    out = {}
    for col in ["bn", "avg_m", "n_pe", "growth", "med_r", "near", "b9598"]:
        a, b = one(f"""SELECT median({col}) FILTER (WHERE named), median({col}) FILTER (WHERE NOT named)
                       FROM {table}""")
        out[col] = {"named_median": round(a, 4), "others_median": round(b, 4)}
    return out

R["named_vs_all_contractors"] = compare("f")
con.execute("CREATE TABLE top150 AS SELECT * FROM f ORDER BY bn DESC LIMIT 150")
R["top150_named_count"] = one("SELECT count(*) FROM top150 WHERE named")[0]
R["named_vs_top150_peers"] = compare("top150")

# How many of the named firms would a near-budget screen put in its top 10%?
R["named_in_top_decile_of_near_budget"] = one("SELECT count(*) FROM f WHERE named AND near_pctile >= 0.9")[0]
R["named_in_bottom_third_of_near_budget"] = one("SELECT count(*) FROM f WHERE named AND near_pctile < 1/3")[0]

# Award-level bid distribution, named vs everyone else, construction only.
cb = rows(f"""SELECT {buckets} b,
     count(*) FILTER (WHERE named) / sum(count(*) FILTER (WHERE named)) OVER (),
     count(*) FILTER (WHERE NOT named) / sum(count(*) FILTER (WHERE NOT named)) OVER ()
   FROM (SELECT r, sup IN (SELECT sup FROM nm) named FROM pb WHERE cat = 'Construction Projects')
   GROUP BY 1 ORDER BY 1""")
R["construction_ratio_buckets_named_vs_others"] = {b: {"named": round(x, 4), "others": round(y, 4)} for b, x, y in cb}

(OUT / "contractors.csv").write_text(
    "name,named,awards,value_billion_php,near_budget_share,near_budget_percentile\n"
    + "".join(f"\"{s}\",{int(nmd)},{n},{bn:.3f},{nr:.4f},{p:.4f}\n"
              for s, nmd, n, bn, nr, p in rows("SELECT sup, named, n, bn, near, near_pctile FROM f ORDER BY bn DESC"))
)

pathlib.Path(__file__).with_name("results.json").write_text(json.dumps(R, indent=2, default=str))
print(json.dumps(R, indent=2, default=str))
