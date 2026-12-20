"""DIMACS CNF okuma/yazma."""


def parse(text):
    clauses, cur, nvars = [], [], 0
    for line in text.splitlines():
        line = line.strip()
        if not line or line[0] in "c%":
            continue
        if line[0] == "p":
            nvars = int(line.split()[2])
            continue
        for tok in line.split():
            l = int(tok)
            if l == 0:
                clauses.append(cur)
                cur = []
            else:
                cur.append(l)
                nvars = max(nvars, abs(l))
    if cur:
        clauses.append(cur)
    return nvars, clauses


def read(path):
    with open(path) as fh:
        return parse(fh.read())


def dumps(nvars, clauses, comment=None):
    out = []
    if comment:
        out += [f"c {line}" for line in comment.splitlines()]
    out.append(f"p cnf {nvars} {len(clauses)}")
    out += [" ".join(map(str, c)) + " 0" for c in clauses]
    return "\n".join(out) + "\n"


def write(path, nvars, clauses, comment=None):
    with open(path, "w") as fh:
        fh.write(dumps(nvars, clauses, comment))
