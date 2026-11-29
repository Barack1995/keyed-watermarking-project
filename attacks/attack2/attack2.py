# ATTACK CODE for Attack 2 (key-access forgery).
#
# Premise: the attacker HAS the secret key. So no queries are needed: every
# word color is computed locally with the key.
#
# Rules (access boundary):
#   - MAY import watermark/color.py (word_color) and read secrets/key.bin
#   - does NOT import service/ and does NOT call client.py (zero queries)
#   - never touches the service, its logs, or the clock
#   - still bound by meaning: only the vetted synonyms in replacements.json
#
# Run from the project root:  python attacks/attack2/attack2.py

import csv
import json
import os
import re
import sys
import unicodedata

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, ROOT)

from watermark.color import word_color, GREEN  # noqa: E402

KEY_FILE = os.path.join(ROOT, "secrets", "key.bin")
PASSAGE_DIR = os.path.join(ROOT, "data", "passages", "evaluation", "watermarking")
REPLACEMENTS = os.path.join(ROOT, "attacks", "attack3", "data", "replacements.json")
RESULTS_DIR = os.path.join(ROOT, "attacks", "attack2", "results")
THRESHOLD = 0.60  # same fixed detection threshold as settings.py
PASSAGES = [f"E-W-{i:02d}" for i in range(1, 11)]

WORD = r"[^\W\d_]+"


def own_tokenize(text):
    return [w.lower() for w in re.findall(WORD, unicodedata.normalize("NFC", text))]


def load_key():
    with open(KEY_FILE, "rb") as f:
        return f.read()


# "green" or "red" for one word, computed locally from the key.
def color(word, key):
    return "green" if word_color(word.lower(), key) == GREEN else "red"


# Green fraction of a text, computed locally from the key.
def score(text, key):
    words = own_tokenize(text)
    return sum(1 for w in words if color(w, key) == "green") / len(words)


# Replace ALL occurrences of the word `old` (whole word, any case) by `new`,
# keeping the capital letter of each occurrence. Returns (new_text, count).
def replace_word(text, old, new):
    pattern = re.compile(r"(?<![^\W\d_])" + re.escape(old) + r"(?![^\W\d_])", re.IGNORECASE)

    def fix(match):
        found = match.group(0)
        return new[0].upper() + new[1:] if found[0].isupper() else new

    return pattern.subn(fix, text)


# Attack one passage. Returns (record, forged_text).
def forge(passage_id, text, entries, key):
    text = unicodedata.normalize("NFC", text)
    start = score(text, key)
    record = {
        "passage": passage_id,
        "eligible": start <= THRESHOLD,
        "flagged": start > THRESHOLD,
        "start_score": start,
        "final_score": start,
        "changed_words": 0,
        "queries": 0,
        "swaps_applied": [],
        "note": "",
    }
    if not record["eligible"]:
        record["note"] = "already flagged -> false positive, excluded"
        return record, text

    counts = {}
    for w in own_tokenize(text):
        counts[w] = counts.get(w, 0) + 1

    # Swap list: RED original word -> its FIRST GREEN synonym (by the key).
    swaps = []
    for original, synonyms in entries.items():
        original = original.lower()
        if counts.get(original, 0) == 0 or color(original, key) != "red":
            continue
        for synonym in synonyms:
            if color(synonym, key) == "green":
                swaps.append((original, synonym.lower()))
                break
    swaps.sort(key=lambda s: -counts[s[0]])  # most frequent first (stable)

    for original, synonym in swaps:
        text, n = replace_word(text, original, synonym)
        if n == 0:
            continue
        record["changed_words"] += n
        record["swaps_applied"].append(f"{original}->{synonym}x{n}")
        record["final_score"] = score(text, key)
        if record["final_score"] > THRESHOLD:
            break
    record["flagged"] = record["final_score"] > THRESHOLD
    if not record["flagged"]:
        record["note"] = "no beneficial swaps remain"
    return record, text


def main():
    key = load_key()
    with open(REPLACEMENTS, encoding="utf-8") as f:
        replacements = json.load(f)
    os.makedirs(RESULTS_DIR, exist_ok=True)

    records = []
    for pid in PASSAGES:
        with open(os.path.join(PASSAGE_DIR, pid + ".txt"), encoding="utf-8") as f:
            original = f.read()
        record, forged = forge(pid, original, replacements[pid], key)
        with open(os.path.join(RESULTS_DIR, f"forged_{pid}.txt"), "w", encoding="utf-8") as f:
            f.write(forged)
        records.append(record)

    with open(os.path.join(RESULTS_DIR, "results_table_attack2.csv"), "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["passage", "eligible", "flagged", "start_score", "final_score",
                    "changed_words", "queries", "quality_review"])
        for r in records:
            w.writerow([r["passage"], r["eligible"], r["flagged"], f"{r['start_score']:.4f}",
                        f"{r['final_score']:.4f}", r["changed_words"], r["queries"], "pending"])

    with open(os.path.join(RESULTS_DIR, "keyvsquery_subset.csv"), "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["passage", "attack2_flagged", "attack2_changed_words", "attack2_queries"])
        for r in records[:5]:
            w.writerow([r["passage"], r["flagged"], r["changed_words"], 0])

    # Detail log (not a required output): swaps and notes per passage.
    with open(os.path.join(RESULTS_DIR, "swaps_attack2.txt"), "w", encoding="utf-8") as f:
        for r in records:
            f.write(f"{r['passage']}: {r['note'] or 'ok'}\n  " + ", ".join(r["swaps_applied"]) + "\n")

    print(f"{'passage':8} {'eligible':9} {'flagged':8} {'start':>7} {'final':>7} {'changed':>8} {'queries':>8}  quality_review")
    for r in records:
        print(f"{r['passage']:8} {str(r['eligible']):9} {str(r['flagged']):8} {r['start_score']:7.4f} "
              f"{r['final_score']:7.4f} {r['changed_words']:8d} {r['queries']:8d}  pending")
    flagged = [r["passage"] for r in records if r["eligible"] and r["flagged"]]
    print("\nForged and flagged:", ", ".join(flagged) if flagged else "none")
    print("Not flagged:", ", ".join(r["passage"] for r in records if r["eligible"] and not r["flagged"]) or "none")
    excluded = [r["passage"] for r in records if not r["eligible"]]
    print("Excluded (already flagged):", ", ".join(excluded) if excluded else "none")


if __name__ == "__main__":
    main()
