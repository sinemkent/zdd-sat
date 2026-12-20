"""Formül ailesinden DIMACS dosyası üret.

    python -m generators php 6 -o php6.cnf
    python -m generators urquhart 20 --seed 3 -o urq20.cnf
    python -m generators random3sat 50 --m 213 --seed 1 -o r50.cnf
"""

import argparse

from zres import dimacs
from .families import FAMILIES


def main():
    ap = argparse.ArgumentParser(prog="generators")
    ap.add_argument("family", choices=sorted(FAMILIES))
    ap.add_argument("n", type=int)
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--m", type=int, help="random3sat için kloz sayısı (varsayılan 4.26n)")
    ap.add_argument("-o", "--out", required=True)
    a = ap.parse_args()

    f = a.family
    if f == "tseitin_grid":
        nv, cl = FAMILIES[f](a.n, a.n)
    elif f in ("urquhart",):
        nv, cl = FAMILIES[f](a.n, 3, a.seed)
    elif f == "parity":
        nv, cl = FAMILIES[f](a.n, a.seed)
    elif f == "random3sat":
        nv, cl = FAMILIES[f](a.n, a.m or round(4.26 * a.n), 3, a.seed)
    else:
        nv, cl = FAMILIES[f](a.n)
    dimacs.write(a.out, nv, cl, f"{f} n={a.n} seed={a.seed}")
    print(f"{a.out}: {nv} değişken, {len(cl)} kloz")


if __name__ == "__main__":
    main()
