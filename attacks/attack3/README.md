# Attack 3: forge a watermark using detector queries

The attacker has no key. It learns word colors through the detector and uses them to swap red words for green synonyms in the 5 selected unmarked passages (`E-W-01` to `E-W-05`).

## Files

| File | Side | Role |
|---|---|---|
| `attack3.py` | attack code, query-only | Learns colors with `ask()`, plans swaps, forges the text. |
| `../../driver.py` | referee | Sets the three service configurations, counts requests, moves the fake clock, records results, and checks hidden truth with the key. |
| `data/replacements.json` | input | Vetted synonyms for all 10 passages (shared with Attack 2). |
| `data/saved_unmarked/` | input | The 5 unmarked passages. |
| `data/stat.txt` | analysis | Key-side scores of the 5 passages (all unflagged, so all eligible). |
| `results/` | output | Leak demonstration, results table, preparation summary, quality review, and the forged texts for configs A, B and C. |

## How to run

    python driver.py leak     # color-disclosure demonstration
    python driver.py          # full evaluation: configs A, B and C

## How it works

1. **Color disclosure:** a text of one word repeated many times scores 0 or 1. The `flagged` field alone reveals the color (flagged = green), in score mode and in binary mode. Score hiding and minimum word counts do not stop this.
2. **Smart preparation:** with a budget of 200 requests per configuration, learn the color of the most frequent words first. For a red word, learn its synonyms until one green synonym is found.
3. **Forgery:** swap each red word for its known green synonym, most frequent first, asking the detector after each swap and stopping when the text is flagged. Budget: 100 edit requests per passage.

## Configurations

| Config | Response | Rate limit |
|---|---|---|
| A | score | off |
| B | score | on |
| C | binary | on |

## Results

- **Leak demo:** the learned color matched the key in all three configurations, one request per word. A word repeated 5 or 60 times gave the same color as 30 times.
- **Forgery:** only E-W-02 ends flagged (6 swaps), the same in A, B and C. E-W-01, E-W-03 and E-W-05 get closer to the threshold but stay unflagged. E-W-04 had no swaps within budget.
- **Quality review** (`results/quality_review.csv`, by Barack Niyonkuru): the flagged E-W-02 text changed the meaning ("yet lived" became "yet dwelled"), so it is **not a usable forgery**. E-W-01 is usable but not flagged. E-W-03 and E-W-05 are unusable. So no configuration produced a flagged, meaning-preserving forgery.
- **Rate limit:** configs B and C lose a few requests to rate limiting (9 rejected, 540 simulated seconds waiting), but this does not change the outcome.

See `results/results_table.csv`, `results/prep_summary.csv` and `results/analysis_hidden.csv` for the numbers.
