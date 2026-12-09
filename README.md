# Do bid-rigging red flags catch the flood-control contractors?

Open analysis behind a forthcoming CivicTech Journal article.

It tests the classic "winning bid close to the budget" red flag on every public-bidding award in PhilGEPS, 2016–2025. It then checks whether that flag would have surfaced the 15 contractors named on Aug 11, 2025 in the flood-control scandal. It would not.

## Rerun it

1. Download `philgeps-2000-2025-typed.parquet` (about 1.2 GB) from [bettergovph/philgeps-v2](https://huggingface.co/datasets/bettergovph/philgeps-v2), which is CC0.
2. Install the dependencies:

   ```bash
   pip install duckdb matplotlib
   ```

3. Run the analysis, which writes `results.json` and `out/`:

   ```bash
   python analysis.py philgeps-2000-2025-typed.parquet
   ```

4. Draw the charts, which go to `charts/`:

   ```bash
   python charts.py
   ```

The analysis takes under a minute on a laptop.

## Files

| File | What it is |
|---|---|
| `analysis.py` | Every query, with comments on each choice |
| `results.json` | Every number cited in the article |
| `out/contractors.csv` | Per-contractor results: 4,171 firms with 30+ public-bidding construction awards |
| `out/hist_90_100.csv` | Winning bid as % of budget, in 0.1-point bins |
| `charts/` | The four article charts, as PNG and SVG |

## Choices worth knowing

- **One row per award.** The source has one row per line item, and repeats the contract amount on each line. Some quarters also appear twice. Summing raw rows overcounts, so we group by `award_reference_no`.
- **"Near budget"** means the winning bid is between 99.5% and 100% of the approved budget (ABC).
- **Single-award check.** Some notices cover several lots under one budget. Notices with exactly one award are reported separately as a robustness check.
- **Merged names.** EGB Construction and EGB Construction Corporation are counted as one firm. Both are registered in Ilagan City, Isabela, and later records say "formerly EGB Construction". Joint-venture awards are not counted under the named firms.
- **2021 is incomplete** in the source: about 33,000 awards, against 300,000–650,000 in other years.

Being named on Aug 11, 2025 is not a finding of wrongdoing. Nothing here alleges any.
