#!/usr/bin/env python3
"""gen030.py <out.tsv>: expected clocks of the 68030 from the MC68030 User's Manual, section 11.6.
The text layer of the manual is OCR of a scan; the tables here are typed in from the page images.
Columns: section, page, instruction cache case, no-cache case, head, tail, setup, assembly, machine code."""
import sys
import gen020
from gen020 import Fixture, ROWS, FULL, ea, registers, coprocessor
# Full formats of their own in section 11.6: the base register is not suppressed and the base displacement is a word.
OWN = {"(d16,An)full": "0960 1000", "([d16,An],Xn)": "0925 1000", "([d16,An],Xn,d16)": "0926 1000 0010", "([d16,An],Xn,d32)": "0927 1000 00000010",
       "([d16,An])": "0961 1000", "([d16,An],d16)": "0962 1000 0010", "([d16,An],d32)": "0963 1000 00000010"}
gen020.FULL_ALL.update(OWN)
FORMS = [*FULL, *OWN]
def table(head, single, full, own):
    """Rows as 'head tail cc ncc', 'h+' for 'h + op head'.  full: 13 formats, own: 7 formats."""
    t = {}
    for names, text in ((head, single), (list(FULL), full), (list(OWN), own)):
        v = text.split(","); assert len(v) == len(names), (len(v), names)
        t.update({n: (x.split()[0], *map(int, x.split()[1:])) for n, x in zip(names, v)})
    return t
S9 = ["(An)", "(An)+", "-(An)", "d16", "abs.w", "abs.l", "idx"]
FEA = table(["imm", "immL", *S9], "2 0 2 2,4 0 4 4,1 1 3 3,0 1 3 3,2 2 4 4,2 2 4 4,2 2 4 4,1 0 4 5,4 2 6 6",
    "4 0 6 7,4 0 6 7,4 0 8 10,4 0 12 13,4 0 10 10,4 0 12 13,4 0 12 14,4 0 12 13,4 0 14 16,4 0 14 17,4 0 16 17,4 0 18 20,4 0 18 21",
    "2 0 6 7,2 0 10 10,2 0 12 13,2 0 12 14,2 0 10 10,2 0 12 13,2 0 12 14")
FIW = table(["Rn", "immL", *S9], "2+ 0 2 2,6+ 0 6 6,1 1 3 4,2 1 5 5,2 2 4 4,2 0 4 5,4 2 6 6,3 0 6 7,6 2 8 8",
    "6 0 8 9,6 0 8 9,6 0 10 12,10 0 14 16,6 0 12 12,6 0 14 15,6 0 14 16,6 0 14 15,6 0 16 18,6 0 16 19,6 0 18 19,6 0 20 22,6 0 20 23",
    "4 0 8 9,4 0 12 12,4 0 14 15,4 0 14 16,4 0 12 12,4 0 14 15,4 0 14 16")
FIL = table(["Rn", *S9], "4+ 0 4 4,1 0 4 5,4 1 7 7,2 0 4 5,4 0 6 8,6 2 8 8,5 0 8 9,8 2 10 10",
    "8 0 10 11,8 0 10 11,8 0 12 14,12 0 16 18,8 0 14 14,8 0 16 17,8 0 16 18,8 0 16 17,8 0 18 20,8 0 18 21,8 0 20 21,8 0 22 24,8 0 22 25",
    "6 0 10 11,6 0 14 14,6 0 16 17,6 0 16 18,6 0 14 14,6 0 16 17,6 0 16 18")
CEA = table(S9, "2+ 0 2 2,0 0 2 2,2+ 0 2 2,2+ 0 2 2,2+ 0 2 2,4+ 0 4 4,4+ 0 4 4",
    "6+ 0 6 6,6+ 0 6 6,4 0 8 9,4 0 12 12,4 0 10 10,4 0 12 13,4 0 12 13,4 0 12 13,4 0 14 16,4 0 14 16,4 0 16 17,4 0 18 20,4 0 18 20",
    "2 0 6 6,2 0 10 10,2 0 12 13,2 0 12 13,2 0 10 10,2 0 12 13,2 0 12 13")
CIW = table(S9, "2+ 0 2 2,2 0 4 4,2+ 0 2 2,4+ 0 4 4,4+ 0 4 4,6+ 0 6 6,6+ 0 6 6",
    "8+ 0 8 8,8+ 0 8 8,6 0 10 11,6 0 14 15,6 0 12 12,6 0 14 15,6 0 14 15,6 0 14 15,6 0 16 18,6 0 16 18,6 0 18 19,6 0 20 22,6 0 20 22",
    "4 0 8 8,4 0 12 12,4 0 14 15,4 0 14 15,4 0 12 12,4 0 14 15,4 0 14 16")
