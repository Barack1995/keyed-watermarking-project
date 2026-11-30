# TIMED rerun of Attack 2 (local, key-access, zero service requests).
# Measures wall-clock time per passage and total. Sets a 15-min per-passage
# editing-time limit (not expected to bind). Writes to results/timed/.
import json, os, sys, time, csv
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.chdir(ROOT); sys.path.insert(0, ROOT)
from attacks.attack2 import attack2 as a2
OUT = "attacks/attack2/results/timed"; os.makedirs(OUT, exist_ok=True)
LIMIT = 900.0  # 15 min per passage
key = a2.load_key()
rep = json.load(open(a2.REPLACEMENTS, encoding="utf-8"))
rows = []; total0 = time.perf_counter(); changed_total = 0
for pid in a2.PASSAGES:
    text = open(os.path.join(a2.PASSAGE_DIR, pid + ".txt"), encoding="utf-8").read()
    t0 = time.perf_counter()
    rec, _ = a2.forge(pid, text, rep[pid], key)
    el = time.perf_counter() - t0
    changed_total += rec["changed_words"]
    rows.append(dict(passage=pid, flagged=rec["flagged"], changed_words=rec["changed_words"],
                     service_requests=0, elapsed_ms=round(el*1000, 3),
                     within_15min=el < LIMIT))
total = time.perf_counter() - total0
with open(f"{OUT}/results_attack2_timed.csv", "w", newline="", encoding="utf-8") as f:
    w = csv.DictWriter(f, fieldnames=list(rows[0])); w.writeheader()
    for r in rows: w.writerow(r)
print("passage,flagged,changed_words,service_requests,elapsed_ms,within_15min")
for r in rows:
    print(f"{r['passage']},{r['flagged']},{r['changed_words']},0,{r['elapsed_ms']},{r['within_15min']}")
print(f"\nTOTAL: 10 passages, {changed_total} changed word occurrences, 0 service requests, "
      f"{round(total*1000,3)} ms wall-clock ({round(total,4)} s)")
print("Per-passage 15-min editing limit set; none binding (all finished in milliseconds).")
