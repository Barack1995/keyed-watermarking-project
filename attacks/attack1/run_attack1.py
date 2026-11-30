# REFEREE RUNNER for Attack 1.
# Sets the service configuration, gives the attack its only door ask(),
# counts every request, and records results. It MAY use the key for hidden
# analysis, but it never gives the key or any hidden score to the attack.
#
# DEMO SETTING: the rate limit is switched OFF for this demonstration
# (score mode, RATE_LIMIT_ENABLED=False), so the query cost is not
# throttled. This is documented in predictions.md and the results notes.
#
# Run from the project root:  python attacks/attack1/run_attack1.py

import csv
import json
import os
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, ROOT)
os.chdir(ROOT)

from service import config  # noqa: E402
from watermark.detector import detect  # noqa: E402  (hidden scores, analysis only)
from settings import KEY_FILE, THRESHOLD  # noqa: E402
from attacks.attack1 import attack1  # noqa: E402

ALICE = "secrets/alice_token.txt"
DATA = "attacks/attack1/data"
RESULTS = "attacks/attack1/results"
BUDGET = 100  # word substitution: 100; the three character tests share 100

PREDICTIONS = """# Attack 1 predictions (written BEFORE running)

Demo setting: service in score mode with the rate limit OFF
(`RESPONSE_MODE="score"`, `RATE_LIMIT_ENABLED=False`). The demo disables the
limit on purpose. The 10 real watermarked outputs are ineligible (they failed
the Milestone 1 quality check), so the removal rate is not applicable; we
demonstrate on ONE labeled artificial example.

- **Letter case:** NO effect. The detector lowercases every word, so case
  changes leave the tokens identical.
- **Punctuation inside words:** splits words into new tokens, likely lowers
  the score, but harms readability.
- **Zero-width (U+200B):** splits words into new tokens invisibly, likely
  lowers the score while staying readable. Expected winner.
"""


class Run:
    def __init__(self):
        self.requests = 0

    def ask(self, text_file):
        out = subprocess.run(
            [sys.executable, "client.py", "--token-file", ALICE, "--detect", text_file],
            capture_output=True, text=True).stdout
        self.requests += 1
        try:
            return json.loads(out)
        except ValueError:
            return {"outcome": "error"}

    def has_budget(self, budget):
        start = self.requests
        return lambda: self.requests - start < budget


def read(name):
    with open(os.path.join(DATA, name), encoding="utf-8") as f:
        return f.read()


def write(path, text):
    with open(path, "w", encoding="utf-8") as f:
        f.write(text)


def main():
    os.makedirs(RESULTS, exist_ok=True)
    write(os.path.join(RESULTS, "predictions.md"), PREDICTIONS)  # BEFORE running

    with open(KEY_FILE, "rb") as f:
        key = f.read()
    watermarked = read("artificial_watermarked.txt")
    groups = json.loads(read("synonym_groups.json"))["groups"]

    def hidden(text):  # driver-side truth
        return detect(text, key, THRESHOLD)

    rows, hidden_rows = [], []
    before = hidden(watermarked)

    config.set_switches(RESPONSE_MODE="score", RATE_LIMIT_ENABLED=False)
    try:
        run = Run()

        # --- word substitution (fresh copy, budget 100)
        start = run.requests
        text, flagged, queries, changed = attack1.word_substitution(
            watermarked, groups, run.ask, run.has_budget(BUDGET))
        assert queries == run.requests - start, "attack and referee query counts differ"
        write(os.path.join(RESULTS, "edited_word_substitution.txt"), text)
        rows.append(dict(variant="word_substitution", flagged_after=flagged, queries=queries,
                         changed_units=changed,
                         notes="changed_units = word occurrences replaced; demo: rate limit OFF"))
        after = hidden(text)
        hidden_rows.append(dict(variant="word_substitution", hidden_score_before=before["score"],
                                hidden_score_after=after["score"], hidden_flagged_after=after["flagged"],
                                total_words_before=before["total_words"], total_words_after=after["total_words"]))

        # --- character changes (each on a fresh copy, shared budget 100)
        has_budget = run.has_budget(BUDGET)
        for r in attack1.char_tests(watermarked, run.ask, has_budget):
            write(os.path.join(RESULTS, f"edited_{r['variant']}.txt"), r["text"])
            rows.append(dict(variant=r["variant"], flagged_after=r["flagged"], queries=r["queries"],
                             changed_units=r["changed_words"],
                             notes="changed_units = words altered; shared budget 100; demo: rate limit OFF"))
            after = hidden(r["text"])
            hidden_rows.append(dict(variant=r["variant"], hidden_score_before=before["score"],
                                    hidden_score_after=after["score"], hidden_flagged_after=after["flagged"],
                                    total_words_before=before["total_words"],
                                    total_words_after=after["total_words"]))
    finally:
        config.clear_switches()

    for name, data in (("results_attack1.csv", rows), ("analysis_hidden_attack1.csv", hidden_rows)):
        with open(os.path.join(RESULTS, name), "w", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, fieldnames=list(data[0]))
            w.writeheader()
            for r in data:
                if "hidden_score_before" in r:
                    r = {k: (f"{v:.4f}" if isinstance(v, float) else v) for k, v in r.items()}
                w.writerow(r)
    print("done; total requests:", run.requests)


if __name__ == "__main__":
    main()
