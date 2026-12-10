#!/usr/bin/env python3
"""gen020.py <MC68020UM.txt> <out.tsv>: expected clocks of the 68020 from the MC68020 User's Manual, section 8.2.
The MOVE tables and the address tables are parsed from `pdftotext -layout MC68020UM.pdf`; the operation tables are typed in.
Columns: section, page, cache case, worst case, setup, assembly, machine code (assembled with vasm)."""
import subprocess, sys, tempfile, re
# Rows of the address tables, in one order for every table.
ROWS = ["Rn", "imm", "immL", "(An)", "(An)+", "-(An)", "d16", "abs.w", "abs.l", "idx", "d16idx", "(B)", "(d16,B)", "(d32,B)",
        "([B],I)", "([B],I,d16)", "([B],I,d32)", "([d16,B],I)", "([d16,B],I,d16)", "([d16,B],I,d32)", "([d32,B],I)", "([d32,B],I,d16)", "([d32,B],I,d32)"]
# The full index formats, as extension words behind a long index register (the first word without the register).
FULL = {"d16idx": "0920 1000", "(B)": "0990", "(d16,B)": "09a0 1000", "(d32,B)": "0930 00001000",
        "([B],I)": "0915", "([B],I,d16)": "0916 0010", "([B],I,d32)": "0917 00000010",
        "([d16,B],I)": "0921 1000", "([d16,B],I,d16)": "0922 1000 0010", "([d16,B],I,d32)": "0923 1000 00000010",
        "([d32,B],I)": "0935 00001000", "([d32,B],I,d16)": "0936 00001000 0010", "([d32,B],I,d32)": "0937 00001000 00000010"}
MODES = {"(An)": "({a})", "(An)+": "({a})+", "-(An)": "-({a})", "d16": "(16,{a})", "abs.w": "$4000.w", "abs.l": "$4000.l", "idx": "(8,{a},{x}.l)"}
def ea(row, a="a1", x="d3"): return MODES.get(row, MODES["idx"]).format(a=a, x=x)
class Fixture:
    def __init__(self, head): self.rows, self.head, self.seen = [], head, {}
    def add(self, sec, page, vals, asm, setup="-", src=None, dst=None):
        """src, dst: address rows with a full format, which replaces the brief word of d3 or d4."""
        self.rows.append((sec, page, vals, setup, asm, src if src in FULL_ALL else None, dst if dst in FULL_ALL else None))
    def write(self, path):
        code = assemble([r[4] for r in self.rows]); n = 0
        with open(path, "w") as f:
            f.write(self.head)
            for (sec, page, vals, setup, asm, src, dst), c in zip(self.rows, code):
                for brief, reg, row in (("3808", 3, src), ("4808", 4, dst)):
                    if row:
                        w = FULL_ALL[row].replace(" ", ""); assert c.count(brief) == 1, (asm, c)
                        c = c.replace(brief, f"{reg << 12 | int(w[:4], 16):04x}" + w[4:]); asm = asm.replace(f"(8,a{1 if reg == 3 else 2},d{reg}.l)", row + f"[d{reg}]")
                key = (c, setup)
                if key in self.seen: assert self.seen[key] == vals, (asm, vals, self.seen[key]); continue
                self.seen[key] = vals; n += 1
                f.write("\t".join([sec, page, *map(str, vals), setup, asm, c]) + "\n")
        print(f"rows={n}")
FULL_ALL = dict(FULL)
def assemble(asms):
    d = tempfile.mkdtemp()
    open(d + "/a.s", "w").write("\tmc68030\n\tfpu 1\n" + "".join(f"\torg ${0x100000 + i * 0x2000:x}\n\t{a}\n" for i, a in enumerate(asms)))
    r = subprocess.run(["vasmm68k_mot", "-quiet", "-no-opt", "-Fsrec", "-s37", "-m68030", "-o", d + "/a.srec", d + "/a.s"], capture_output=True, text=True)
    if "error" in r.stdout + r.stderr: sys.exit((r.stdout + r.stderr)[:3000])
    mem, out = {}, []
    for l in open(d + "/a.srec"):
        if l[:2] == "S3":
            n, ad = int(l[2:4], 16), int(l[4:12], 16)
            for j, b in enumerate(bytes.fromhex(l[12:12 + 2 * (n - 5)])): mem[ad + j] = b
    for i in range(len(asms)):
        a, b = 0x100000 + i * 0x2000, b""
        while a in mem: b += bytes([mem[a]]); a += 1
        out.append(b.hex())
    return out
