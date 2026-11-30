# KEY-SIDE BUILDER for Attack 1 (NOT attack code).
#
# Builds ONE artificial example, because the 10 real watermarked outputs are
# ineligible (they failed the Milestone 1 quality check). This script MAY use
# the key and watermark/. The attack never sees any of it.
#
# Two stages, both using ONLY the synonym groups (no other word changes):
#   1. CLEAN ORIGINAL: starting from artificial_seed.txt, replace words by the
#      REDDEST member of their group until the key-side score is clearly
#      unflagged (below CLEAN_BELOW, which is stricter than 0.55).
#   2. WATERMARKED: starting from that clean original, replace words by the
#      GREENEST member of their group until the score is above WATERMARK_ABOVE.
#
# Run from the project root:  python attacks/attack1/build_example.py

import json
import os
import re
import sys
import unicodedata

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, ROOT)

from watermark.color import word_color, GREEN  # noqa: E402

KEY_FILE = os.path.join(ROOT, "secrets", "key.bin")
DATA = os.path.join(ROOT, "attacks", "attack1", "data")
SEED = os.path.join(DATA, "artificial_seed.txt")
GROUPS = os.path.join(DATA, "synonym_groups.json")
ORIGINAL = os.path.join(DATA, "artificial_original.txt")        # output of stage 1
WATERMARKED = os.path.join(DATA, "artificial_watermarked.txt")  # output of stage 2
THRESHOLD = 0.60
CLEAN_BELOW = 0.54      # stage 1 target (the brief asks for < 0.55; a bit lower keeps the gap)
WATERMARK_ABOVE = 0.64  # stage 2 target

# Words never swapped, so the text keeps reading naturally:
#   "wished" is part of the idiom "wished him well";
#   "bread"/"loaf" would give "a warm bread" (wrong for a mass noun).
FROZEN = {"wished", "bread", "loaf"}

WORD = r"[^\W\d_]+"


def own_tokenize(text):
    return [w.lower() for w in re.findall(WORD, unicodedata.normalize("NFC", text))]


def is_green(word, key):
    return word_color(word.lower(), key) == GREEN


def score(text, key):
    words = own_tokenize(text)
    return sum(1 for w in words if is_green(w, key)) / len(words)


# Replace ALL occurrences of `old` (whole word, any case) by `new`, keeping
# the capital letter of each occurrence. Returns (new_text, count).
def replace_word(text, old, new):
    pattern = re.compile(r"(?<![^\W\d_])" + re.escape(old) + r"(?![^\W\d_])", re.IGNORECASE)

    def fix(match):
        return new[0].upper() + new[1:] if match.group(0)[0].isupper() else new

    return pattern.subn(fix, text)


# Walk the groups in order. For each group word in the text, replace ALL its
# occurrences by the group's most extreme member (`want_green` picks greens,
# otherwise reds), but only if the word is not already of that color.
# Stop as soon as done(score) is True. Returns (text, list of swaps).
def push(text, groups, key, want_green, done):
    swaps = []
    for group in groups:
        if done(score(text, key)):
            break
        for word in sorted(set(own_tokenize(text)) & set(group)):
            if word in FROZEN or is_green(word, key) == want_green:
                continue  # frozen, or already the wanted color
            options = [m for m in group if m != word and is_green(m, key) == want_green]
            if not options:
                continue
            text, n = replace_word(text, word, options[0])
            swaps.append(f"{word}->{options[0]} x{n}")
    return text, swaps


def main():
    with open(KEY_FILE, "rb") as f:
        key = f.read()
    with open(GROUPS, encoding="utf-8") as f:
        groups = json.load(f)["groups"]
    with open(SEED, encoding="utf-8") as f:
        seed = unicodedata.normalize("NFC", f.read())

    s_seed = score(seed, key)
    original, swaps1 = push(seed, groups, key, False, lambda sc: sc < CLEAN_BELOW)
    s_orig = score(original, key)
    watermarked, swaps2 = push(original, groups, key, True, lambda sc: sc > WATERMARK_ABOVE)
    s_wm = score(watermarked, key)

    with open(ORIGINAL, "w", encoding="utf-8") as f:
        f.write(original)
    with open(WATERMARKED, "w", encoding="utf-8") as f:
        f.write(watermarked)

    n = len(own_tokenize(seed))
    print(f"seed score:        {s_seed:.4f}  (words: {n})")
    print(f"stage 1 swaps (seed -> clean original): {', '.join(swaps1)}")
    print(f"stage 2 swaps (original -> watermarked): {', '.join(swaps2)}\n")
    print(f"ORIGINAL score:    {s_orig:.4f} -> {'unflagged' if s_orig <= THRESHOLD else 'FLAGGED (bad)'}  [{original}]")
    print(f"WATERMARKED score: {s_wm:.4f} -> {'flagged' if s_wm > THRESHOLD else 'NOT flagged (bad)'}  [{watermarked}]")
    print(f"gap: {s_wm - s_orig:.4f}")
    assert s_orig < THRESHOLD and s_wm > THRESHOLD


if __name__ == "__main__":
    main()