JEA = table(["(An)", "d16", "abs.w", "abs.l", "idx"], "2+ 0 2 2,4+ 0 4 4,2+ 0 2 2,2+ 0 2 2,6+ 0 6 6",
    "6+ 0 6 6,6+ 0 6 6,4 0 8 9,4 0 12 13,4 0 10 10,4 0 12 12,4 0 12 12,4 0 12 13,4 0 14 15,4 0 14 15,4 0 16 17,4 0 18 19,4 0 18 19",
    "2 0 6 6,2 0 10 10,2 0 12 12,2 0 12 12,2 0 10 10,2 0 12 12,2 0 12 12")
MOVE = table(S9, "2 0 4 5,2 0 4 5,2 0 4 5,2 0 4 5,2 0 4 5,0 0 6 7,4 0 6 7",
    "2 0 8 9,4 0 8 9,4 0 10 12,4 0 14 16,4 0 10 11,4 0 12 14,4 0 14 16,4 0 12 14,4 0 14 17,4 0 16 19,4 0 16 18,4 0 18 21,4 0 20 23",
    "2 0 8 9,2 0 10 11,2 0 12 14,2 0 14 16,2 0 10 11,2 0 12 14,2 0 14 16")
MOVE_RN = {"(An)": (0, 1, 3, 4), "(An)+": (0, 1, 3, 4), "-(An)": (0, 2, 4, 4)}
def both(e, o):
    """Equation (11-2) for one instruction: address part e, operation part o; head of the pair, tail of the operation."""
    if e is None: return (o[2], o[3], o[0], o[1])
    h, t, cc, ncc = e; head = int(h[:-1]) + o[0] if h.endswith("+") else int(h)
    return (cc + o[2] - min(o[0], t), ncc + o[3], head, o[1])
