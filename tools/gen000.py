#!/usr/bin/env python3
"""gen000.py <out.tsv>: clocks of the 68000, transcribed from the M68000 User's Manual, section 8 (16-bit bus).
Three entries of the manual are not used as printed:
- ANDI.L #,Dn, 14: the other immediate operations have 16, and so has MAME's microcoded core (tests/fixtures/m68000).
- ADDQ.W #,An, 4: SUBQ has 8, and so has MAME's core for both.
- TAS <M>, 14(2/1)+: the two reads are the operation word and the operand, so the operand is in the 14 already.
  10 plus the address calculation time gives the printed 14 for (An)."""
import sys, os
sys.path.insert(0, os.path.dirname(__file__)); import asm68k
out = []
def add(t, p, c, a): out.append((t, p, c, a))
MEM = {"(An)": "({a})", "(An)+": "({a})+", "-(An)": "-({a})", "d16": "(16,{a})", "idx": "(8,{a},d3.w)", "abs.w": "$4000.w", "abs.l": "$4000.l"}
SRC = {**MEM, "d16pc": "(*+$100,pc)", "idxpc": "(*+8,pc,d3.w)"}
BW = {"(An)": 4, "(An)+": 4, "-(An)": 6, "d16": 8, "idx": 10, "abs.w": 8, "abs.l": 12, "d16pc": 8, "idxpc": 10, "imm": 4}   # 8-1
ea = lambda k, s: BW[k] + (4 if s == "l" else 0)
f = lambda k, a="a1": SRC[k].format(a=a)
# 8-2, 8-3: source time plus the destination column; -(An) has no extra clocks as a destination
for s in "bwl":
    srcs = {"dn": "d1", **{k: f(k) for k in SRC}, "imm": "#$12"}
    if s != "b": srcs["an"] = "a1"
    for k, v in srcs.items():
        src = 4 + (0 if k in ("dn", "an") else ea(k, s)); t, p = ("8-3", "8-3") if s == "l" else ("8-2", "8-2")
        add(t, p, src, f"move.{s} {v},d0")
        if s != "b": add(t, p, src, f"movea.{s} {v},a0")
        for d in MEM: add(t, p, src + ea(d, s) - (2 if d == "-(An)" else 0), f"move.{s} {v},{f(d, 'a2')}")
for s in "bwl":
    L = s == "l"
    for op in ("add", "sub", "and", "or", "cmp"):
        for k in ("dn", *SRC): add("8-4", "8-4", (4 if not L else 6 if k != "dn" or op == "cmp" else 8) + (0 if k == "dn" else ea(k, s)), f"{op}.{s} {'d1' if k == 'dn' else f(k)},d0")
    for op in ("add", "sub", "and", "or", "eor"):
        for k in MEM: add("8-4", "8-4", (12 if L else 8) + ea(k, s), f"{op}.{s} d1,{f(k)}")
    add("8-4", "8-4", 8 if L else 4, f"eor.{s} d1,d0")
    if s != "b":
        for op in ("adda", "suba", "cmpa"):
            for k in ("dn", *SRC, "imm"):
                direct = k in ("dn", "imm"); base = 6 if op == "cmpa" else 8 if not L or direct else 6
                add("8-4", "8-4", base + (0 if k == "dn" else ea(k, s)), f"{op}.{s} {'d1' if k == 'dn' else '#$12' if k == 'imm' else f(k)},a0")
    for op in ("addi", "subi", "andi", "ori", "eori", "cmpi"):
        dn = 8 if not L else 14 if op == "cmpi" else 16
        add("8-5", "8-5", dn, f"{op}.{s} #$12,d0")
        for k in MEM: add("8-5", "8-5", ((12 if L else 8) if op == "cmpi" else 20 if L else 12) + ea(k, s), f"{op}.{s} #$12,{f(k)}")
    for op in ("addq", "subq"):
        add("8-5", "8-5", 8 if L else 4, f"{op}.{s} #1,d0")
        if s != "b": add("8-5", "8-5", 8, f"{op}.{s} #1,a0")
        for k in MEM: add("8-5", "8-5", (12 if L else 8) + ea(k, s), f"{op}.{s} #1,{f(k)}")
    for op in ("clr", "neg", "negx", "not"):
        add("8-6", "8-6", 6 if L else 4, f"{op}.{s} d0")
        for k in MEM: add("8-6", "8-6", (12 if L else 8) + ea(k, s), f"{op}.{s} {f(k)}")
    add("8-6", "8-6", 4, f"tst.{s} d0")
    for k in MEM: add("8-6", "8-6", 4 + ea(k, s), f"tst.{s} {f(k)}")
    for op in ("asl", "asr", "lsl", "lsr", "rol", "ror", "roxl", "roxr"):
        for n, v in ((3, "#3"), (8, "#8"), (4, "d3")): add("8-7", "8-6", (8 if L else 6) + 2 * n, f"{op}.{s} {v},d0")
        if s == "w":
            for k in MEM: add("8-7", "8-6", 8 + ea(k, s), f"{op}.w {f(k)}")
    for op in ("addx", "subx"): add("8-11", "8-9", 8 if L else 4, f"{op}.{s} d1,d0"); add("8-11", "8-9", 30 if L else 18, f"{op}.{s} -(a1),-(a2)")
    add("8-11", "8-9", 20 if L else 12, f"cmpm.{s} (a1)+,(a2)+")
