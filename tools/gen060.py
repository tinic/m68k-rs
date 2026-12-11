#!/usr/bin/env python3
"""gen060.py <out.tsv>: expected clocks of the 68060, transcribed from the MC68060 User's Manual, section 10.
One row for each instruction form: table, page, clocks, assembly, machine code (assembled with vasm)."""
import subprocess, sys, os, tempfile
rows = []
def add(table, page, clocks, asm): rows.append((table, page, clocks, asm))
# Operands.  a1/a2 = addresses, d3 = index.  "full" = (bd,An,Xi), "ind" = memory indirect (full + 2).
MEM = {"(An)": "({a})", "(An)+": "({a})+", "-(An)": "-({a})", "d16": "(16,{a})", "idx": "(8,{a},d3.l)",
       "full": "($1000,{a},d3.l)", "ind": "([$1000,{a}],d3.l)", "abs.w": "$4000.w", "abs.l": "$4000.l"}
PC = {"d16pc": "(*+$100,pc)", "idxpc": "(*+8,pc,d3.l)", "fullpc": "(*+$1000,pc,d3.l)"}
EAT = {"full": 1, "ind": 3, "fullpc": 1}                     # Table 10-5, everything else 0
def ea(k, a): return (MEM.get(k) or PC[k]).format(a=a)
SZ = "bwl"
# 10-6, 10-7 MOVE
for s in SZ:
    srcs = {"dn": "d1", **{k: ea(k, "a1") for k in [*MEM, *PC]}, "imm": "#$12"}
    if s != "b": srcs["an"] = "a1"
    for sk, sv in srcs.items():
        mem = sk not in ("dn", "an", "imm")
        add("10-6/7", "10-15", 1 + EAT.get(sk, 0), f"move.{s} {sv},d0")
        if s != "b": add("10-6/7", "10-15", 1 + EAT.get(sk, 0), f"movea.{s} {sv},a0")
        for dk in MEM:
            c = 1 + (1 if mem else 0) + EAT.get(sk, 0) + EAT.get(dk, 0)
            if sk == "imm" and dk not in ("(An)", "(An)+", "-(An)"): c += 1
            add("10-6/7", "10-15", c, f"move.{s} {sv},{ea(dk, 'a2')}")
add("10-8", "10-15", 18, "move16 (a1)+,(a2)+"); add("10-8", "10-15", 18, "move16 (a1)+,$4000.l"); add("10-8", "10-15", 18, "move16 $4000.l,(a2)+")
# 10-9 standard
for s in SZ:
    for op in ("add", "sub", "and", "or", "cmp"):
        for k in ["dn", *MEM, *PC, "imm"]:
            v = "d1" if k == "dn" else "#$12345678" if k == "imm" and s == "l" else "#$12" if k == "imm" else ea(k, "a1")
            if k == "imm": continue                                   # assembles as the immediate form, below
            add("10-9", "10-16", 1 + EAT.get(k, 0), f"{op}.{s} {v},d0")
    for op in ("add", "sub", "and", "or", "eor"):
        for k in MEM: add("10-9", "10-16", 1 + EAT.get(k, 0), f"{op}.{s} d1,{ea(k, 'a1')}")
    add("10-9", "10-16", 1, f"eor.{s} d1,d0")
    if s != "b":
        for op in ("adda", "suba", "cmpa"):
            for k in ["dn", *MEM, *PC]:
                add("10-9", "10-16", 1 + EAT.get(k, 0), f"{op}.{s} {'d1' if k == 'dn' else ea(k, 'a1')},a0")