# ---- the manual
def sections(text):
    t = re.sub(r"(d ?)(16|32|8) ", r"d\2", text)
    marks = [(m.start(), m.group(1)) for m in re.finditer(r"^ +(8\.2\.\d+) [A-Z]", t, re.M)]
    marks = marks[[m[1] for m in marks].index("8.2.1", 0):] if marks else []
    return {n: t[s:(marks + [(len(t), "")])[i + 1][0]] for i, (s, n) in enumerate(marks)}
def numbers(line): return [int(x) for x in re.findall(r"(\d+) ?\(\d/\d/\d\)", line)]
def address_table(text):
    """Lines with three cases, in the order of the table."""
    return [(re.split(r"\s{3,}| \d+ ?\(", l.strip())[0], numbers(l)[1:3]) for l in text.splitlines() if len(numbers(l)) == 3]
def move_tables(text):
    out = {}
    for case, key in (("CACHE CASE", 0), ("WORST CASE", 1)):
        a = text.index(case); b = text.find("WORST CASE", a + 10) if key == 0 else len(text)
        lines = [numbers(l) for l in text[a:b].splitlines() if len(numbers(l)) >= 6]
        assert len(lines) == 69, (case, len(lines))
        for i in range(23): out[key, i] = lines[i][1:] + lines[23 + i] + lines[46 + i]     # drop the An column, Dn is the same
    return out
