"""Klozları (literal kümelerini) saklamak için küçük, saf Python bir ZDD kütüphanesi.

Literal kodlaması: DIMACS değişkeni x (1'den başlar) için
    +x  -> 2*(x-1)
    -x  -> 2*(x-1) + 1
Küçük indeksli literaller köke daha yakındır. Böylece bir değişkenin +
ve - literalleri ZDD'de hep yan yana durur.

Düğüm 0 = boş aile (hiç kloz yok, yani "doğru" formül),
düğüm 1 = sadece boş kümeyi içeren aile ({∅}, yani boş kloz).
"""

import sys
import time

sys.setrecursionlimit(1_000_000)

EMPTY = 0
BASE = 1
_INF = 1 << 60


def lit_index(dimacs_lit):
    v = abs(dimacs_lit) - 1
    return 2 * v + (1 if dimacs_lit < 0 else 0)


def index_lit(idx):
    v = idx // 2 + 1
    return -v if idx & 1 else v


class Timeout(Exception):
    pass


class NodeLimit(Exception):
    pass


class ZDD:
    def __init__(self, deadline=None, max_nodes=None):
        self.var = [_INF, _INF]
        self.lo = [0, 0]
        self.hi = [0, 0]
        self.unique = {}
        self.cache = {}
        self.deadline = deadline      # time.perf_counter() değeri
        self.max_nodes = max_nodes    # tablo bu kadar düğümü geçerse dur

    # ------------------------------------------------------------ temel
    def node(self, v, lo, hi):
        if hi == EMPTY:  # sıfır bastırma kuralı
            return lo
        key = (v, lo, hi)
        n = self.unique.get(key)
        if n is None:
            n = len(self.var)
            self.var.append(v)
            self.lo.append(lo)
            self.hi.append(hi)
            self.unique[key] = n
            if n & 0x3FFF == 0:
                self._check_limits()
        return n

    def _check_limits(self):
        if self.max_nodes is not None and (
                len(self.var) > self.max_nodes or len(self.cache) > 3 * self.max_nodes):
            raise NodeLimit()
        if self.deadline is not None and time.perf_counter() > self.deadline:
            raise Timeout()

    def rebuilt(self, roots):
        """Sadece roots'tan erişilen düğümleri içeren yeni bir ZDD (çöp toplama)."""
        z = ZDD(self.deadline, self.max_nodes)
        m = {EMPTY: EMPTY, BASE: BASE}
        for r in roots:
            stack = [r]
            while stack:
                n = stack[-1]
                if n in m:
                    stack.pop()
                    continue
                lo, hi = self.lo[n], self.hi[n]
                if lo in m and hi in m:
                    m[n] = z.node(self.var[n], m[lo], m[hi])
                    stack.pop()
                else:
                    if lo not in m:
                        stack.append(lo)
                    if hi not in m:
                        stack.append(hi)
        return z, [m[r] for r in roots]

    def top(self, f):
        return self.var[f]

    def clear_cache(self):
        self.cache.clear()

    def from_clause(self, dimacs_clause):
        f = BASE
        for idx in sorted({lit_index(l) for l in dimacs_clause}, reverse=True):
            f = self.node(idx, EMPTY, f)
        return f

    # ------------------------------------------------------------ küme işlemleri
    def union(self, f, g):
        if f == EMPTY:
            return g
        if g == EMPTY or f == g:
            return f
        if f > g:
            f, g = g, f
        key = ("u", f, g)
        r = self.cache.get(key)
        if r is not None:
            return r
        vf, vg = self.var[f], self.var[g]
        if vf < vg:
            r = self.node(vf, self.union(self.lo[f], g), self.hi[f])
        elif vf > vg:
            r = self.node(vg, self.union(f, self.lo[g]), self.hi[g])
        else:
            r = self.node(vf, self.union(self.lo[f], self.lo[g]),
                          self.union(self.hi[f], self.hi[g]))
        self.cache[key] = r
        return r

    def diff(self, f, g):
        """f'de olup g'de olmayan kümeler."""
        if f == EMPTY or f == g:
            return EMPTY
        if g == EMPTY:
            return f
        key = ("d", f, g)
        r = self.cache.get(key)
        if r is not None:
            return r
        vf, vg = self.var[f], self.var[g]
        if vf < vg:
            r = self.node(vf, self.diff(self.lo[f], g), self.hi[f])
        elif vf > vg:
            r = self.diff(f, self.lo[g])
        else:
            r = self.node(vf, self.diff(self.lo[f], self.lo[g]),
                          self.diff(self.hi[f], self.hi[g]))
        self.cache[key] = r
        return r

    def subset1(self, f, l):
        """l literalini içeren kümeler, l çıkarılmış olarak."""
        if f <= BASE:
            return EMPTY
        t = self.var[f]
        if t > l:
            return EMPTY
        if t == l:
            return self.hi[f]
        key = ("s1", f, l)
        r = self.cache.get(key)
        if r is None:
            r = self.node(t, self.subset1(self.lo[f], l), self.subset1(self.hi[f], l))
            self.cache[key] = r
        return r

    def subset0(self, f, l):
        """l literalini içermeyen kümeler."""
        if f <= BASE:
            return f
        t = self.var[f]
        if t > l:
            return f
        if t == l:
            return self.lo[f]
        key = ("s0", f, l)
        r = self.cache.get(key)
        if r is None:
            r = self.node(t, self.subset0(self.lo[f], l), self.subset0(self.hi[f], l))
            self.cache[key] = r
        return r

    # ------------------------------------------------------------ değişken düzeyinde ayrıştırma
    def _split(self, f, v):
        """f'yi v değişkenine göre üçe böl: (v yok, +v var, -v var)."""
        p, n = 2 * v, 2 * v + 1
        fp = fn = EMPTY
        if self.var[f] == p:
            fp, f = self.hi[f], self.lo[f]
        if self.var[f] == n:
            fn, f = self.hi[f], self.lo[f]
        return f, fp, fn

    def _join(self, v, f0, fp, fn):
        return self.node(2 * v, self.node(2 * v + 1, f0, fn), fp)

    def _topvar(self, f, g):
        return min(self.var[f], self.var[g]) // 2

    def has_empty(self, f):
        """Ailede boş küme (boş kloz) var mı?"""
        while f > BASE:
            f = self.lo[f]
        return f == BASE

    # ------------------------------------------------------------ rezolüsyon işlemleri
    def product(self, f, g):
        """Tüm (a, b) çiftleri için a ∪ b; hem x hem ¬x içeren totolojiler atılır.

        f = x'i içeren klozlar (x çıkarılmış), g = ¬x'i içeren klozlar (¬x
        çıkarılmış) verilirse sonuç, x üzerindeki tüm rezolventlerdir.
        """
        if f == EMPTY or g == EMPTY:
            return EMPTY
        if f == BASE:
            return g
        if g == BASE:
            return f
        if f > g:
            f, g = g, f
        key = ("p", f, g)
        r = self.cache.get(key)
        if r is not None:
            return r
        v = self._topvar(f, g)
        f0, fp, fn = self._split(f, v)
        g0, gp, gn = self._split(g, v)
        P, U = self.product, self.union
        r0 = P(f0, g0)
        rp = U(U(P(f0, gp), P(fp, g0)), P(fp, gp))
        rn = U(U(P(f0, gn), P(fn, g0)), P(fn, gn))
        # fp x gn ve fn x gp totolojidir (v ve ¬v birlikte): atlanır.
        r = self._join(v, r0, rp, rn)
        self.cache[key] = r
        return r

    def nosup(self, f, g):
        """f'den, g'deki bir kümeyi kapsayan (onun üst kümesi olan) kümeleri sil."""
        if g == EMPTY:
            return f
        if f == EMPTY or g == BASE or f == g:
            return EMPTY
        if f == BASE:
            return EMPTY if self.has_empty(g) else BASE
        key = ("ns", f, g)
        r = self.cache.get(key)
        if r is not None:
            return r
        v = self._topvar(f, g)
        f0, fp, fn = self._split(f, v)
        g0, gp, gn = self._split(g, v)
        N = self.nosup
        r = self._join(v, N(f0, g0), N(N(fp, g0), gp), N(N(fn, g0), gn))
        self.cache[key] = r
        return r

    def minimal(self, f):
        """Başka bir kümenin kesin üst kümesi olan kümeleri sil (iç subsumption)."""
        if f <= BASE:
            return f
        key = ("m", f)
        r = self.cache.get(key)
        if r is not None:
            return r
        v = self.var[f] // 2
        f0, fp, fn = self._split(f, v)
        m0 = self.minimal(f0)
        r = self._join(v, m0, self.nosup(self.minimal(fp), m0),
                       self.nosup(self.minimal(fn), m0))
        self.cache[key] = r
        return r

    def sf_union(self, f, g):
        """Subsumption'sız birleşim: f ve g ayrı ayrı minimal olmalı."""
        g2 = self.nosup(g, f)
        f2 = self.nosup(f, g2)
        return self.union(f2, g2)

    # ------------------------------------------------------------ ölçümler
    def count(self, f, _memo=None):
        """Ailedeki küme (kloz) sayısı."""
        memo = {} if _memo is None else _memo
        stack = [f]
        while stack:
            n = stack[-1]
            if n <= BASE:
                memo[n] = n
                stack.pop()
                continue
            if n in memo:
                stack.pop()
                continue
            lo, hi = self.lo[n], self.hi[n]
            if lo in memo and hi in memo:
                memo[n] = memo[lo] + memo[hi]
                stack.pop()
            else:
                if lo not in memo:
                    stack.append(lo)
                if hi not in memo:
                    stack.append(hi)
        return memo[f]

    def size(self, f):
        """Erişilebilir iç düğüm sayısı."""
        seen = set()
        stack = [f]
        while stack:
            n = stack.pop()
            if n <= BASE or n in seen:
                continue
            seen.add(n)
            stack.append(self.lo[n])
            stack.append(self.hi[n])
        return len(seen)

    def support(self, f):
        """Ailede geçen değişkenler (0 tabanlı)."""
        seen, vs = set(), set()
        stack = [f]
        while stack:
            n = stack.pop()
            if n <= BASE or n in seen:
                continue
            seen.add(n)
            vs.add(self.var[n] // 2)
            stack.append(self.lo[n])
            stack.append(self.hi[n])
        return vs

    def literal_nodes(self, f):
        """Her literal için, f'de o literali test eden düğüm sayısı.

        Tek geçişte tüm değişkenler için hesaplanır. Bir değişkenin +x ya da
        -x düğümü hiç yoksa değişken unate'tir.
        """
        occ = {}
        seen = set()
        stack = [f]
        while stack:
            n = stack.pop()
            if n <= BASE or n in seen:
                continue
            seen.add(n)
            occ[self.var[n]] = occ.get(self.var[n], 0) + 1
            stack.append(self.lo[n])
            stack.append(self.hi[n])
        return occ

    def enumerate(self, f):
        """Tüm kümeleri DIMACS literal listeleri olarak üret."""
        stack = [(f, [])]
        while stack:
            n, path = stack.pop()
            if n == EMPTY:
                continue
            if n == BASE:
                yield [index_lit(i) for i in path]
                continue
            stack.append((self.lo[n], path))
            stack.append((self.hi[n], path + [self.var[n]]))