add("8-5", "8-5", 4, "moveq #1,d0")
# 38 + 2n: ones for MULU, changes between neighbouring bits for MULS, and the immediate
for op, v, n in (("mulu", 0x5555, 8), ("mulu", 0xFFFF, 16), ("muls", 0x5555, 16), ("muls", 0xFFFF, 1)): add("8-4", "8-4", 38 + 2 * n + 4, f"{op}.w #${v:x},d0")
for op, r, m in (("nbcd", 6, 8), ("sf", 4, 8), ("st", 6, 8), ("tas", 4, 10)):
    add("8-6", "8-6", r, f"{op} d0")
    for k in MEM: add("8-6", "8-6", m + ea(k, "b"), f"{op} {f(k)}")
# 8-8: the register times are maxima, for bits 16 to 31 (d0 = bit 20, #20)
for op, dr, dm, sr, sm in (("bchg", 8, 8, 12, 12), ("bclr", 10, 8, 14, 12), ("bset", 8, 8, 12, 12), ("btst", 6, 4, 10, 8)):
    add("8-8", "8-7", dr, f"{op} d0,d1"); add("8-8", "8-7", sr, f"{op} #20,d1")
    for k in MEM: add("8-8", "8-7", dm + ea(k, "b"), f"{op} d1,{f(k)}"); add("8-8", "8-7", sm + ea(k, "b"), f"{op} #3,{f(k)}")
for c, a in ((10, "bne.s *+$10"), (8, "beq.s *+$10"), (10, "bne.w *+$100"), (12, "beq.w *+$100"), (10, "bra.s *+$10"), (10, "bra.w *+$100"), (18, "bsr.s *+$10"), (18, "bsr.w *+$100"), (12, "dbne d0,*+$100"), (10, "dbra d0,*+$100")): add("8-9", "8-7", c, a)
for k, j, s, l, p in (("(An)", 8, 16, 4, 12), ("d16", 10, 18, 8, 16), ("idx", 14, 22, 12, 20), ("abs.w", 10, 18, 8, 16), ("abs.l", 12, 20, 12, 20), ("d16pc", 10, 18, 8, 16), ("idxpc", 14, 22, 12, 20)):
    add("8-10", "8-8", j, f"jmp {f(k)}"); add("8-10", "8-8", s, f"jsr {f(k)}"); add("8-10", "8-8", l, f"lea {f(k)},a0"); add("8-10", "8-8", p, f"pea {f(k)}")
X = {"(An)": 0, "(An)+": 0, "-(An)": 0, "d16": 4, "idx": 6, "abs.w": 4, "abs.l": 8, "d16pc": 4, "idxpc": 6}
for regs, n in (("d4-d5", 2), ("d4-d7/a3-a5", 7)):
    for s, c in (("w", 4), ("l", 8)):
        for k in SRC:
            if k != "-(An)": add("8-10", "8-8", 12 + c * n + X[k], f"movem.{s} {f(k)},{regs}")
        for k in MEM:
            if k != "(An)+": add("8-10", "8-8", 8 + c * n + X[k], f"movem.{s} {regs},{f(k)}")
for op in ("abcd", "sbcd"): add("8-11", "8-9", 6, f"{op} d1,d0"); add("8-11", "8-9", 18, f"{op} -(a1),-(a2)")
M = (("andi.b #$1f,ccr", 20), ("eori.b #0,ccr", 20), ("ori.b #0,ccr", 20), ("andi.w #$ffff,sr", 20), ("eori.w #0,sr", 20), ("ori.w #0,sr", 20), ("move.w sr,d0", 6), ("move.w d1,ccr", 12), ("move.w #$2700,sr", 16), ("exg d0,d1", 6), ("exg a0,a1", 6), ("exg d0,a1", 6),
     ("ext.w d0", 4), ("ext.l d0", 4), ("link.w a0,#-8", 16), ("move.l usp,a0", 4), ("move.l a1,usp", 4), ("nop", 4), ("reset", 132), ("rte", 20), ("rtr", 20), ("rts", 16), ("swap d0", 4), ("trapv", 4), ("unlk a1", 12))
for a, c in M: add("8-12", "8-10", c, a)
add("8-12", "8-10", 10, "chk.w d1,d4")
for k in MEM: add("8-12", "8-10", 8 + ea(k, "w"), f"move.w sr,{f(k)}"); add("8-12", "8-10", 12 + ea(k, "w"), f"move.w {f(k)},ccr"); add("8-12", "8-10", 10 + ea(k, "w"), f"chk.w {f(k)},d4")
for s, c in (("w", 16), ("l", 24)): add("8-13", "8-10", c, f"movep.{s} d1,(16,a1)"); add("8-13", "8-10", c, f"movep.{s} (16,a1),d0")
asm68k.write(sys.argv[1], "Clocks of the 68000, M68000 User's Manual section 8.", out, "-m68000", "\tmc68000\n")