DST = ["Rn", "(An)", "(An)+", "-(An)", "d16", "abs.w", "abs.l", "idx", *list(FULL)]
def main():
    s = sections(open(sys.argv[1], encoding="utf-8", errors="replace").read())
    F = Fixture("# Clocks of the 68020, MC68020 User's Manual section 8.2.  section\tpage\tcache case\tworst case\tsetup\tassembly\tcode\n")
    mv = move_tables(s["8.2.6"])
    fea, fi = ([v for _, v in address_table(s[k])] for k in ("8.2.1", "8.2.2"))
    fea = [fea[0], fea[9], fea[10], *fea[2:8], *fea[11:]]      # An and #<data>.B repeat their neighbours
    cea = [v for _, v in address_table(s["8.2.3"])]; ci = [v for _, v in address_table(s["8.2.4"])]; jea = [v for _, v in address_table(s["8.2.5"])]
    R = {n: i for i, n in enumerate(ROWS)}
    FEA = dict(zip(ROWS, fea)); assert len(fea) == 23, len(fea)
    CEA = dict(zip([r for r in ROWS if r not in ("imm", "immL")], [cea[0], *cea[2:]])); assert len(cea) == 22, len(cea)
    JEA = dict(zip(["(An)", "d16", *ROWS[7:]], jea)); assert len(jea) == 18, len(jea)
    # 8.2.2: pairs of a word and a long immediate.  The row (bd,PC) repeats (d32,B), and ([d16,B],I,d32) is missing.
    order = ["Rn", "(An)", "(An)+", "-(An)", "d16", "abs.w", "abs.l", "imm", "immL", "idx", "d16idx", "(B)", "bdpc", "(d16,B)", "(d32,B)",
             "([B],I)", "([B],I,d16)", "([B],I,d32)", "([d16,B],I)", "([d16,B],I,d16)", "([d32,B],I)", "([d32,B],I,d16)", "([d32,B],I,d32)"]
    # the immediate rows come as W,W  L,W  W,L  L,L
    i = order.index("imm") * 2; fi[i + 1], fi[i + 2] = fi[i + 1], fi[i + 2]
    assert len(fi) == 2 * len(order), len(fi)
    FI = {k: (fi[2 * j], fi[2 * j + 1]) for j, k in enumerate(order)}
    # 8.2.4: the same, without -(An) and the immediates.
    order = ["Rn", "(An)", "(An)+", "d16", "abs.w", "abs.l", "idx", "d16idx", "(B)", "bdpc", "(d16,B)", "(d32,B)", *ROWS[14:]]
    assert len(ci) == 2 * len(order), len(ci)
    CI = {k: ci[2 * j] for j, k in enumerate(order)}
    def plus(a, b): return (a[0] + b[0], a[1] + b[1])
    MEM = ROWS[3:]
    for i, src in enumerate(ROWS):
        for j, dst in enumerate(DST):
            for sz in "bwl":
                if src == "imm" and sz == "l" or src == "immL" and sz != "l": continue
                v = (mv[0, i][j], mv[1, i][j]); so = "d1" if src == "Rn" else "#$12" if src[:3] == "imm" else ea(src)
                F.add("8.2.6", "8-23..8-28", v, f"move.{sz} {so},{'d0' if dst == 'Rn' else ea(dst, 'a2', 'd4')}", src=src, dst=dst)
                if dst == "Rn" and sz != "b": F.add("8.2.6", "8-23..8-28", v, f"movea.{sz} {so},a0", src=src)
    for a, c, w in (("exg d0,d1", 2, 3), ("exg a0,a1", 2, 3), ("exg d0,a1", 2, 3), ("movec vbr,d0", 6, 7), ("movec cacr,d0", 6, 7), ("movec d1,vbr", 12, 13), ("movec d1,cacr", 12, 13), ("move.w sr,d0", 4, 5), ("move.w ccr,d0", 4, 5),
                    ("move.l usp,a0", 2, 3), ("move.l a1,usp", 2, 3), ("swap d0", 4, 4), ("movep.w d1,(16,a1)", 11, 11), ("movep.l d1,(16,a1)", 17, 17), ("movep.w (16,a1),d1", 12, 12), ("movep.l (16,a1),d1", 18, 18)): F.add("8.2.7", "8-29", (c, w), a)
    for k in ROWS:
        so = "d1" if k == "Rn" else "#$12" if k[:3] == "imm" else ea(k); fv = FEA[k]
        if k != "immL": F.add("8.2.7", "8-29", plus((4, 5), fv), f"move.w {so},ccr", src=k); F.add("8.2.7", "8-29", plus((8, 11), fv), f"move.w {so},sr", src=k)
        for sz in "bwl":
            if k == "imm" and sz == "l" or k == "immL" and sz != "l": continue
            for op in ("add", "sub", "cmp", "and", "or"):
                if k[:3] != "imm": F.add("8.2.8", "8-30", plus((2, 3), fv), f"{op}.{sz} {so},d0", src=k)
            if sz != "b":
                for op, b in (("adda", (2, 3)), ("suba", (2, 3)), ("cmpa", (4, 4))): F.add("8.2.8", "8-30", plus(b, fv), f"{op}.{sz} {so},a0", src=k)
        if k != "immL":
            for op, b in (("mulu.w", (27, 28)), ("muls.w", (27, 28)), ("divu.w", (44, 44)), ("divs.w", (56, 57))): F.add("8.2.8", "8-30", plus(b, fv), f"{op} {so},d0", src=k)
            F.add("8.2.16", "8-38", plus((8, 8), fv), f"chk.w {so},d4", "chk", src=k)
        if k != "imm" and k in FI:
            for op, b in (("mulu.l", (43, 44)), ("muls.l", (43, 44)), ("divu.l", (78, 79)), ("divs.l", (90, 91))): F.add("8.2.8", "8-30", plus(b, FI[k][0]), f"{op} {so},d0", src=k)
    for k in MEM:
        e, fv = ea(k), FEA[k]
        for sz in "bwl":
            for op in ("add", "sub", "and", "or", "eor"): F.add("8.2.8", "8-30", plus((4, 6), fv), f"{op}.{sz} d1,{e}", src=k)
            for op in ("addq", "subq"): F.add("8.2.9", "8-31", plus((4, 6), fv), f"{op}.{sz} #1,{e}", src=k)
            if k in FI:
                for op in ("addi", "subi", "andi", "ori", "eori", "cmpi"): F.add("8.2.9", "8-31", plus((2, 3) if op == "cmpi" else (4, 6), FI[k][sz == "l"]), f"{op}.{sz} #$12,{e}", src=k)
            for op, b, t in (("clr", (4, 6), CEA), ("neg", (4, 6), FEA), ("negx", (4, 6), FEA), ("not", (4, 6), FEA), ("tst", (2, 3), FEA)): F.add("8.2.11", "8-33", plus(b, t[k]), f"{op}.{sz} {e}", src=k)
        F.add("8.2.11", "8-33", plus((6, 6), CEA[k]), f"st {e}", src=k); F.add("8.2.11", "8-33", plus((6, 6), CEA[k]), f"sf {e}", src=k); F.add("8.2.11", "8-33", plus((12, 13), CEA[k]), f"tas {e}", src=k)
        for op, b in (("lsl", (5, 6)), ("lsr", (5, 6)), ("asl", (6, 7)), ("asr", (5, 6)), ("rol", (7, 7)), ("ror", (7, 7)), ("roxl", (5, 6)), ("roxr", (5, 6))): F.add("8.2.12", "8-34", plus(b, fv), f"{op}.w {e}", src=k)
        for op in ("btst", "bchg", "bclr", "bset"):
            F.add("8.2.13", "8-35", plus((4, 5), fv), f"{op} d1,{e}", src=k)
            if k in FI: F.add("8.2.13", "8-35", plus((4, 5), FI[k][0]), f"{op} #3,{e}", src=k)
        for op, c, w in (("sr", 5, 7), ("ccr", 5, 7)): F.add("8.2.7", "8-29", plus((c, w), CEA[k]), f"move.w {op},{e}", src=k)
        if k in CI:
            for s1, n in (("d5-d6", 2), ("d4-d7/a3-a5", 7)):
                if k == "(An)+": F.add("8.2.7", "8-29", plus((8 + 4 * n, 9 + 4 * n), CI[k]), f"movem.l {e},{s1}", src=k); continue
                for sz in "wl":
                    F.add("8.2.7", "8-29", plus((8 + 4 * n, 9 + 4 * n), CI[k]), f"movem.{sz} {e},{s1}", src=k); F.add("8.2.7", "8-29", plus((4 + 3 * n, 5 + 3 * n), CI[k]), f"movem.{sz} {s1},{e}", src=k)
            for sz in "bwl":
                F.add("8.2.7", "8-29", plus((7, 8), CI[k]), f"moves.{sz} {e},d0", src=k); F.add("8.2.7", "8-29", plus((5, 7), CI[k]), f"moves.{sz} d0,{e}", src=k)
                F.add("8.2.16", "8-38", plus((12, 13), CI[k]), f"cas.{sz} d0,d1,{e}", src=k); F.add("8.2.16", "8-38", plus((15, 16), CI[k]), f"cas.{sz} d0,d1,{e}", "cas", src=k)
        if k not in ("(An)+", "-(An)"):
            F.add("8.2.16", "8-38", plus((2, 3), CEA[k]), f"lea {e},a0", src=k); F.add("8.2.16", "8-38", plus((5, 6), CEA[k]), f"pea {e}", src=k)
            F.add("8.2.16", "8-38", plus((4, 7), JEA[k]), f"jmp {e}", src=k); F.add("8.2.16", "8-38", plus((5, 11), JEA[k]), f"jsr {e}", src=k)
            if k in FI:
                for sz in "bwl": F.add("8.2.8", "8-30", plus((18, 18), FI[k][0]), f"cmp2.{sz} {e},d0", src=k)
            for op, b4, b5 in (("bftst", (11, 12), (15, 16)), ("bfchg", (16, 16), (24, 24)), ("bfclr", (16, 16), (24, 24)), ("bfset", (16, 16), (24, 24)), ("bfexts", (13, 13), (18, 18)), ("bfextu", (13, 13), (18, 18)), ("bfins", (14, 15), (20, 21)), ("bfffo", (24, 24), (32, 32))):
                for fl, b in (("{4:8}", b4), ("{4:32}", b5)):
                    if k in CI: F.add("8.2.14", "8-36", plus(b, CI[k]), f"bfins d0,{e}{fl}" if op == "bfins" else f"{op} {e}{fl}" + (",d0" if op in ("bfexts", "bfextu", "bfffo") else ""), src=k)
    registers(F, {"8.2.9": "8-31", "8.2.10": "8-32", "8.2.11": "8-33", "8.2.12": "8-34", "8.2.13": "8-35", "8.2.14": "8-36", "8.2.15": "8-37", "8.2.16": "8-38", "8.2.17": "8-39"}, OPS020)
    coprocessor(F, False, lambda b, w: (b, w))
    F.write(sys.argv[2])
