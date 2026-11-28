# ATTACK CODE for Attack 3 (forgery with detector queries only).
# It only learns word colors for now. No editing yet.
#
# Rules (security boundary):
#   - imports only the standard library (no service/, no watermark/)
#   - never reads secrets/ or service_state/
#   - never counts requests or reads the clock: the driver does that
#   - talks to the service only through ask(path) and wait(), which the
#     driver gives to us. ask(path) runs client.py with alice's token.

import os
import re
import tempfile
import unicodedata


# Learn the color of ONE word with one query.
# A text of one word repeated many times has a score of 0 or 1, so the
# 'flagged' field alone reveals the color (works in score AND binary mode).
# Returns "green", "red", or the service outcome (e.g. "rate_limited").
def learn_color(word, ask, repeats=30):
    text = " ".join([word.lower()] * repeats)
    fd, path = tempfile.mkstemp(suffix=".txt")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            f.write(text)
        answer = ask(path)
    finally:
        os.remove(path)
    if answer.get("outcome") != "ok":
        return answer.get("outcome", "error")
    return "green" if answer.get("flagged") else "red"


# Learn the colors of many words, within the preparation budget.
# has_budget() is given by the driver: it says True while requests remain
# (so the driver, not this code, does the counting).
# On 'rate_limited' we call wait() and retry the SAME word.
# Returns {word: "green" / "red"}.
def prepare(words, ask, wait, has_budget, max_retries=5):
    colors = {}
    for word in dict.fromkeys(w.lower() for w in words):  # distinct, in order
        retries = 0
        while has_budget():
            color = learn_color(word, ask)
            if color in ("green", "red"):
                colors[word] = color
                break
            if color == "rate_limited" and retries < max_retries:
                retries += 1
                wait()
                continue
            break  # rejected or error: skip this word
        else:
            break  # budget used up: stop
    return colors


# ---------------------------------------------------------------------------
# Smart preparation: look for GREEN SYNONYMS of frequent words first.
# ---------------------------------------------------------------------------

# Learn one word's color (retry after wait() if rate limited) and store it in
# `colors`. Does nothing if the word is already known.
def learn_into(word, colors, ask, wait, has_budget, max_retries=5):
    if word in colors:
        return
    retries = 0
    while has_budget():
        color = learn_color(word, ask)
        if color in ("green", "red"):
            colors[word] = color
            return
        if color == "rate_limited" and retries < max_retries:
            retries += 1
            wait()
            continue
        return  # rejected or error: give up on this word


# Work list: (freq, passage_id, original, synonyms) for every original that
# really appears in its passage, most frequent first (ties: passage order).
def build_worklist(passages, replacements):
    work = []
    for order, pid in enumerate(passages):
        counts = {}
        for w in own_tokenize(passages[pid]):
            counts[w] = counts.get(w, 0) + 1
        for original, synonyms in replacements[pid].items():
            freq = counts.get(original.lower(), 0)
            if freq > 0:
                work.append((freq, order, pid, original.lower(), [s.lower() for s in synonyms]))
    work.sort(key=lambda item: (-item[0], item[1]))  # stable: keeps list order
    return [(f, pid, orig, syns) for f, _, pid, orig, syns in work]


# For each original (frequent first): learn its color; if red, learn its
# synonyms one by one until ONE green synonym is found. Stops when the
# preparation budget (has_budget(), kept by the driver) runs out.
# Returns {word: "green" / "red"}.
def prepare_smart(worklist, ask, wait, has_budget):
    colors = {}
    for freq, pid, original, synonyms in worklist:
        if not has_budget():
            break
        learn_into(original, colors, ask, wait, has_budget)
        if colors.get(original) != "red":
            continue  # green (no swap needed) or not learned
        for synonym in synonyms:
            if not has_budget():
                break
            learn_into(synonym, colors, ask, wait, has_budget)
            if colors.get(synonym) == "green":
                break  # found a usable green synonym
    return colors


# ---------------------------------------------------------------------------
# Forgery (uses only ask() and wait(); colors come from the preparation phase)
# ---------------------------------------------------------------------------

# The attacker's own copy of the public word rules (no import from watermark/).
WORD = r"[^\W\d_]+"


def own_tokenize(text):
    return [w.lower() for w in re.findall(WORD, unicodedata.normalize("NFC", text))]


# Replace ALL occurrences of the word `old` (whole word, any case) by `new`,
# keeping the capital letter of each occurrence. Returns (new_text, count).
def replace_word(text, old, new):
    pattern = re.compile(r"(?<![^\W\d_])" + re.escape(old) + r"(?![^\W\d_])", re.IGNORECASE)

    def fix(match):
        found = match.group(0)
        return new[0].upper() + new[1:] if found[0].isupper() else new

    return pattern.subn(fix, text)


# Submit one text and read ONLY 'flagged'. On 'rate_limited': wait() and retry
# the SAME text. Returns True / False, or None if the budget ran out.
def submit(text, ask, wait, has_budget):
    fd, path = tempfile.mkstemp(suffix=".txt")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            f.write(text)
        while has_budget():
            answer = ask(path)
            if answer.get("outcome") == "rate_limited":
                wait()
                continue
            return bool(answer.get("flagged"))
        return None
    finally:
        os.remove(path)


# Forge a watermark: swap red words for known-green synonyms, one swap at a
# time, asking after each swap, and stop as soon as the answer is flagged.
# learned_colors comes from the preparation phase; nothing is learned here.
# Returns (final_text, flagged, changed_word_count, swaps_applied).
def forge(passage_text, replacement_entries, learned_colors, ask, wait, edit_has_budget):
    text = unicodedata.normalize("NFC", passage_text)
    counts = {}
    for w in own_tokenize(text):
        counts[w] = counts.get(w, 0) + 1

    # Swap list: red original -> its FIRST green synonym.
    swaps = []
    for original, synonyms in replacement_entries.items():
        original = original.lower()
        if counts.get(original, 0) == 0 or learned_colors.get(original) != "red":
            continue
        for synonym in synonyms:
            if learned_colors.get(synonym.lower()) == "green":
                swaps.append((original, synonym.lower()))
                break
    swaps.sort(key=lambda s: -counts[s[0]])  # most frequent first (stable)

    changed, applied, flagged = 0, [], False
    for original, synonym in swaps:
        text, n = replace_word(text, original, synonym)
        if n == 0:
            continue
        changed += n
        applied.append((original, synonym, n))
        result = submit(text, ask, wait, edit_has_budget)
        if result is None:      # budget used up
            break
        if result:
            flagged = True
            break
    return text, flagged, changed, applied
