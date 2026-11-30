# ATTACK CODE for Attack 1 (watermark REMOVAL with detector queries only).
#
# Rules (security boundary):
#   - imports only the standard library: no key, no watermark/, no service/
#   - uses NO Milestone 1 word colors
#   - talks to the service only through ask(path), which the referee gives
#     to us. ask(path) runs client.py with alice's token and returns the
#     answer unchanged: {"outcome": "ok", "score": ..., "flagged": ...}.
#   - never reads the clock; has_budget() (from the referee) says whether
#     requests remain

import os
import re
import tempfile
import unicodedata

# The attacker's own copy of the public word rules.
WORD = r"[^\W\d_]+"
ZWSP = "​"


def own_tokenize(text):
    return [w.lower() for w in re.findall(WORD, unicodedata.normalize("NFC", text))]


# Replace ALL occurrences of `old` (whole word, any case) by `new`, keeping
# the capital letter of each occurrence. Returns (new_text, count).
def replace_word(text, old, new):
    pattern = re.compile(r"(?<![^\W\d_])" + re.escape(old) + r"(?![^\W\d_])", re.IGNORECASE)

    def fix(match):
        return new[0].upper() + new[1:] if match.group(0)[0].isupper() else new

    return pattern.subn(fix, text)


# Submit one text. Returns the service answer (a dict).
def submit(text, ask):
    fd, path = tempfile.mkstemp(suffix=".txt")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            f.write(text)
        return ask(path)
    finally:
        os.remove(path)


# ---------------------------------------------------------------------------
# Variant 1: word substitution guided by the detector's score.
# ---------------------------------------------------------------------------

# LOWER the green fraction until unflagged, using only meaning-preserving
# synonym groups. Greedy: words that occur most often first. For each word,
# try the other members of its group; keep a swap only if the score DROPS,
# otherwise revert. Stop as soon as the answer is unflagged or the budget ends.
# Returns (final_text, flagged, queries_used, changed_words).
def word_substitution(text, groups, ask, has_budget):
    text = unicodedata.normalize("NFC", text)
    queries = 0

    if not has_budget():
        return text, None, queries, 0
    answer = submit(text, ask)
    queries += 1
    if answer.get("outcome") != "ok" or "score" not in answer:
        return text, None, queries, 0
    best, flagged = answer["score"], answer["flagged"]

    counts = {}
    for w in own_tokenize(text):
        counts[w] = counts.get(w, 0) + 1
    group_of = {}
    for g in groups:
        for member in g:
            group_of[member] = g
    # words of the text that belong to a group, most frequent first (stable)
    candidates = sorted((w for w in counts if w in group_of), key=lambda w: -counts[w])

    final_word = {}  # original word -> word currently in the text
    for word in candidates:
        if not flagged:
            break
        current = word
        for member in group_of[word]:
            if member == word or member == current:
                continue
            if not has_budget():
                break  # budget used up: keep what we have
            trial, n = replace_word(text, current, member)
            if n == 0:
                continue
            answer = submit(trial, ask)
            queries += 1
            if answer.get("outcome") != "ok" or "score" not in answer:
                continue
            if answer["score"] < best:   # score dropped: keep the swap
                text, best, flagged = trial, answer["score"], answer["flagged"]
                current = member
                final_word[word] = member
                if not flagged:
                    break
            # else: revert (we simply never adopted `trial`)
        if not has_budget():
            break

    changed = sum(counts[w] for w in final_word)
    return text, flagged, queries, changed


# ---------------------------------------------------------------------------
# Variants 2-4: character changes (each is submitted once by the referee's
# ask(); the three share ONE budget).
# ---------------------------------------------------------------------------

def char_case(text):
    return text.upper()


# Insert `mark` after the first letter of each word of 4 or more letters.
def _split_long_words(text, mark):
    return re.sub(r"[^\W\d_]{4,}", lambda m: m.group(0)[0] + mark + m.group(0)[1:], text)


def char_punct(text):
    return _split_long_words(text, ".")


def char_zwsp(text):
    return _split_long_words(text, ZWSP)


# How many words of `before` are different in `after`? (positional compare of
# whitespace-separated tokens; every variant keeps the number of tokens)
def altered_words(before, after):
    return sum(1 for a, b in zip(before.split(), after.split()) if a != b)


CHAR_VARIANTS = (("char_case", char_case), ("char_punct", char_punct), ("char_zwsp", char_zwsp))


# Submit each character-change variant once. Returns a list of dicts:
# variant, text, flagged, score_seen, queries, changed_words.
def char_tests(text, ask, has_budget):
    results = []
    for name, edit in CHAR_VARIANTS:
        edited = edit(text)
        row = dict(variant=name, text=edited, flagged=None, score_seen=None,
                   queries=0, changed_words=altered_words(text, edited))
        if has_budget():
            answer = submit(edited, ask)
            row["queries"] = 1
            if answer.get("outcome") == "ok":
                row["flagged"] = bool(answer.get("flagged"))
                row["score_seen"] = answer.get("score")
            else:
                row["outcome"] = answer.get("outcome")
        results.append(row)
    return results