add("10-9", "10-16", 2, "adda.l (a1)+,a1"); add("10-9", "10-16", 2, "suba.l -(a1),a1")     # note 1
EXT3 = {"idx": 1, "full": 2, "ind": 4, "abs.w": 1, "abs.l": 1, "idxpc": 1, "fullpc": 2}     # note 3: 1 + calculation time
for k in ["dn", *MEM, *PC]:
    v = "d1" if k == "dn" else ea(k, "a1")
    for op, c in (("mulu.w", 2), ("muls.w", 2), ("divu.w", 22), ("divs.w", 22)): add("10-9", "10-16", c + EAT.get(k, 0), f"{op} {v},d0")
    for op, c in (("mulu.l", 2), ("muls.l", 2), ("divu.l", 38), ("divs.l", 38)): add("10-9", "10-16", c + EXT3.get(k, 0), f"{op} {v},d0")
for op, c in (("mulu", 2), ("muls", 2), ("divu", 22), ("divs", 22)): add("10-9", "10-16", c, f"{op}.w #100,d0")
for op, c in (("mulu", 3), ("muls", 3), ("divu", 39), ("divs", 39)): add("10-9", "10-16", c, f"{op}.l #100,d0")    # note 3 does not except #<data>
# 10-10 immediate
IMM = {"d16": 1, "idx": 1, "full": 2, "ind": 4, "abs.w": 1, "abs.l": 1}
for s in SZ:
    for op in ("addi", "subi", "andi", "ori", "eori", "cmpi"):
        add("10-10", "10-17", 1, f"{op}.{s} #$12,d0")
        for k in MEM: add("10-10", "10-17", 1 + IMM.get(k, 0), f"{op}.{s} #$12,{ea(k, 'a1')}")
    for op in ("addq", "subq"):
        add("10-10", "10-17", 1, f"{op}.{s} #1,d0")
        if s != "b": add("10-10", "10-17", 1, f"{op}.{s} #1,a0")
        for k in MEM: add("10-10", "10-17", 1 + EAT.get(k, 0), f"{op}.{s} #1,{ea(k, 'a1')}")
add("10-10", "10-17", 1, "moveq #1,d0")
# 10-11, 10-12 single operand
add("10-11", "10-18", 1, "nbcd d0"); add("10-11", "10-18", 1, "tas d0"); add("10-11", "10-18", 1, "st d0"); add("10-11", "10-18", 1, "sf d0")
for k in MEM:
    e = ea(k, "a1")
    add("10-11", "10-18", 1 + EAT.get(k, 0), f"nbcd {e}"); add("10-11", "10-18", 17 + EAT.get(k, 0), f"tas {e}")
    add("10-11", "10-18", 1 + EAT.get(k, 0), f"st {e}"); add("10-11", "10-18", 1 + EAT.get(k, 0), f"sf {e}")
    for s in "wl": add("10-11", "10-18", 19 + EXT3.get(k, 0), f"cas.{s} d0,d1,{e}")
for s in SZ:
    for op in ("neg", "negx", "not", "tst", "clr"):
        t, p = ("10-12", "10-18") if op == "clr" else ("10-11", "10-18")
        add(t, p, 1, f"{op}.{s} d0")
        for k in MEM: add(t, p, 1 + EAT.get(k, 0), f"{op}.{s} {ea(k, 'a1')}")
# 10-13 shifts
for op in ("asl", "asr", "lsl", "lsr", "rol", "ror", "roxl", "roxr"):
    for s in SZ: add("10-13", "10-19", 1, f"{op}.{s} #3,d0"); add("10-13", "10-19", 1, f"{op}.{s} d1,d0")
    for k in MEM: add("10-13", "10-19", 1 + EAT.get(k, 0), f"{op}.w {ea(k, 'a1')}")
# 10-14..16 bits and bit fields
for op in ("btst", "bchg", "bclr", "bset"):
    add("10-14", "10-19", 1, f"{op} d1,d0"); add("10-15", "10-20", 1, f"{op} #3,d0")
    for k in MEM:
        add("10-14", "10-19", 1 + EAT.get(k, 0), f"{op} d1,{ea(k, 'a1')}"); add("10-15", "10-20", 1 + IMM.get(k, 0), f"{op} #3,{ea(k, 'a1')}")