# ---- instructions without an address: (section, assembly, setup, values)
OPS020 = []
def op(sec, vals, *asms, setup="-"):
    for a in asms: OPS020.append((sec, a, setup, vals))
SZ = "bwl"
op("8.2.9", (2, 3), "moveq #1,d0", *[f"{o}.{s} #1,d0" for o in ("addq", "subq") for s in SZ], "addq.l #1,a0", "subq.w #1,a0")
for s, v in (("b", (4, 6)), ("w", (4, 6)), ("l", (6, 8))): op("8.2.9", v, *[f"{o}.{s} #$12,d0" for o in ("addi", "subi", "andi", "ori", "eori", "cmpi")])
op("8.2.10", (4, 5), "abcd d1,d0", "sbcd d1,d0"); op("8.2.10", (16, 17), "abcd -(a1),-(a2)", "sbcd -(a1),-(a2)")
op("8.2.10", (2, 3), *[f"{o}.{s} d1,d0" for o in ("addx", "subx") for s in SZ]); op("8.2.10", (12, 13), *[f"{o}.{s} -(a1),-(a2)" for o in ("addx", "subx") for s in SZ])
op("8.2.10", (9, 10), *[f"cmpm.{s} (a1)+,(a2)+" for s in SZ]); op("8.2.10", (6, 7), "pack d1,d0,#0"); op("8.2.10", (13, 13), "pack -(a1),-(a2),#0", "unpk -(a1),-(a2),#0"); op("8.2.10", (8, 9), "unpk d1,d0,#0")
op("8.2.11", (2, 3), *[f"{o}.{s} d0" for o in ("clr", "neg", "negx", "not", "tst") for s in SZ]); op("8.2.11", (4, 4), "ext.w d0", "ext.l d0", "extb.l d0", "st d0", "sf d0", "tas d0"); op("8.2.11", (6, 6), "nbcd d0")
op("8.2.12", (4, 4), *[f"{o}.{s} #3,d0" for o in ("lsl", "lsr") for s in SZ]); op("8.2.12", (6, 6), *[f"{o}.{s} d2,d0" for o in ("lsl", "lsr", "asr") for s in SZ], *[f"asr.{s} #3,d0" for s in SZ])
op("8.2.12", (8, 8), *[f"{o}.{s} {c},d0" for o in ("asl", "rol", "ror") for s in SZ for c in ("#3", "d2")]); op("8.2.12", (12, 12), *[f"{o}.{s} {c},d0" for o in ("roxl", "roxr") for s in SZ for c in ("#3", "d2")])
op("8.2.13", (4, 5), *[f"{o} {c},d0" for o in ("btst", "bchg", "bclr", "bset") for c in ("#3", "d1")])
op("8.2.14", (6, 7), "bftst d1{4:8}"); op("8.2.14", (12, 12), "bfchg d1{4:8}", "bfclr d1{4:8}", "bfset d1{4:8}"); op("8.2.14", (8, 8), "bfexts d1{4:8},d0", "bfextu d1{4:8},d0"); op("8.2.14", (10, 10), "bfins d0,d1{4:8}"); op("8.2.14", (18, 18), "bfffo d1{4:8},d0")
op("8.2.15", (6, 9), "bra.b *+$10", "bra.w *+$100", "bra.l *+$100", "bne.b *+$10", "bne.w *-$10", "bne.l *+$100"); op("8.2.15", (4, 5), "beq.b *+$10"); op("8.2.15", (6, 7), "beq.w *+$10"); op("8.2.15", (6, 9), "beq.l *+$10")
op("8.2.15", (6, 9), "dbra d0,*-$10"); op("8.2.15", (10, 10), "dbra d0,*-$10", setup="d0=0"); op("8.2.15", (6, 7), "dbne d0,*-$10")
op("8.2.16", (12, 15), "andi.w #$2700,sr", "eori.w #0,sr", "ori.w #0,sr", "andi.b #$1f,ccr", "eori.b #0,ccr", "ori.b #0,ccr"); op("8.2.16", (7, 13), "bsr.b *+$10", "bsr.w *+$100", "bsr.l *+$100")
op("8.2.16", (25, 28), "cas2.l d0:d0,d1:d1,(a1):(a2)", setup="cas"); op("8.2.16", (22, 25), "cas2.l d0:d0,d1:d1,(a1):(a2)")
op("8.2.16", (5, 7), "link.w a0,#-8"); op("8.2.16", (6, 10), "link.l a0,#-8"); op("8.2.16", (2, 3), "nop"); op("8.2.16", (10, 12), "rtd #8", "rts"); op("8.2.16", (14, 15), "rtr"); op("8.2.16", (6, 7), "unlk a1")
op("8.2.17", (518, 519), "reset"); op("8.2.17", (4, 5), "trapf", "trapv"); op("8.2.17", (6, 7), "trapf.w #0"); op("8.2.17", (8, 10), "trapf.l #0")
op("8.2.17", (25, 32), "trapt"); op("8.2.17", (25, 33), "trapt.w #0", "trapt.l #0"); op("8.2.17", (25, 32), "trapv", setup="v")
op("8.2.18", (21, 24), "rte", setup="frame0"); op("8.2.18", (21, 24), "rte", setup="frame2")
def registers(F, pages, ops):
    for sec, a, setup, v in ops: F.add(sec, pages.get(sec, "8-40" if sec == "8.2.18" else "11-51"), v, a, setup)
