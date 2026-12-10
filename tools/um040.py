"""um040.py: the addressing mode tables of the MC68040 User's Manual, sections 10.4, 10.6 and 10.7.2, from `pdftotext -layout`.
tables(path) -> {(title, variant): {ea: (calculate, lead, base)}}; variant 0/1 = T1/T2 where a cell has two values."""
import re
EAS = ["dn", "an", "ind", "post", "pre", "d16", "d16pc", "abs", "imm", "idx", "idxpc", "brx", "full", "mi", "mio", "pi", "pio"]
ROW = [("dn", r"Dn"), ("an", r"An"), ("post", r"\(An\)\+"), ("pre", r"[–-]\(An\)"), ("ind", r"\(An\)"), ("d16", r"\(d ?16,An\)"), ("d16pc", r"\(d ?16,PC\)"), ("abs", r"\(xxx\)\.W, \(xxx\)\.L"), ("imm", r"#<xxx>"),
       ("idx", r"\(d ?8 ?,An,Xn\)"), ("idxpc", r"\(d ?8 ?,PC,Xn\)"), ("brx", r"\((?:BR|An),Xn\)"), ("full", r"\(b(?:d| ?16),(?:BR|An),Xn\)"), ("mio", r"\(\[bd,(?:BR|An),Xn\],od\)"), ("mi", r"\(\[bd,(?:BR|An),Xn\]\)"),
       ("pio", r"\(\[bd,(?:BR|An)\],Xn,od\)"), ("pi", r"\(\[bd,(?:BR|An)\],Xn\)")]
E = r"\d+ ?L ?\+ ?\d+/\d+ ?L ?\+ ?\d+|\d+ ?L ?\+ ?\d+/\d+|\d+ ?L ?\+ ?\d+|\d+/\d+|\d+|—"
def cell(c, e):
    if "—" in (c, e): return None
    cs = [int(x) for x in c.split("/")]; m = re.findall(r"(?:(\d+)L\+)?(\d+)", e.replace(" ", ""))
    es = [(int(a or 0), int(b)) for a, b in m]
    if len(es) == 2 and "L" in e and e.replace(" ", "").count("L") == 1: es[1] = (es[0][0], es[1][1])     # "1L + 3/4"
    return [(cs[min(i, len(cs) - 1)], *es[min(i, len(es) - 1)]) for i in range(max(len(cs), len(es)))]
def rows(lines):
    for l in lines:
        s = l.strip()
        for name, pat in ROW:
            m = re.match(pat + r"(?=\s)", s)
            if m:
                rest = re.sub(r"(?<=\d) ?\*|(?<=[\d]) [a-e](?=\s|$)", "", s[m.end():]).strip()
                if re.match(r"[\d—]", rest): yield name, rest
                break
def grid(lines, columns):
    out = [{} for _ in range(columns)]
    for name, rest in rows(lines):
        m = re.fullmatch(r"\s+".join([rf"(\d+/\d+|\d+|—)\s+({E})"] * columns), rest)
        if not m: raise ValueError(f"{name}: {rest!r}")
        for i in range(columns):
            c = cell(m[2 * i + 1], m[2 * i + 2])
            if c: out[i][name] = c
    return out