BF = {"bfchg": (8, 12), "bfclr": (8, 12), "bfset": (8, 12), "bfexts": (6, 8), "bfextu": (6, 8), "bfffo": (9, 11), "bfins": (6, 6), "bftst": (6, 8)}
for op, (c4, c5) in BF.items():
    f = {"bfexts": "{o} {e}{f},d0", "bfextu": "{o} {e}{f},d0", "bfffo": "{o} {e}{f},d0", "bfins": "{o} d0,{e}{f}"}.get(op, "{o} {e}{f}")
    add("10-16", "10-20", c4, f.format(o=op, e="d1", f="{4:8}"))
    for k in ("(An)", "d16", "idx", "full", "ind", "abs.w", "abs.l"):
        add("10-16", "10-20", c4 + EXT3.get(k, 0), f.format(o=op, e=ea(k, "a1"), f="{4:8}"))
        add("10-16", "10-20", c5 + EXT3.get(k, 0), f.format(o=op, e=ea(k, "a1"), f="{4:32}"))
# 10-18, 10-19 jumps that the branch cache does not predict, returns
for k in ("(An)", "idx", "full", "ind"): add("10-18", "10-21", 5 + EAT.get(k, 0), f"jmp {ea(k, 'a1')}"); add("10-18", "10-21", 5 + EAT.get(k, 0), f"jsr {ea(k, 'a1')}")
for op in ("jmp", "jsr"):
    for e in ("$4000.w", "$4000.l", "(*+$100,pc)"): add("10-18", "10-21", 3, f"{op} {e}")
add("10-17", "10-21", 3, "bsr.w *+$100"); add("10-17", "10-21", 3, "bra.w *+$100")
for op, c in (("rts", 7), ("rtd #8", 7), ("rtr", 8)): add("10-19", "10-21", c, op)
# 10-20 LEA, PEA, MOVEM
for k, l, p in (("(An)", 1, 1), ("d16", 1, 2), ("idx", 1, 2), ("full", 2, 3), ("ind", 4, 5), ("abs.w", 1, 1), ("abs.l", 1, 1), ("d16pc", 1, 1), ("idxpc", 1, 2), ("fullpc", 2, 2)):
    add("10-20", "10-22", l, f"lea {ea(k, 'a1')},a0"); add("10-20", "10-22", p, f"pea {ea(k, 'a1')}")
for regs, n in (("d4-d5", 2), ("d4-d7/a3-a5", 7)):
    for s in "wl":
        for k in ("(An)", "(An)+", "d16", "idx", "full", "ind", "abs.w", "abs.l", "d16pc", "idxpc", "fullpc"): add("10-20", "10-22", n + EXT3.get(k, 0), f"movem.{s} {ea(k, 'a1')},{regs}")
        for k in ("(An)", "-(An)", "d16", "idx", "full", "ind", "abs.w", "abs.l"): add("10-20", "10-22", n + EXT3.get(k, 0), f"movem.{s} {regs},{ea(k, 'a1')}")
# 10-21 multiprecision
for s in SZ:
    for op in ("addx", "subx"): add("10-21", "10-22", 1, f"{op}.{s} d1,d0"); add("10-21", "10-22", 2, f"{op}.{s} -(a1),-(a2)")
    add("10-21", "10-22", 2, f"cmpm.{s} (a1)+,(a2)+")
for op in ("abcd", "sbcd"): add("10-21", "10-22", 1, f"{op} d1,d0"); add("10-21", "10-22", 2, f"{op} -(a1),-(a2)")
# 10-22..24 status register, MOVES, miscellaneous
for a, c in (("andi.w #$ffff,sr", 12), ("eori.w #0,sr", 12), ("ori.w #0,sr", 5), ("move.w sr,d0", 1), ("move.w sr,(a1)", 1), ("move.w d1,sr", 12)): add("10-22", "10-23", c, a)
for s in SZ:
    for k, c in (("(An)", 1), ("(An)+", 1), ("-(An)", 1), ("d16", 1), ("idx", 2), ("full", 3), ("ind", 5), ("abs.w", 2), ("abs.l", 2)):
        add("10-23", "10-23", c, f"moves.{s} {ea(k, 'a1')},d0"); add("10-23", "10-23", c, f"moves.{s} d0,{ea(k, 'a1')}")