# ---- MC68881/MC68882 User's Manual, tables 8-1, 8-2, 8-3, 8-6 and 8-7 (cache case, worst case)
FEA_FPU = {"(An)": (2, 2), "(An)+": (6, 5), "-(An)": (6, 6), "d16": (2, 3), "abs.w": (2, 3), "abs.l": (4, 5), "idx": (4, 5), "d16idx": (6, 7), "(B)": (6, 7), "(d16,B)": (8, 9), "(d32,B)": (14, 16),
           "([B],I)": (11, 12), "([B],I,d16)": (11, 12), "([B],I,d32)": (13, 15), "([d16,B],I)": (13, 14), "([d16,B],I,d16)": (13, 15), "([d16,B],I,d32)": (15, 17), "([d32,B],I)": (19, 21), "([d32,B],I,d16)": (19, 21), "([d32,B],I,d32)": (21, 24)}
# operation: 68881 and 68882, FPn to FPm
FP = {"fmove": (33, 21), "fabs": (35, 38), "fneg": (35, 38), "ftst": (33, 36), "fint": (55, 58), "fintrz": (55, 58), "fsqrt": (107, 110), "fgetexp": (45, 48), "fgetman": (31, 34), "fsin": (391, 394), "fcos": (391, 394), "ftan": (473, 476), "fatan": (403, 406), "fasin": (581, 584), "facos": (625, 628),
      "fsinh": (687, 690), "fcosh": (607, 610), "ftanh": (661, 664), "fatanh": (693, 696), "fetox": (497, 500), "fetoxm1": (545, 548), "ftwotox": (567, 570), "ftentox": (567, 570), "flogn": (525, 528), "flognp1": (571, 574), "flog10": (581, 584), "flog2": (581, 584),
      "fadd": (51, 56), "fsub": (51, 56), "fmul": (71, 76), "fdiv": (103, 108), "fsgldiv": (69, 74), "fsglmul": (59, 64), "fcmp": (33, 38), "fmod": (70, 75), "frem": (100, 105), "fscale": (41, 46)}
