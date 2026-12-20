"""Deneylerde kullanılan formül aileleri. Her fonksiyon (nvars, clauses) döndürür.

    php(n)                  güvercin yuvası: n+1 güvercin, n yuva (UNSAT)
    tseitin_grid(w, h)      ızgara grafında tek yüklü Tseitin/parite (UNSAT)
    urquhart(n, d, seed)    rastgele d-düzenli grafta Tseitin, Urquhart benzeri (UNSAT)
    mutilated_chessboard(n) iki köşesi kesik n x n tahtayı domino ile döşeme (UNSAT)
    parity_chains(n, seed)  aynı XOR'un iki farklı zincirle 0 ve 1 diye kodlanması (UNSAT)
    random_ksat(n, m, k, seed)  rastgele k-SAT (SAT ya da UNSAT)
"""

import itertools
import random


class _Vars:
    def __init__(self):
        self.n = 0
        self.names = {}

    def __call__(self, key):
        if key not in self.names:
            self.n += 1
            self.names[key] = self.n
        return self.names[key]


def _xor_clauses(lits, parity):
    """lits'in XOR'u == parity koşulunun CNF'i (2^(k-1) kloz)."""
    out = []
    k = len(lits)
    for signs in itertools.product((0, 1), repeat=k):
        # Yasaklanan atama: bit toplamı != parity olanlar
        if sum(signs) % 2 != parity:
            out.append([-l if s else l for l, s in zip(lits, signs)])
    return out


def php(n):
    V = _Vars()
    cl = [[V((p, h)) for h in range(n)] for p in range(n + 1)]
    for h in range(n):
        for p, q in itertools.combinations(range(n + 1), 2):
            cl.append([-V((p, h)), -V((q, h))])
    return V.n, cl


def tseitin(edges, charge):
    V = _Vars()
    inc = {}
    for i, (a, b) in enumerate(edges):
        e = V(("e", i))
        inc.setdefault(a, []).append(e)
        inc.setdefault(b, []).append(e)
    cl = []
    for v in sorted(inc):
        cl += _xor_clauses(inc[v], charge.get(v, 0))
    return V.n, cl


def tseitin_grid(w, h):
    edges = []
    for x in range(w):
        for y in range(h):
            if x + 1 < w:
                edges.append(((x, y), (x + 1, y)))
            if y + 1 < h:
                edges.append(((x, y), (x, y + 1)))
    return tseitin(edges, {(0, 0): 1})  # toplam yük tek -> UNSAT


def _random_regular(n, d, rng):
    for _ in range(1000):
        stubs = [v for v in range(n) for _ in range(d)]
        rng.shuffle(stubs)
        edges = set()
        ok = True
        for a, b in zip(stubs[::2], stubs[1::2]):
            if a == b or (min(a, b), max(a, b)) in edges:
                ok = False
                break
            edges.add((min(a, b), max(a, b)))
        if ok:
            return sorted(edges)
    raise RuntimeError("düzenli graf üretilemedi")


def urquhart(n, d=3, seed=0):
    if n * d % 2:
        raise ValueError("n*d çift olmalı")
    edges = _random_regular(n, d, random.Random(seed))
    return tseitin(edges, {0: 1})


def mutilated_chessboard(n):
    if n % 2:
        raise ValueError("n çift olmalı")
    cells = {(x, y) for x in range(n) for y in range(n)} - {(0, 0), (n - 1, n - 1)}
    V = _Vars()
    cover = {c: [] for c in cells}
    for (x, y) in sorted(cells):
        for nb in ((x + 1, y), (x, y + 1)):
            if nb in cells:
                d = V(((x, y), nb))
                cover[(x, y)].append(d)
                cover[nb].append(d)
    cl = []
    for c in sorted(cells):
        ds = cover[c]
        cl.append(list(ds))
        cl += [[-a, -b] for a, b in itertools.combinations(ds, 2)]
    return V.n, cl


def parity_chains(n, seed=0):
    """x1 ⊕ ... ⊕ xn = 1 (doğal sırayla zincir) ve = 0 (karışık sırayla zincir)."""
    rng = random.Random(seed)
    V = _Vars()
    xs = [V(("x", i)) for i in range(n)]
    cl = []

    def chain(order, parity, tag):
        t = order[0]
        for i, x in enumerate(order[1:]):
            nt = V((tag, i))
            cl.extend(_xor_clauses([t, x, nt], 0))  # nt = t ⊕ x
            t = nt
        cl.append([t] if parity else [-t])

    chain(xs, 1, "a")
    perm = xs[:]
    rng.shuffle(perm)
    chain(perm, 0, "b")
    return V.n, cl


def random_ksat(n, m, k=3, seed=0):
    rng = random.Random(seed)
    cl = []
    for _ in range(m):
        vs = rng.sample(range(1, n + 1), k)
        cl.append([v if rng.random() < 0.5 else -v for v in vs])
    return n, cl


FAMILIES = {
    "php": php,
    "tseitin_grid": tseitin_grid,
    "urquhart": urquhart,
    "mutilated": mutilated_chessboard,
    "parity": parity_chains,
    "random3sat": random_ksat,
}
