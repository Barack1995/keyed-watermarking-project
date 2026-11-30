# Attacks

Three attacks on the keyed word-color watermark. Each attack folder has its own README with how to run it and what it found.

| Attack | Goal | Access | Folder |
|---|---|---|---|
| 1 | Remove the watermark | Detector queries only | `attacks/attack1/` |
| 2 | Forge a watermark | The secret key | `attacks/attack2/` |
| 3 | Forge a watermark | Detector queries only | `attacks/attack3/` |

All three were written by Raiyan Ashraf.

## Access rules

- **Query-access attack code** (`attack1.py`, `attack3.py`) uses only `ask()`, which the referee gives it. It never imports the key, `watermark/` or `service/`, never reads `secrets/` or `service_state/`, and learns every color through queries.
- **Key-access attack code** (`attack2.py`) may import `watermark/color.py` and read `secrets/key.bin`. It computes colors locally, makes zero queries, and never touches the service.
- **Referee code** (`run_attack1.py`, `driver.py`) may set the service configuration, count requests, and use the key for hidden analysis. It never gives the key or a hidden score to attack code.
- **Key-side builders** (`attacks/attack1/build_example.py`) may use the key. They are not attack code.
- Every attack is bound by meaning: it may only swap in the vetted synonyms (`attacks/attack3/data/replacements.json`, `attacks/attack1/data/synonym_groups.json`).

Run every command from the project root.