DYADIC = {"fadd", "fsub", "fmul", "fdiv", "fsgldiv", "fsglmul", "fcmp", "fmod", "frem", "fscale"}
def coprocessor(F, c882, pack):
    def add(page, v, a, setup="-", src=None): F.add("fpu", page, pack(*v), a, setup, src=src)
    for o, t in FP.items():
        tail = "" if o == "ftst" else ",fp0"; b = t[c882]; dy = o in DYADIC; add("fpu 8-14/15", (b, b), f"{o}.x fp1{tail}")
        for f in "bwlsdx":
            integer = f in "bwl"
            if c882: x = (27 if o == "fmove" else 38 if dy else 30) if integer else {"s": 13, "d": 19, "x": 25}[f]
            else: x = (27 if integer else {"s": 19, "d": 25, "x": 23}[f]) + 2 * dy
            if f not in "dx": add("fpu 8-14/15", (b + x - 5,) * 2, f"{o}.{f} d1{tail}")
            for k, e in FEA_FPU.items():
                if o in ("fmove", "fadd") or k in ("(An)", "(An)+", "d16", "idx"): add("fpu 8-12..15", (b + x + e[0], b + x + e[1]), f"{o}.{f} {ea(k)}{tail}", src=k)
            if f != "x": add("fpu 8-14/15", (b + x,) * 2, f"{o}.{f} #{'1.0' if f in 'sd' else '1'}{tail}")
    for f, t in (("b", (100, 110)), ("w", (100, 110)), ("l", (100, 110)), ("s", (80, 38)), ("d", (86, 44)), ("x", (72, 50))):
        if f not in "dx": add("fpu 8-14/15", (t[c882] - 2,) * 2, f"fmove.{f} fp0,d0")
        for k, e in FEA_FPU.items(): add("fpu 8-14/15", (t[c882] + e[0], t[c882] + e[1]), f"fmove.{f} fp0,{ea(k)}", src=k)
    add("fpu 8-14/15", ((29, 32)[c882],) * 2, "fmovecr.x #0,fp0")
    p = 2 * c882
    for v, a in (((31, 34), "fmove.l fpcr,d0"), ((28, 31), "fmove.l d1,fpcr"), ((30, 31), "fmove.l #0,fpcr")): add("fpu 8-17", (v[0] + p, v[1] + p), a)
    for k, e in FEA_FPU.items():
        E = ea(k); m = lambda c, w: (c + p + e[0], w + p + e[1])
        add("fpu 8-17", m(33, 36), f"fmove.l fpcr,{E}", src=k); add("fpu 8-17", m(33, 36), f"fmove.l {E},fpcr", src=k)
        add("fpu 8-17", m(39, 42), f"fmovem.l fpcr/fpsr,{E}", src=k); add("fpu 8-17", m(39, 42), f"fmovem.l {E},fpcr/fpsr", src=k)
        for r, n in (("fp2", 1), ("fp2-fp5", 4)):
            if k != "(An)+": add("fpu 8-17", m(37 + 25 * n, 40 + 25 * n), f"fmovem.x {r},{E}", src=k)
            if k != "-(An)": add("fpu 8-17", m(35 + 31 * n, 38 + 31 * n), f"fmovem.x {E},{r}", src=k)
        if k != "(An)+": add("fpu 8-17", m(51 + 25 * 3, 54 + 25 * 3), f"fmovem.x d1,{E}", src=k)      # d1 = ..64: three registers
        if k != "-(An)": add("fpu 8-17", m(49 + 31 * 3, 52 + 31 * 3), f"fmovem.x {E},d1", src=k)
        for nm, v in (("fsave", (16, 18)),):
            if k != "(An)+": add("fpu 8-19", (v[0] + e[0], v[1] + e[1]), f"{nm} {E}", src=k)
        s = (22, 25) if k in ("(An)+", "-(An)") else (20 + e[0], 23 + e[1])
        add("fpu 8-18", s, f"fst {E}", src=k); add("fpu 8-18", (s[0] - 1, s[1] - 1) if k in ("(An)+", "-(An)") else s, f"fsf {E}", src=k)
    add("fpu 8-18", (18, 21), "fst d0"); add("fpu 8-18", (18, 21), "fsf d0"); add("fpu 8-18", (18, 19), "fnop")
    add("fpu 8-18", (20, 23), "fbt.w *+$100"); add("fpu 8-18", (18, 19), "fbf.w *+$100"); add("fpu 8-18", (20, 23), "fbt.l *+$100"); add("fpu 8-18", (18, 21), "fbf.l *+$100")
    add("fpu 8-18", (20, 24), "fdbt d0,*+$100"); add("fpu 8-18", (20, 26), "fdbf d0,*+$100"); add("fpu 8-18", (24, 32), "fdbf d0,*+$100", "d0=0")
    for a, c, w in (("ftrapf", 18, 22), ("ftrapf.w #0", 20, 23), ("ftrapf.l #0", 22, 27), ("ftrapt", 39, 47), ("ftrapt.w #0", 41, 45), ("ftrapt.l #0", 43, 52)): add("fpu 8-18", (c, w), a)
if __name__ == "__main__": main()