def tables(path):
    L = open(path, encoding="utf-8", errors="replace").read().split("\n")
    at = lambda text, start=0: next(i for i in range(start, len(L)) if text in L[i])
    end = lambda i: next(j for j in range(i + 3, len(L)) if re.search(r"MOTOROLA\s+M68040 USER|M68040 USER.S MANUAL\s+MOTOROLA", L[j]))
    T = {}
    def put(first, titles, start=0, stop=None, skip=()):
        i = at(first, start); body = L[i + 1:stop or end(i)]
        # a table may drop its own title row into the next line
        for t, g in zip(titles, grid(body, len(titles))):
            if t: T[t] = g
        return i
    b = at("10.6 INTEGER UNIT INSTRUCTION TIMINGS", 17000)
    put("ADD, AND, EOR, OR,", ["add", "adda", "addi"], b)
    put("ADDQ, SUBQ", ["addq", "asl", "shift"], b)
    put("BCHG, BCLR, BSET", ["bset", "bfchg", "bfext"], b)
    put("BFFFO a,b", ["bfffo", "bfins", "bftst"], b)
    put("CHKc,d (<ea>, Dn)", ["btst", "cas", "chk"], b)
    put("CHK2*", ["chk2", "clr", "cmp"], b)
    put("CMPA.L", ["cmpa", "cmpi", "cmp2"], b)
    put("DIVS.W, DIVU.W*", ["divw", "divl", "jmp"], b)
    put("JSR", ["jsr", "lea", "fromccr"], b)
    put("MOVE to CCR", ["toccr", "fromsr", "tosr"], b)
    put("MOVES <ea>,An*", ["movesa", "movesd", "movesr"], b)
    put("MULS.W/L*", ["muls", "mulu", "nbcd"], b)
    put("NEG, NEGX, NOT", ["neg", "pea", "rol"], b)
    put("ROXL, ROXR", ["rox", "scc", "suba"], b)
    put("TAS *", ["tas"], b)
    # MOVEA and MOVEM: the cells of MOVEM have the register counts in them
    i = at("MOVEA.L a", b); T["movea"], T["movemto"], T["movemfrom"] = {}, {}, {}
    for name, rest in rows(L[i + 1:end(i)]):
        r = re.sub(r"\s*\+\s*D'?\s*\+\s*A'?", "", rest); m = re.fullmatch(rf"({E})\s+({E})\s+({E})\s+({E})\s+({E})\s+({E})", r)
        if not m: raise ValueError((name, r))
        for k, t in enumerate(("movea", "movemto", "movemfrom")):
            c = cell(m[2 * k + 1], m[2 * k + 2])
            if c: T[t][name] = c
    # 10.4: four blocks of destinations
    i = at("10.4 MOVE INSTRUCTION TIMING", 17000); j = at("10.4 MOVE INSTRUCTION TIMING (Continued)"); k = at("10.5 MISC", j)
    s1 = next(n for n in range(i, j) if re.match(r"\s+–\(An\)\s+\(d16,An\)", L[n])); s2 = next(n for n in range(j, k) if re.match(r"\s+\(\[bd,An,Xn\],od\)\s+\(\[bd,An\],Xn\)", L[n]))
    for lo, hi, names in ((i, s1, ("dn", "ind", "post")), (s1 + 1, j, ("pre", "d16", "abs")), (j, s2, ("idx", "full", "mi")), (s2 + 1, k, ("mio", "pi", "pio"))):
        for n, g in zip(names, grid(L[lo:hi], 3)): T["move_" + n] = g
    # 10.7.2
    c = at("FABS, FADD, FCMP, FDIV"); d = at("Double Precision", c); d = next(n for n in range(d, d + 5) if "Double" in L[n])
    for n, g in zip(("fbw", "fl", "fs"), grid([l for l in L[c:d] if "FPn" not in l], 3)): T[n] = g
    for n, g in zip(("fd", "fx"), grid([l for l in L[d:end(d)] if "FPn" not in l], 2)): T[n] = g
    c = at("FMOVE FPn,<ea> *")
    for n, g in zip(("foi", "fosd", "fox"), grid(L[c:end(c)], 3)): T[n] = g
    c = at("FMOVE/FMOVEM to/from")
    for n, g in zip(("fctl", "fmovem", "fscc"), grid(L[c:end(c)], 3)): T[n] = g
    for title, n in (("FSAVE <ea>*", "fsave"), ("FRESTORE <ea>*", "frestore")):
        c = at(title); T[n] = grid([l for l in L[c:end(c)] if "FPn" not in l], 3)[0]
    return T
if __name__ == "__main__":
    import sys
    T = tables(sys.argv[1])
    for t, g in T.items(): print(t, {e: (c[0] if len(c) == 1 else c) for e, c in g.items()})
    print(len(T), sum(len(g) for g in T.values()))
