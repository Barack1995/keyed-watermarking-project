# Attack 1: remove the watermark using detector queries

The 10 real watermarked outputs are **ineligible**: all of them failed the Milestone 1 quality check. So the removal rate is **not applicable**, and the attack is demonstrated on **one labeled artificial example**.

## Files

| File | Side | Role |
|---|---|---|
| `build_example.py` | key-side (not attack code) | Builds the artificial example with the key. |
| `attack1.py` | attack code, query-only | Word substitution and character changes. Uses only `ask()`. |
| `run_attack1.py` | referee | Sets the service config, gives `ask()`, counts queries, records results. |
| `data/artificial_seed.txt` | input | The seed text. It scores 0.6061, so it is flagged and unusable as an original. |
| `data/artificial_original.txt` | input | Clean original built from the seed (score 0.5303, unflagged). |
| `data/artificial_watermarked.txt` | input | Watermarked version built from the clean original (score 0.6515, flagged). |
| `data/synonym_groups.json` | input | Interchangeable, meaning-preserving word groups. |
| `results/` | output | Predictions, results, hidden analysis, and the edited texts. |

## How to run

    python attacks/attack1/build_example.py
    python attacks/attack1/run_attack1.py

`build_example.py` swaps words for the reddest group member to make the clean original, then for the greenest member to make the watermarked text. It uses only the synonym groups. The words `wished`, `bread` and `loaf` are never swapped, so the text reads naturally.

`run_attack1.py` first writes `results/predictions.md` (before any query), then switches the service to **score mode with the rate limit off**. The demo disables the limit on purpose. Each variant runs on a fresh copy of the watermarked text. Word substitution has a budget of 100 queries. The three character tests share a second budget of 100.

## Variants

- **Word substitution:** tries the other members of each synonym group, most frequent words first, and keeps a swap only if the detector score drops. It stops as soon as the answer is unflagged.
- **Letter case:** uppercase the whole text.
- **Punctuation:** insert `.` after the first letter of each word of 4 or more letters.
- **Zero-width:** insert U+200B after the first letter of each word of 4 or more letters.

## Results

| Variant | Flagged after | Queries | Changed | Hidden score |
|---|---|---|---|---|
| word_substitution | False | 10 | 4 words | 0.6515 → 0.5909 |
| char_case | True | 1 | 66 words | 0.6515 → 0.6515 |
| char_punct | False | 1 | 32 words | 0.6515 → 0.4694 |
| char_zwsp | False | 1 | 32 words | 0.6515 → 0.4694 |

- Letter case has **no effect**. The detector lowercases every word, so the tokens do not change.
- Punctuation and zero-width characters split long words into extra tokens (66 → 98) and dilute the green fraction. Zero-width keeps the text readable, while punctuation visibly breaks it.
- The three character predictions in `results/predictions.md` all held.

Files: `results/results_attack1.csv` (what the attacker saw), `results/analysis_hidden_attack1.csv` (key-side scores before and after, analysis only), and `results/edited_*.txt`.

## Limits

- This is one artificial example, so it gives no removal rate.
- The rate limit was off. With it on, the queries would be spread over more time.
- Removal counts as successful only if the text is unflagged **and** keeps its meaning and readability against both the watermarked text and the original. That quality review is still pending.
