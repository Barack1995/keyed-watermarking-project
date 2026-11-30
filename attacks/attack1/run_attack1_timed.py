# TIMED rerun of the Attack 1 artificial demonstration (separate run).
# Sets a 15-min editing-time limit for word substitution and a separate
# 15-min limit shared by the three character tests. Records wall-clock time.
# Writes to attacks/attack1/results/timed/ so the original run is preserved.
# Does NOT delete any file (restores config by overwriting it).
import csv, json, os, subprocess, sys, time
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.chdir(ROOT); sys.path.insert(0, ROOT)
from service import config
from attacks.attack1 import attack1
from attacks.attack1.attack1 import char_case, char_punct, char_zwsp, submit, altered_words

ALICE = "secrets/alice_token.txt"
DATA = "attacks/attack1/data"; OUT = "attacks/attack1/results/timed"
os.makedirs(OUT, exist_ok=True)
WM = open(f"{DATA}/artificial_watermarked.txt", encoding="utf-8").read()
groups = json.load(open(f"{DATA}/synonym_groups.json", encoding="utf-8"))["groups"]
TIME_LIMIT = 900  # 15 minutes

class Run:
    def __init__(self): self.req = 0; self.rej = 0
    def ask(self, p):
        out = subprocess.run([sys.executable, "client.py", "--token-file", ALICE, "--detect", p],
                             capture_output=True, text=True).stdout
        self.req += 1
        try: a = json.loads(out)
        except ValueError: a = {"outcome": "error"}
        if a.get("outcome") != "ok": self.rej += 1
        return a

config.set_switches(RESPONSE_MODE="score", RATE_LIMIT_ENABLED=False)
rows = []

# --- word substitution: query budget 100 AND 15-min time limit ---
run = Run(); t0 = time.perf_counter()
def hb(): return run.req < 100 and (time.perf_counter() - t0) < TIME_LIMIT
text, flagged, q, changed = attack1.word_substitution(WM, groups, run.ask, hb)
el = time.perf_counter() - t0
rows.append(dict(variant="word_substitution", requests=run.req, rejections=run.rej,
                 flagged_after=flagged, changed_units=changed, elapsed_sec=round(el, 4)))

# --- three character tests: fresh copy each, shared 15-min limit ---
runc = Run(); tc0 = time.perf_counter()
for name, fn in (("char_case", char_case), ("char_punct", char_punct), ("char_zwsp", char_zwsp)):
    ts = time.perf_counter()
    if (time.perf_counter() - tc0) >= TIME_LIMIT:
        rows.append(dict(variant=name, requests=0, rejections=0, flagged_after=None,
                         changed_units=0, elapsed_sec=0.0)); continue
    edited = fn(WM)
    before = runc.rej
    ans = submit(edited, runc.ask)
    te = time.perf_counter() - ts
    fl = bool(ans.get("flagged")) if ans.get("outcome") == "ok" else None
    rows.append(dict(variant=name, requests=1, rejections=runc.rej - before,
                     flagged_after=fl, changed_units=altered_words(WM, edited),
                     elapsed_sec=round(te, 4)))
char_total = time.perf_counter() - tc0

# restore default config by OVERWRITING (no delete)
config.set_switches(RESPONSE_MODE="score", RATE_LIMIT_ENABLED=True)

with open(f"{OUT}/results_attack1_timed.csv", "w", newline="", encoding="utf-8") as f:
    w = csv.DictWriter(f, fieldnames=["variant","requests","rejections","flagged_after","changed_units","elapsed_sec"])
    w.writeheader()
    for r in rows: w.writerow(r)

print("variant,requests,rejections,flagged_after,changed_units,elapsed_sec")
for r in rows:
    print(f"{r['variant']},{r['requests']},{r['rejections']},{r['flagged_after']},{r['changed_units']},{r['elapsed_sec']}")
print(f"\nword_substitution elapsed: {rows[0]['elapsed_sec']}s (limit 900s, not binding)")
print(f"three character tests combined elapsed: {round(char_total,4)}s (shared limit 900s, not binding); total requests {runc.req}, rejections {runc.rej}")
print(f"grand total requests: {run.req + runc.req}")
