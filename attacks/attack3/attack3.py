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
import tempfile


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