for a, c in (("andi.b #$1f,ccr", 1), ("eori.b #0,ccr", 1), ("ori.b #0,ccr", 1), ("chk.w d1,d4", 2), ("chk.l d1,d4", 2), ("chk.w (a1),d4", 2), ("exg d0,d1", 1), ("exg a0,a1", 1), ("exg d0,a1", 1),
             ("ext.w d0", 1), ("ext.l d0", 1), ("extb.l d0", 1), ("link.w a0,#-8", 2), ("link.l a0,#-8", 2), ("move.w ccr,d0", 1), ("move.w ccr,(a1)", 1), ("move.w d1,ccr", 1), ("move.w (a1),ccr", 1),
             ("move.l usp,a0", 1), ("move.l a1,usp", 2), ("movec d1,vbr", 12), ("movec vbr,d0", 11), ("movec d1,sfc", 12), ("movec sfc,d0", 11), ("movec cacr,d0", 14), ("nop", 9),
             ("pack d1,d0,#0", 2), ("pack -(a1),-(a2),#0", 2), ("unpk d1,d0,#0", 2), ("unpk -(a1),-(a2),#0", 2), ("swap d0", 1), ("trapf", 1), ("trapf.w #0", 1), ("trapf.l #0", 1), ("trapv", 1), ("unlk a1", 1)):
    add("10-24", "10-23", c, a)
# 10-25 floating point: total time, operand formats from the notes
OPS = {"fmove": 1, "fsmove": 1, "fdmove": 1, "fabs": 1, "fsabs": 1, "fdabs": 1, "fneg": 1, "fsneg": 1, "fdneg": 1, "fcmp": 1, "ftst": 1, "fadd": 3, "fsadd": 3, "fdadd": 3, "fsub": 3, "fssub": 3, "fdsub": 3,
       "fmul": 3, "fsmul": 3, "fdmul": 3, "fsglmul": 3, "fdiv": 37, "fsdiv": 37, "fddiv": 37, "fsgldiv": 37, "fsqrt": 68, "fssqrt": 68, "fdsqrt": 68, "fint": 3, "fintrz": 3}
FEA = {"(An)": 0, "(An)+": 0, "-(An)": 0, "d16": 0, "d16pc": 0, "idx": 1, "idxpc": 1, "full": 2, "fullpc": 2, "ind": 4, "abs.w": 1, "abs.l": 1}
FMT = {"s": 0, "d": 0, "x": 2, "b": 3, "w": 3, "l": 3}
for op, c in OPS.items():
    tail = "" if op == "ftst" else ",fp0"; fint = op in ("fint", "fintrz")
    add("10-25", "10-24", c, f"{op}.x fp1{tail}")
    for f, x in FMT.items():
        if f not in "dx": add("10-25", "10-24", c + (1 if fint else 2) + x, f"{op}.{f} d1{tail}")
        for k, e in FEA.items():
            if fint: e = {"full": 2, "fullpc": 2, "ind": 4}.get(k, 0)
            add("10-25", "10-24", c + e + x, f"{op}.{f} {ea(k, 'a1')}{tail}")
        if f != "x":                               # the immediate column; a double adds one clock
            i = {"fmove": 0, "fsmove": 0, "fdmove": 0, "ftst": 0, "fint": 0, "fintrz": 0, "fsub": 0, "fssub": 0, "fdsub": 0}.get(op, 1)
            add("10-25", "10-24", c + i + x + (f == "d"), f"{op}.{f} #{'1.0' if f in 'sd' else '1'}{tail}")
