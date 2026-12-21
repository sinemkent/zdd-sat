"""Deney scripti: her aile ve boyut için ZRes'i farklı stratejilerle çalıştırır,
istenirse CaDiCaL (pysat) ile karşılaştırır, sonuçları CSV'ye yazar.

    python benchmarks/run.py --timeout 60 --out benchmarks/results.csv
    python benchmarks/run.py --quick          # hızlı deneme

Her çalıştırma ayrı bir süreçte yapılır; böylece bellek patlaması tüm
deneyi durdurmaz.
"""

import argparse
import csv
import multiprocessing as mp
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from zres import solve  # noqa: E402
from generators import families as fam  # noqa: E402

SUITE = {
    "php":          (fam.php,                                  [4, 5, 6, 7, 8]),
    "tseitin_grid": (lambda n: fam.tseitin_grid(n, n),         [3, 4, 5, 6, 7]),
    "urquhart":     (lambda n: fam.urquhart(n, 3, seed=1),     [10, 20, 30, 40, 60]),
    "mutilated":    (fam.mutilated_chessboard,                 [4, 6, 8, 10]),
    "parity":       (lambda n: fam.parity_chains(n, seed=1),   [10, 20, 40, 80, 160]),
    "random3sat":   (lambda n: fam.random_ksat(n, round(4.26 * n), 3, seed=1), [10, 20, 30, 40]),
}
QUICK = {k: (g, ns[:2]) for k, (g, ns) in SUITE.items()}


def _zres_worker(cls, strategy, timeout, q):
    r, st = solve(cls, strategy, timeout=timeout)
    st.pop("trace", None)
    q.put((r, st))


def run_zres(cls, strategy, timeout):
    q = mp.Queue()
    p = mp.Process(target=_zres_worker, args=(cls, strategy, timeout, q))
    p.start()
    p.join(timeout + 30)
    if p.is_alive():
        p.kill()
        return "TIMEOUT", {}
    if p.exitcode != 0:
        return "MEMOUT", {}
    return q.get()


def _cdcl_worker(cls, q):
    from pysat.solvers import Cadical153
    t = time.perf_counter()
    with Cadical153(bootstrap_with=cls) as s:
        r = s.solve()
    q.put((("SAT" if r else "UNSAT"), time.perf_counter() - t))


def run_cdcl(cls, timeout):
    try:
        import pysat.solvers  # noqa: F401
    except ImportError:
        return None, None
    q = mp.Queue()
    p = mp.Process(target=_cdcl_worker, args=(cls, q))
    p.start()
    p.join(timeout)
    if p.is_alive():
        p.kill()
        return "TIMEOUT", timeout
    return q.get()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--timeout", type=float, default=60)
    ap.add_argument("--strategies", default="natural,mincount,minnodes")
    ap.add_argument("--families", default=",".join(SUITE))
    ap.add_argument("--quick", action="store_true")
    ap.add_argument("--out", default="benchmarks/results.csv")
    a = ap.parse_args()

    suite = QUICK if a.quick else SUITE
    cols = ["family", "n", "vars", "clauses", "solver", "result", "time",
            "steps", "peak_nodes", "peak_clauses",
            "binate_steps", "unate_steps", "resolvents", "kept_resolvents"]
    os.makedirs(os.path.dirname(a.out) or ".", exist_ok=True)
    with open(a.out, "w", newline="") as fh:
        w = csv.DictWriter(fh, cols)
        w.writeheader()
        for name in a.families.split(","):
            gen, ns = suite[name]
            for n in ns:
                nv, cls = gen(n)
                base = {"family": name, "n": n, "vars": nv, "clauses": len(cls)}
                r, t = run_cdcl(cls, a.timeout)
                if r is not None:
                    w.writerow({**base, "solver": "cadical", "result": r, "time": f"{t:.4f}"})
                for s in a.strategies.split(","):
                    r, st = run_zres(cls, s, a.timeout)
                    row = {**base, "solver": f"zres-{s}", "result": r,
                           "time": f"{st.get('time', a.timeout):.4f}",
                           "steps": st.get("steps", ""),
                           "peak_nodes": st.get("peak_nodes", ""),
                           "peak_clauses": st.get("peak_clauses", ""),
                           "binate_steps": st.get("binate_steps", ""),
                           "unate_steps": st.get("unate_steps", ""),
                           "resolvents": st.get("resolvents", ""),
                           "kept_resolvents": st.get("kept_resolvents", "")}
                    w.writerow(row)
                    fh.flush()
                    print(name, n, s, r, row["time"], row["peak_nodes"], flush=True)


if __name__ == "__main__":
    main()
