"""ZRes tarzı çözücü: Davis-Putnam değişken elemesini tüm kloz kümesi
üzerinde, ZDD ile sembolik olarak yapar (Chatalic & Simon, 2000).

Her adımda bir x değişkeni seçilir:
    Fp = x'i içeren klozlar (x çıkarılmış)
    Fn = ¬x'i içeren klozlar (¬x çıkarılmış)
    R  = x'i hiç içermeyen klozlar
    yeni F = R ⊎ minimal(Fp ⊗ Fn)
(⊗: totolojisiz çarpım, ⊎: subsumption'sız birleşim.)
Boş kloz ortaya çıkarsa UNSAT, hiç kloz kalmazsa SAT.

x yalnızca tek işaretle geçiyorsa (unate) Fp ya da Fn boştur ve x'li
klozlar hiç rezolvent üretmeden silinir. Gerçek iş, binate değişkenlerde
yapılır.
"""

import random
import time

from .zdd import ZDD, EMPTY, Timeout, NodeLimit

STRATEGIES = ("natural", "mincount", "minnodes", "random")


def _eliminate(z, F, v):
    p, n = 2 * v, 2 * v + 1
    Fp = z.subset1(F, p)
    Fn = z.subset1(F, n)
    R = z.subset0(z.subset0(F, p), n)
    prod = z.product(Fp, Fn)
    newF = z.sf_union(R, z.minimal(prod))
    return newF, Fp, Fn, R, prod


def _dp_costs(z, F, vs):
    """Klasik DP maliyeti: eleme sonrası kloz sayısındaki artış."""
    memo, costs = {}, {}
    for v in vs:
        cp = z.count(z.subset1(F, 2 * v), memo)
        cn = z.count(z.subset1(F, 2 * v + 1), memo)
        costs[v] = cp * cn - cp - cn
    return costs


def _pick(z, F, strategy, rng, lookahead=4):
    vs = sorted(z.support(F))
    if strategy == "natural":
        return vs[0]
    if strategy == "random":
        return rng.choice(vs)
    if strategy == "mincount":
        costs = _dp_costs(z, F, vs)
        # Unate değişkenlerin maliyeti negatiftir, hep önce seçilirler.
        return min(vs, key=lambda v: (costs[v], v))
    # minnodes: ZDD boyutuna bakan bakış-ileri sezgisi. Unate değişken varsa
    # hemen o elenir. Yoksa ZDD'nin köküne en yakın `lookahead` değişken
    # (köke yakın değişkeni elemek ucuzdur) gerçekten elenir ve ortaya çıkan
    # ZDD'si en küçük olan seçilir. Kloz sayısına hiç bakılmaz. Seçilenin
    # elemesi önbellekte kaldığı için ana döngüde ikinci kez hesaplanmaz.
    occ = z.literal_nodes(F)
    for v in vs:
        if not occ.get(2 * v) or not occ.get(2 * v + 1):
            return v
    cands = vs[:lookahead]
    return min(cands, key=lambda v: (z.size(_eliminate(z, F, v)[0]), v))


def solve(clauses, strategy="mincount", proof=None, timeout=None, seed=0,
          max_nodes=2_000_000):
    """clauses: DIMACS literal listeleri. proof: DRAT yazılacak dosya nesnesi.

    Dönüş: (sonuç, istatistik). Sonuç "SAT", "UNSAT", "TIMEOUT" ya da
    "MEMOUT" (ZDD düğüm tablosu max_nodes'u aştı).
    """
    if strategy not in STRATEGIES:
        raise ValueError(f"bilinmeyen strateji: {strategy}")
    rng = random.Random(seed)
    start = time.perf_counter()
    z = ZDD(start + timeout if timeout else None, max_nodes)
    stats = {"steps": 0, "binate_steps": 0, "unate_steps": 0,
             "resolvents": 0, "kept_resolvents": 0, "trace": []}

    try:
        F = EMPTY
        for c in clauses:
            if any(-l in c for l in c):
                continue  # girdideki totoloji
            F = z.union(F, z.from_clause(c))
        F = z.minimal(F)
        stats.update(initial_clauses=z.count(F), initial_nodes=z.size(F))
        stats.update(peak_nodes=stats["initial_nodes"], peak_clauses=stats["initial_clauses"])

        while True:
            if z.has_empty(F):
                result = "UNSAT"
                break
            if F == EMPTY:
                result = "SAT"
                break

            v = _pick(z, F, strategy, rng)
            newF, Fp, Fn, R, prod = _eliminate(z, F, v)

            # binate/unate kaydı: x hem + hem - geçiyorsa binate'tir ve
            # rezolvent üretir; tek işaretliyse (unate) klozları silinir.
            binate = Fp != EMPTY and Fn != EMPTY
            n_res = z.count(prod) if binate else 0
            n_kept = z.count(z.diff(newF, R)) if binate else 0
            stats["binate_steps" if binate else "unate_steps"] += 1
            stats["resolvents"] += n_res
            stats["kept_resolvents"] += n_kept

            if proof is not None:
                # Yeni klozların hepsi, F'deki iki klozun rezolventidir -> RUP.
                # Önce eklemeler, sonra silmeler.
                for c in z.enumerate(z.diff(newF, F)):
                    proof.write(" ".join(map(str, c)) + " 0\n")
                for c in z.enumerate(z.diff(F, newF)):
                    proof.write("d " + " ".join(map(str, c)) + " 0\n")

            F = newF
            stats["steps"] += 1
            nodes, cl = z.size(F), z.count(F)
            stats["peak_nodes"] = max(stats["peak_nodes"], nodes)
            stats["peak_clauses"] = max(stats["peak_clauses"], cl)
            stats["trace"].append({"var": v + 1, "kind": "binate" if binate else "unate",
                                   "pos": z.count(Fp), "neg": z.count(Fn),
                                   "resolvents": n_res, "kept": n_kept,
                                   "nodes": nodes, "clauses": cl})

            # Çöp toplama: tablo canlı düğümlerin çok üstüne çıktıysa yeniden kur.
            if len(z.var) > 4 * nodes + 200_000:
                z, (F,) = z.rebuilt([F])
            else:
                z.clear_cache()
    except Timeout:
        result = "TIMEOUT"
    except NodeLimit:
        result = "MEMOUT"

    stats["result"] = result
    stats["time"] = time.perf_counter() - start
    return result, stats