for f, x in FMT.items():
    if f not in "dx": add("10-25", "10-24", 3 + x, f"fmove.{f} fp0,d0")
    for k in ("(An)", "(An)+", "-(An)", "d16", "idx", "full", "ind", "abs.w", "abs.l"): add("10-25", "10-24", 1 + FEA[k] + x, f"fmove.{f} fp0,{ea(k, 'a1')}")
for k, c in (("dn", 8), ("(An)", 6), ("(An)+", 6), ("-(An)", 6), ("d16", 6), ("idx", 7), ("full", 8), ("ind", 10), ("abs.w", 7), ("abs.l", 7)):
    v = "d1" if k == "dn" else ea(k, "a1"); add("10-25", "10-24", c, f"fmove.l {v},fpcr"); add("10-25", "10-24", c - 4, f"fmove.l fpcr,{v}")
add("10-25", "10-24", 7, "fmove.l #0,fpcr")
for regs, n in (("fp2", 1), ("fp2-fp5", 4)):
    for k, c in (("(An)", 1), ("(An)+", 1), ("d16", 1), ("idx", 2), ("full", 3), ("ind", 5), ("abs.w", 2), ("abs.l", 2)): add("10-25", "10-25", c + 3 * n, f"fmovem.x {ea(k, 'a1')},{regs}")
    for k, c in (("(An)", 1), ("-(An)", 1), ("d16", 1), ("idx", 2), ("full", 3), ("ind", 5), ("abs.w", 2), ("abs.l", 2)): add("10-25", "10-25", c + 3 * n, f"fmovem.x {regs},{ea(k, 'a1')}")
add("10-25", "10-25", 7, "fmovem.l (a1),fpcr/fpsr"); add("10-25", "10-25", 5, "fmovem.l fpcr/fpsr,(a1)")
# assemble: one file, a marker after each instruction is not needed, the listing gives the bytes
def assemble(asms):
    d = tempfile.mkdtemp(); open(d + "/a.s", "w").write("\tmc68060\n\tfpu 1\n" + "".join(f"\torg ${0x100000 + i * 0x2000:x}\n\t{a}\n" for i, a in enumerate(asms)))
    r = subprocess.run(["vasmm68k_mot", "-quiet", "-no-opt", "-Fsrec", "-s37", "-m68060", "-o", d + "/a.srec", d + "/a.s"], capture_output=True, text=True)
    err = {int(l.split(" in line ")[1].split()[0]) for l in (r.stdout + r.stderr).splitlines() if l.startswith("error") and " in line " in l}
    if err: return None, {(n - 4) // 2 for n in err}, r.stdout + r.stderr
    mem = {}
    for l in open(d + "/a.srec"):
        if l[:2] == "S3":
            n = int(l[2:4], 16); ad = int(l[4:12], 16); by = bytes.fromhex(l[12:12 + 2 * (n - 5)])
            for j, b in enumerate(by): mem[ad + j] = b
    out = []
    for i in range(len(asms)):
        a = 0x100000 + i * 0x2000; b = b""
        while a in mem: b += bytes([mem[a]]); a += 1
        out.append(b.hex())
    return out, None, ""
code, bad, msg = assemble([r[3] for r in rows])
if bad:
    print(f"rejected={len(bad)}", file=sys.stderr)
    for i in sorted(bad): print("  ", rows[i], file=sys.stderr)
    rows = [r for i, r in enumerate(rows) if i not in bad]; code, bad, msg = assemble([r[3] for r in rows])
    if bad: sys.exit("second pass failed\n" + msg[:2000])
seen = {}
with open(sys.argv[1], "w") as f:
    f.write("# Clocks of the 68060, MC68060 User's Manual section 10.  table\tpage\tclocks\tassembly\tcode\n")
    for r, c in zip(rows, code):
        if not c: sys.exit(f"no code for {r}")
        if c in seen and seen[c] != r[2]: sys.exit(f"conflict {r} {seen[c]}")
        if c in seen: continue
        seen[c] = r[2]; f.write("\t".join(map(str, r)) + f"\t{c}\n")
print(f"rows={len(seen)}")
