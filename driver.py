# EXPERIMENT DRIVER (the referee) for Attack 3.
# It sets up each service configuration, counts every request, moves the
# fake clock, and records results. It may use the key for analysis, but it
# NEVER gives the key or any hidden score to the attack code.
# The attack code (attacks/attack3/attack3.py) only receives ask() and wait().

import csv
import json
import os
import subprocess
import sys

from service import clock, config, ratelimit
from watermark.detector import detect  # hidden scores, analysis only
from settings import KEY_FILE, THRESHOLD, RATE_LIMIT_WINDOW_SECONDS
from attacks.attack3 import attack3

ALICE = "secrets/alice_token.txt"
LOG_FILE = "service_state/log.jsonl"
RESULTS_DIR = "attacks/attack3/results"

CONFIGS = {
    "A": dict(RESPONSE_MODE="score", RATE_LIMIT_ENABLED=False),
    "B": dict(RESPONSE_MODE="score", RATE_LIMIT_ENABLED=True),
    "C": dict(RESPONSE_MODE="binary", RATE_LIMIT_ENABLED=True),
}

# Made-up words (not from any passage) for the demonstration.
PROBE_WORDS = ["zalgo", "brindle", "quorvex", "mittlen"]
MIN_COUNT_WORD = "zalgo"


# One experiment run: owns the counters, the clock and the service state.
class Run:
    def __init__(self, name):
        self.name = name
        self.requests = 0            # every answer counts, even rate_limited
        self.saw_score = False       # did any answer contain a score?

    # Reset state and switch the service to this configuration.
    def start(self):
        ratelimit.reset_counters()
        if os.path.exists(LOG_FILE):
            os.remove(LOG_FILE)
        clock.start_fake_time(0)
        config.set_switches(**CONFIGS[self.name])
        self.requests = 0
        self.saw_score = False
        self.t_start = clock.now()

    # Put the service back to normal.
    def stop(self):
        self.elapsed = clock.now() - self.t_start
        config.clear_switches()
        clock.use_real_time()

    # The only door for the attacker: runs client.py, counts, returns the
    # answer UNCHANGED.
    def make_ask(self):
        def ask(text_file):
            out = subprocess.run(
                [sys.executable, "client.py", "--token-file", ALICE, "--detect", text_file],
                capture_output=True, text=True).stdout
            self.requests += 1
            try:
                answer = json.loads(out)
            except ValueError:
                answer = {"outcome": "error"}
            if "score" in answer:
                self.saw_score = True
            return answer
        return ask

    # Let the rate-limit window pass (fake time only).
    def wait(self):
        clock.advance(RATE_LIMIT_WINDOW_SECONDS)

    # Budget helper handed to the attacker: True while requests remain.
    def make_has_budget(self, budget):
        start = self.requests
        return lambda: self.requests - start < budget


# Hidden truth for analysis only (never given to the attacker).
def true_color(word, key, repeats=30):
    r = detect(" ".join([word] * repeats), key, THRESHOLD)
    return "green" if r["flagged"] else "red"


# Learn one word's color with a given number of repetitions; return its row.
def probe(run, ask, key, word, repeats, kind):
    before = run.requests
    color = attack3.learn_color(word, ask, repeats=repeats)
    return dict(config=run.name, kind=kind, word=word, repeats=repeats,
                learned_color=color, matches_key=(color == true_color(word, key, repeats)),
                requests=run.requests - before)


# The color-disclosure demonstration, for configs A, B and C.
def run_leak_demo():
    with open(KEY_FILE, "rb") as f:
        key = f.read()  # used only for the hidden truth check
    rows, summaries = [], []
    for name in CONFIGS:
        run = Run(name)
        run.start()
        ask = run.make_ask()
        try:
            for w in PROBE_WORDS:
                rows.append(probe(run, ask, key, w, 30, "probe"))
            for n in (5, 60):
                rows.append(probe(run, ask, key, MIN_COUNT_WORD, n, "min_count_%d" % n))
        finally:
            run.stop()
        summaries.append(dict(config=name, mode=CONFIGS[name]["RESPONSE_MODE"],
                              rate_limit=CONFIGS[name]["RATE_LIMIT_ENABLED"],
                              total_requests=run.requests, elapsed_sim_seconds=run.elapsed,
                              saw_score=run.saw_score))
    save_leak_demo(rows, summaries)
    return rows, summaries


# Save the readable report and the CSV.
def save_leak_demo(rows, summaries):
    os.makedirs(RESULTS_DIR, exist_ok=True)
    lines = ["ATTACK 3: COLOR DISCLOSURE DEMONSTRATION",
             "Made by the driver. Probe words are made up, not from any passage.",
             "The attacker sends one word repeated N times. The score is 0 or 1, so",
             "'flagged' reveals the color: flagged = green, not flagged = red.",
             "Learned colors are throwaway and are NOT reused in any later run.",
             "'matches key' is checked by the driver only (analysis); the attacker never sees it.", ""]
    for s in summaries:
        lines.append("CONFIG %s: response=%s, rate limit=%s" % (s["config"], s["mode"], "on" if s["rate_limit"] else "off"))
        lines.append("  %-14s %-8s %-8s %-8s %s" % ("what", "word", "repeats", "learned", "matches key / requests"))
        for r in rows:
            if r["config"] == s["config"]:
                lines.append("  %-14s %-8s %-8d %-8s %s / %d" % (r["kind"], r["word"], r["repeats"],
                             r["learned_color"], "yes" if r["matches_key"] else "NO", r["requests"]))
        lines.append("  total requests: %d, elapsed simulated time: %ds" % (s["total_requests"], s["elapsed_sim_seconds"]))
        lines.append("  did any answer contain a score? %s" % ("yes" if s["saw_score"] else "no"))
        lines.append("")
    same = all(len({r["learned_color"] for r in rows if r["config"] == c and r["kind"].startswith("min_count")}) == 1
               for c in CONFIGS)
    lines.append("Minimum-word-count defense: '%s' repeated 5 and 60 times gave the same color in every config: %s"
                 % (MIN_COUNT_WORD, "yes" if same else "NO"))
    with open(os.path.join(RESULTS_DIR, "leak_demo.txt"), "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")
    with open(os.path.join(RESULTS_DIR, "leak_demo.csv"), "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)
    print("Saved to", RESULTS_DIR)


if __name__ == "__main__":
    run_leak_demo()
