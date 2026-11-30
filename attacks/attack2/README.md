# Attack 2: forge a watermark using the key

The attacker has the secret key, so no queries are needed. Every word color is computed locally with `watermark/color.py`. The attack does not import `service/` and does not call `client.py`.

## How to run

    python attacks/attack2/attack2.py

## What it does

For each of the 10 unmarked evaluation passages (`E-W-01` to `E-W-10`):

1. Score the original with the key. A passage scoring above 0.60 is already flagged, which is a false positive, and is excluded. None of ours were.
2. From `attacks/attack3/data/replacements.json`, take each word of the passage that is **red** and swap it for its **first green synonym**, most frequent words first. Every occurrence is replaced and the capital letter is kept.
3. Recompute the score after each swap. Stop when the score is above 0.60 or no beneficial swap remains.

Attack 2 and Attack 3 use the same replacement vocabulary on `E-W-01` to `E-W-05`.

## Results

Files are in `results/`: `results_table_attack2.csv`, `keyvsquery_subset.csv` (E-W-01 to E-W-05), `swaps_attack2.txt`, and `forged_<id>.txt` for each passage.

| Passage | Start | Final | Changed words | Flagged |
|---|---|---|---|---|
| E-W-01 | 0.5619 | 0.5905 | 3 | no |
| E-W-02 | 0.5564 | 0.6015 | 6 | **yes** |
| E-W-03 | 0.4378 | 0.6000 | 30 | no |
| E-W-04 | 0.4894 | 0.5532 | 9 | no |
| E-W-05 | 0.4407 | 0.5593 | 14 | no |
| E-W-06 | 0.4904 | 0.5865 | 10 | no |
| E-W-07 | 0.4691 | 0.5062 | 6 | no |
| E-W-08 | 0.5000 | 0.5849 | 9 | no |
| E-W-09 | 0.5043 | 0.5726 | 8 | no |
| E-W-10 | 0.4495 | 0.5596 | 12 | no |

All runs used 0 queries. Only E-W-02 ends flagged. E-W-03 lands exactly on 0.6000, which is not above the threshold.

## Limits

- Swaps use only the first green synonym of each word, so many passages stay just under the threshold.
- The quality check (meaning and readability against the original) is still pending, so a flagged passage is not yet a confirmed forgery.
