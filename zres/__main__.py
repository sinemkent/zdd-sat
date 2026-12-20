"""Kullanım:
    python -m zres formul.cnf [--strategy mincount] [--proof ispat.drat]
                              [--timeout 60] [--trace]
"""

import argparse
import json

from . import dimacs
from .solver import solve, STRATEGIES


def main():
    ap = argparse.ArgumentParser(prog="zres", description="ZDD tabanlı DP/ZRes SAT çözücü")
    ap.add_argument("cnf")
    ap.add_argument("--strategy", choices=STRATEGIES, default="mincount")
    ap.add_argument("--proof", help="DRAT ispatının yazılacağı dosya")
    ap.add_argument("--timeout", type=float)
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--trace", action="store_true", help="adım adım düğüm/kloz sayılarını da yaz")
    args = ap.parse_args()

    _, clauses = dimacs.read(args.cnf)
    proof = open(args.proof, "w") if args.proof else None
    try:
        result, stats = solve(clauses, args.strategy, proof, args.timeout, args.seed)
    finally:
        if proof:
            proof.close()
    if not args.trace:
        stats.pop("trace")
    print(f"s {result}")
    print(json.dumps(stats, indent=2))


if __name__ == "__main__":
    main()