def dst(k): return (int(MOVE[k][0]), *MOVE[k][1:])
def main():
    F = Fixture("# Clocks of the 68030, MC68030 User's Manual section 11.6.  section\tpage\tcache case\tno-cache case\thead\ttail\tsetup\tassembly\tcode\n")
    MEM = [*S9, *FORMS]; SRC = ["Rn", "imm", "immL", *MEM]
    for s in SRC:
        for d in ["Rn", *MEM]:
            for sz in "bwl":
                if s == "imm" and sz == "l" or s == "immL" and sz != "l": continue
                o = (2, 0, 2, 2) if s == "Rn" and d == "Rn" else (0, 0, 2, 2) if d == "Rn" else MOVE_RN[d] if s == "Rn" and d in MOVE_RN else dst(d)
                so = "d1" if s == "Rn" else "#$12" if s[:3] == "imm" else ea(s); v = both(FEA.get(s), o)
                F.add("11.6.6", "11-37/38", v, f"move.{sz} {so},{'d0' if d == 'Rn' else ea(d, 'a2', 'd4')}", src=s, dst=d)
                if d == "Rn" and sz != "b": F.add("11.6.6", "11-37", v, f"movea.{sz} {so},a0", src=s)
    for k in SRC:
        so = "d1" if k == "Rn" else "#$12" if k[:3] == "imm" else ea(k); e = FEA.get(k); rn = k == "Rn"
        def arith(a, onrn, onea, page="11-40/41", sec="11.6.8", setup="-"): F.add(sec, page, both(e, onrn if rn else onea), a, setup, src=k)
        if k != "immL":
            arith(f"move.w {so},ccr", (4, 0, 4, 4), (0, 0, 4, 4), "11-39", "11.6.7"); arith(f"move.w {so},sr", (0, 0, 8, 10), (0, 0, 8, 10), "11-39", "11.6.7")
            for op in ("mulu.w", "muls.w"): arith(f"{op} {so},d0", (2, 0, 28, 28), (2, 0, 28, 28))
            arith(f"divu.w {so},d0", (2, 0, 44, 44), (0, 0, 44, 44)); arith(f"divs.w {so},d0", (2, 0, 56, 56), (0, 0, 56, 56)); arith(f"chk.w {so},d4", (8, 0, 8, 8), (0, 0, 8, 8), "11-49", "11.6.16", "chk")
        for sz in "bwl":
            if k == "imm" and sz == "l" or k == "immL" and sz != "l": continue
            if k[:3] != "imm":
                for op in ("add", "sub", "cmp", "and", "or"): arith(f"{op}.{sz} {so},d0", (2, 0, 2, 2), (0, 0, 2, 2))
            if sz != "b":
                for op in ("adda", "suba"): arith(f"{op}.{sz} {so},a0", (4, 0, 4, 4) if sz == "w" else (2, 0, 2, 2), (0, 0, 4, 4) if sz == "w" else (0, 0, 2, 2))
                arith(f"cmpa.{sz} {so},a0", (4, 0, 4, 4), (0, 0, 4, 4))
        if k != "imm":
            for op, a, b in (("mulu.l", (2, 0, 44, 44), (2, 0, 44, 44)), ("muls.l", (2, 0, 44, 44), (2, 0, 44, 44)), ("divu.l", (6, 0, 78, 78), (0, 0, 78, 78)), ("divs.l", (6, 0, 90, 90), (0, 0, 90, 90))):
                F.add("11.6.8", "11-41", both(FIW[k], a if rn else b), f"{op} {so},d0", src=k)
    for k in MEM:
        E = ea(k); st = (0, 1, 3, 4)
        def add(sec, page, t, o, a, setup="-"): F.add(sec, page, both(t[k] if t else None, o), a, setup, src=k)
        for sz in "bwl":
            for op in ("add", "sub", "and", "or", "eor"): add("11.6.8", "11-40/41", FEA, st, f"{op}.{sz} d1,{E}")
            for op in ("addq", "subq"): add("11.6.9", "11-42", FEA, st, f"{op}.{sz} #1,{E}")
            for op in ("addi", "subi", "andi", "ori", "eori", "cmpi"): add("11.6.9", "11-42", FIL if sz == "l" else FIW, (0, 0, 2, 2) if op == "cmpi" else st, f"{op}.{sz} #$12,{E}")
            for op in ("neg", "negx", "not"): add("11.6.11", "11-44", FEA, st, f"{op}.{sz} {E}")
            add("11.6.11", "11-44", CEA, st, f"clr.{sz} {E}"); add("11.6.11", "11-44", FEA, (0, 0, 2, 2), f"tst.{sz} {E}")
            add("11.6.7", "11-39", CIW, (3, 0, 7, 7), f"moves.{sz} {E},d0"); add("11.6.7", "11-39", CIW, (2, 1, 5, 6), f"moves.{sz} d0,{E}")
            add("11.6.16", "11-49", CIW, (1, 0, 11, 11), f"cas.{sz} d0,d1,{E}"); add("11.6.16", "11-49", CIW, (1, 0, 13, 13), f"cas.{sz} d0,d1,{E}", "cas")
        for op in ("st", "sf"): add("11.6.11", "11-44", CEA, (0, 1, 5, 5), f"{op} {E}")
        add("11.6.11", "11-44", CEA, (3, 0, 12, 12), f"tas {E}")
        for op, c in (("lsl", 4), ("lsr", 4), ("asl", 6), ("asr", 4), ("rol", 6), ("ror", 6), ("roxl", 4), ("roxr", 4)): add("11.6.12", "11-45", FEA, (0, 0, c, c), f"{op}.w {E}")
        for op, c in (("btst", 4), ("bchg", 6), ("bclr", 6), ("bset", 6)): add("11.6.13", "11-46", FEA, (0, 0, c, c), f"{op} d1,{E}"); add("11.6.13", "11-46", FIW, (0, 0, c, c), f"{op} #3,{E}")
        for op in ("sr", "ccr"): add("11.6.7", "11-39", CEA, (2, 0, 4, 5), f"move.w {op},{E}")
        for r, n in (("d5-d6", 2), ("d4-d7/a3-a5", 7)):
            for sz in "wl":
                if k != "-(An)": add("11.6.7", "11-39", CIW, (2, 0, 8 + 4 * n, 8 + 4 * n), f"movem.{sz} {E},{r}")
                if k != "(An)+": add("11.6.7", "11-39", CIW, (2, 0, 4 + 2 * n, 4 + 2 * n), f"movem.{sz} {r},{E}")
        if k in ("(An)+", "-(An)"): continue
        add("11.6.16", "11-49", CEA, (2, 0, 2, 2), f"lea {E},a0"); add("11.6.16", "11-49", CEA, (0, 2, 4, 4), f"pea {E}"); add("11.6.16", "11-49", JEA, (4, 0, 4, 6), f"jmp {E}"); add("11.6.16", "11-49", JEA, (0, 0, 4, 7), f"jsr {E}")
        for sz in "bwl": add("11.6.8", "11-41", FIW, (2, 0, 20, 20), f"cmp2.{sz} {E},d0")
        add("11.6.16", "11-49", FIW, (2, 0, 18, 18), f"chk2.w {E},d4", "chk2")
        for op, c4, c5 in (("bftst", 10, 14), ("bfchg", 14, 22), ("bfclr", 14, 22), ("bfset", 14, 22), ("bfexts", 12, 18), ("bfextu", 12, 18), ("bfins", 12, 18), ("bfffo", 22, 28)):
            for fl, c in (("{4:8}", c4), ("{4:32}", c5)): add("11.6.14", "11-47", CIW, (6, 0, c, c), f"bfins d0,{E}{fl}" if op == "bfins" else f"{op} {E}{fl}" + (",d0" if op in ("bfexts", "bfextu", "bfffo") else ""))
    ops = []; SZ = "bwl"
    def op(sec, o, *asms, setup="-", e=None): ops.extend((sec, a, setup, both(e, o)) for a in asms)
    op("11.6.7", (4, 0, 4, 4), "exg d0,d1", "exg a0,a1", "exg d0,a1", "move.l usp,a0", "move.l a1,usp", "swap d0"); op("11.6.7", (6, 0, 6, 6), "movec vbr,d0", "movec cacr,d0", "movec d1,vbr", "movec d1,usp", "movec d1,caar"); op("11.6.7", (4, 0, 12, 12), "movec d1,cacr", "movec d1,sfc", "movec d1,dfc")
    op("11.6.7", (2, 0, 4, 4), "move.w sr,d0", "move.w ccr,d0"); op("11.6.7", (4, 0, 10, 10), "movep.w d1,(16,a1)"); op("11.6.7", (2, 0, 10, 10), "movep.w (16,a1),d1"); op("11.6.7", (4, 0, 14, 14), "movep.l d1,(16,a1)"); op("11.6.7", (2, 0, 14, 14), "movep.l (16,a1),d1")
    op("11.6.9", (2, 0, 2, 2), "moveq #1,d0", *[f"{o}.{s} #1,d0" for o in ("addq", "subq") for s in SZ], "addq.l #1,a0", "subq.w #1,a0")
    for s in SZ: op("11.6.9", (2, 0, 2, 2), *[f"{o}.{s} #$12,d0" for o in ("addi", "subi", "andi", "ori", "eori", "cmpi")], e=(FIL if s == "l" else FIW)["Rn"])
    op("11.6.8", (2, 0, 2, 2), *[f"eor.{s} d1,d0" for s in SZ])
    op("11.6.10", (0, 0, 4, 4), "abcd d1,d0", "sbcd d1,d0"); op("11.6.10", (2, 1, 13, 14), "abcd -(a1),-(a2)", "sbcd -(a1),-(a2)"); op("11.6.10", (2, 0, 2, 2), *[f"{o}.{s} d1,d0" for o in ("addx", "subx") for s in SZ]); op("11.6.10", (2, 1, 9, 10), *[f"{o}.{s} -(a1),-(a2)" for o in ("addx", "subx") for s in SZ])
    op("11.6.10", (0, 0, 8, 8), *[f"cmpm.{s} (a1)+,(a2)+" for s in SZ]); op("11.6.10", (6, 0, 6, 6), "pack d1,d0,#0"); op("11.6.10", (8, 0, 8, 8), "unpk d1,d0,#0"); op("11.6.10", (2, 1, 11, 11), "pack -(a1),-(a2),#0", "unpk -(a1),-(a2),#0")
    op("11.6.11", (2, 0, 2, 2), *[f"{o}.{s} d0" for o in ("clr", "neg", "negx", "not") for s in SZ]); op("11.6.11", (4, 0, 4, 4), "ext.w d0", "ext.l d0", "extb.l d0", "st d0", "sf d0", "tas d0"); op("11.6.11", (0, 0, 6, 6), "nbcd d0"); op("11.6.11", (0, 0, 2, 2), *[f"tst.{s} d0" for s in SZ])
    for s, n in zip(SZ, (8, 16, 32)):
        op("11.6.12", (4, 0, 4, 4), *[f"{o}.{s} #3,d0" for o in ("lsl", "lsr", "asr")]); op("11.6.12", (6, 0, 6, 6), *[f"{o}.{s} d2,d0" for o in ("lsl", "lsr", "asr")]); op("11.6.12", (8, 0, 8, 8), f"lsl.{s} d2,d0", f"lsr.{s} d2,d0", setup=f"d2={n + 1}"); op("11.6.12", (10, 0, 10, 10), f"asr.{s} d2,d0", setup=f"d2={n + 1}"); op("11.6.12", (6, 0, 6, 6), f"asr.{s} d2,d0", setup=f"d2={n}")
        op("11.6.12", (2, 0, 6, 6), f"asl.{s} #3,d0"); op("11.6.12", (4, 0, 8, 8), f"asl.{s} d2,d0"); op("11.6.12", (4, 0, 6, 6), f"rol.{s} #3,d0", f"ror.{s} #3,d0"); op("11.6.12", (6, 0, 8, 8), f"rol.{s} d2,d0", f"ror.{s} d2,d0"); op("11.6.12", (10, 0, 12, 12), *[f"{o}.{s} {c},d0" for o in ("roxl", "roxr") for c in ("#3", "d2")])
    op("11.6.13", (4, 0, 4, 4), "btst #3,d0", "btst d1,d0"); op("11.6.13", (6, 0, 6, 6), *[f"{o} {c},d0" for o in ("bchg", "bclr", "bset") for c in ("#3", "d1")])
    for a, c in (("bftst d1{4:8}", 8), ("bfchg d1{4:8}", 14), ("bfclr d1{4:8}", 14), ("bfset d1{4:8}", 14), ("bfexts d1{4:8},d0", 10), ("bfextu d1{4:8},d0", 10), ("bfins d0,d1{4:8}", 12), ("bfffo d1{4:8},d0", 20)): op("11.6.14", (c, 0, c, c), a)
    op("11.6.15", (6, 0, 6, 8), "bra.b *+$10", "bra.w *+$100", "bra.l *+$100", "bne.b *+$10", "bne.w *-$10", "bne.l *+$100", "dbra d0,*-$10", "dbne d0,*-$10", "beq.l *+$10"); op("11.6.15", (4, 0, 4, 4), "beq.b *+$10"); op("11.6.15", (6, 0, 6, 6), "beq.w *+$10"); op("11.6.15", (10, 0, 10, 13), "dbra d0,*-$10", setup="d0=0")
    op("11.6.16", (4, 0, 12, 14), "andi.w #$2700,sr", "eori.w #0,sr", "ori.w #0,sr", "andi.b #$1f,ccr", "eori.b #0,ccr", "ori.b #0,ccr"); op("11.6.16", (2, 0, 6, 9), "bsr.b *+$10", "bsr.w *+$100", "bsr.l *+$100"); op("11.6.16", (2, 0, 24, 26), "cas2.l d0:d0,d1:d1,(a1):(a2)", setup="cas"); op("11.6.16", (2, 0, 24, 24), "cas2.l d0:d0,d1:d1,(a1):(a2)")
    op("11.6.16", (0, 0, 4, 5), "link.w a0,#-8"); op("11.6.16", (2, 0, 6, 7), "link.l a0,#-8"); op("11.6.16", (0, 0, 2, 2), "nop"); op("11.6.16", (2, 0, 10, 12), "rtd #8"); op("11.6.16", (1, 0, 12, 14), "rtr"); op("11.6.16", (1, 0, 9, 11), "rts"); op("11.6.16", (0, 0, 5, 5), "unlk a1")
    op("11.6.16", (4, 0, 28, 30), "chk.w d1,d4", setup="trap"); op("11.6.17", (0, 0, 518, 518), "reset"); op("11.6.17", (4, 0, 4, 4), "trapf", "trapv"); op("11.6.17", (6, 0, 6, 6), "trapf.w #0"); op("11.6.17", (8, 0, 8, 8), "trapf.l #0")
    op("11.6.17", (2, 0, 22, 24), "trapt"); op("11.6.17", (2, 0, 22, 24), "trapv", setup="v"); op("11.6.17", (5, 0, 24, 26), "trapt.w #0"); op("11.6.17", (6, 0, 26, 28), "trapt.l #0"); op("11.6.18", (1, 0, 18, 20), "rte", setup="frame0"); op("11.6.18", (1, 0, 18, 20), "rte", setup="frame2")
    registers(F, {"11.6.7": "11-39", "11.6.8": "11-40", "11.6.9": "11-42", "11.6.10": "11-43", "11.6.11": "11-44", "11.6.12": "11-45", "11.6.13": "11-46", "11.6.14": "11-47", "11.6.15": "11-48", "11.6.16": "11-49", "11.6.17": "11-50"}, ops)
    coprocessor(F, True, lambda c, w: (c, w, 0, 0))
    F.write(sys.argv[1])
if __name__ == "__main__": main()
