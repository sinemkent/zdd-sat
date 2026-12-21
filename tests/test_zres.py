import itertools
import os
import random
import shutil
import subprocess
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from zres import ZDD, solve, STRATEGIES  # noqa: E402
from zres import dimacs  # noqa: E402
from generators import families as fam  # noqa: E402


# ---------------------------------------------------------------- yardımcılar
def brute_sat(nvars, clauses):
    for bits in itertools.product((False, True), repeat=nvars):
        if all(any(bits[abs(l) - 1] == (l > 0) for l in c) for c in clauses):
            return True
    return False


def rand_family(rng, nvars, nsets, maxlen):
    fam_ = set()
    for _ in range(nsets):
        k = rng.randint(0, maxlen)
        vs = rng.sample(range(1, nvars + 1), min(k, nvars))
        fam_.add(frozenset(v if rng.random() < 0.5 else -v for v in vs))
    return fam_


def build(z, sets):
    f = 0
    for s in sets:
        f = z.union(f, z.from_clause(s))
    return f


def as_sets(z, f):
    return {frozenset(c) for c in z.enumerate(f)}


# ---------------------------------------------------------------- ZDD işlemleri
def test_zdd_ops_match_python_sets():
    rng = random.Random(1)
    for _ in range(300):
        z = ZDD()
        A = {s for s in rand_family(rng, 5, 8, 4) if not any(-l in s for l in s)}
        B = {s for s in rand_family(rng, 5, 8, 4) if not any(-l in s for l in s)}
        a, b = build(z, A), build(z, B)
        assert as_sets(z, a) == A
        assert as_sets(z, z.union(a, b)) == A | B
        assert as_sets(z, z.diff(a, b)) == A - B
        assert z.count(a) == len(A)
        assert z.has_empty(a) == (frozenset() in A)

        prod = {x | y for x in A for y in B if not any(-l in (x | y) for l in (x | y))}
        assert as_sets(z, z.product(a, b)) == prod

        nosup = {x for x in A if not any(y <= x for y in B)}
        assert as_sets(z, z.nosup(a, b)) == nosup

        minimal = {x for x in A if not any(y < x for y in A)}
        assert as_sets(z, z.minimal(a)) == minimal

        for lit in (1, -1, 3, -5):
            idx = 2 * (abs(lit) - 1) + (lit < 0)
            assert as_sets(z, z.subset1(a, idx)) == {s - {lit} for s in A if lit in s}
            assert as_sets(z, z.subset0(a, idx)) == {s for s in A if lit not in s}


# ---------------------------------------------------------------- çözücü
def test_solver_matches_brute_force():
    rng = random.Random(7)
    for trial in range(400):
        n = rng.randint(1, 8)
        m = rng.randint(1, 30)
        cls = [[v if rng.random() < 0.5 else -v
                for v in rng.sample(range(1, n + 1), rng.randint(1, min(3, n)))]
               for _ in range(m)]
        expected = "SAT" if brute_sat(n, cls) else "UNSAT"
        for strat in STRATEGIES:
            res, _ = solve(cls, strat, seed=trial)
            assert res == expected, (cls, strat)


def test_edge_cases():
    assert solve([])[0] == "SAT"
    assert solve([[]])[0] == "UNSAT"
    assert solve([[1], [-1]])[0] == "UNSAT"
    assert solve([[1, -1]])[0] == "SAT"


def test_families_are_unsat():
    cases = [
        fam.php(4),
        fam.tseitin_grid(3, 3),
        fam.urquhart(8, 3, seed=1),
        fam.mutilated_chessboard(4),
        fam.parity_chains(6, seed=2),
    ]
    for nv, cls in cases:
        for strat in STRATEGIES:
            assert solve(cls, strat)[0] == "UNSAT"


def test_dimacs_roundtrip():
    nv, cls = fam.php(3)
    nv2, cls2 = dimacs.parse(dimacs.dumps(nv, cls, "deneme"))
    assert nv2 == nv and cls2 == cls


# ---------------------------------------------------------------- DRAT ispatı
DRAT_TRIM = shutil.which("drat-trim") or os.environ.get("DRAT_TRIM")


def test_drat_proofs_verify():
    if not DRAT_TRIM:
        import pytest
        pytest.skip("drat-trim bulunamadı")
    with tempfile.TemporaryDirectory() as d:
        for name, (nv, cls) in {
            "php4": fam.php(4),
            "grid3": fam.tseitin_grid(3, 3),
            "mut4": fam.mutilated_chessboard(4),
            "par6": fam.parity_chains(6, seed=2),
        }.items():
            cnf, prf = os.path.join(d, name + ".cnf"), os.path.join(d, name + ".drat")
            dimacs.write(cnf, nv, cls)
            with open(prf, "w") as fh:
                assert solve(cls, "mincount", proof=fh)[0] == "UNSAT"
            out = subprocess.run([DRAT_TRIM, cnf, prf], capture_output=True, text=True).stdout
            assert "s VERIFIED" in out, (name, out[-500:])


# ---------------------------------------------------------------- basit RUP denetleyicisi
def rup_check(clauses, proof_text):
    """Her eklenen kloz, o anki veritabanına göre birim yayılımla (RUP)
    türetilebiliyor mu ve sonunda boş kloz ekleniyor mu? drat-trim'in
    küçük örnekler için yavaş ama basit bir eşdeğeri (RAT kontrolü yok)."""
    db = {}

    def add(c):
        k = frozenset(c)
        db[k] = db.get(k, 0) + 1

    def is_rup(c):
        assign = {-l for l in c}
        changed = True
        while changed:
            changed = False
            for k in db:
                if any(l in assign for l in k):
                    continue
                free = [l for l in k if -l not in assign]
                if not free:
                    return True
                if len(free) == 1:
                    assign.add(free[0])
                    changed = True
        return False

    for c in clauses:
        add(c)
    got_empty = False
    for line in proof_text.splitlines():
        toks = line.split()
        if not toks:
            continue
        if toks[0] == "d":
            k = frozenset(int(t) for t in toks[1:-1])
            db[k] -= 1
            if db[k] == 0:
                del db[k]
            continue
        c = [int(t) for t in toks[:-1]]
        if not is_rup(c):
            return False
        add(c)
        got_empty |= not c
    return got_empty


def test_drat_proofs_rup_check():
    import io
    for nv, cls in [fam.php(4), fam.tseitin_grid(3, 3), fam.mutilated_chessboard(4),
                    fam.parity_chains(6, seed=2), fam.urquhart(10, 3, seed=1)]:
        for strat in STRATEGIES:
            buf = io.StringIO()
            assert solve(cls, strat, proof=buf)[0] == "UNSAT"
            assert rup_check(cls, buf.getvalue())
    # bozuk ispat reddedilmeli
    nv, cls = fam.php(3)
    assert not rup_check(cls, "1 0\n0\n")


def test_binate_unate_counts():
    # x1 sadece pozitif (unate), x2 hem + hem - (binate)
    cls = [[1, 2], [1, -2], [2, 3], [-2, 3]]
    for strat in STRATEGIES:
        res, st = solve(cls, strat)
        assert res == "SAT"
        assert st["binate_steps"] + st["unate_steps"] == st["steps"]
    # mincount ve minnodes unate değişkeni önce elemeli
    _, st = solve(cls, "minnodes")
    assert st["trace"][0]["kind"] == "unate"
    # güvercin yuvasında her eleme binate
    _, st = solve(fam.php(4)[1], "natural")
    assert st["unate_steps"] == 0 and st["binate_steps"] == st["steps"]
    assert st["kept_resolvents"] <= st["resolvents"]
