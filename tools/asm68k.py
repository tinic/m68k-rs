"""asm68k.py: assemble one instruction per row with vasm and write a fixture."""
import subprocess, sys, tempfile
def assemble(asms, flag, head):
    d = tempfile.mkdtemp(); n = head.count("\n")
    open(d + "/a.s", "w").write(head + "".join(f"\torg ${0x100000 + i * 0x2000:x}\n\t{a}\n" for i, a in enumerate(asms)))
    r = subprocess.run(["vasmm68k_mot", "-quiet", "-no-opt", "-maxerrors=0", "-Fsrec", "-s37", flag, "-o", d + "/a.srec", d + "/a.s"], capture_output=True, text=True)
    bad = {(int(l.split(" in line ")[1].split()[0]) - n - 2) // 2 for l in (r.stdout + r.stderr).splitlines() if l.startswith("error") and " in line " in l}
    if bad: return None, bad, r.stdout + r.stderr
    mem = {}
    for l in open(d + "/a.srec"):
        if l[:2] == "S3":
            c = int(l[2:4], 16); ad = int(l[4:12], 16)
            for j, b in enumerate(bytes.fromhex(l[12:12 + 2 * (c - 5)])): mem[ad + j] = b
    out = []
    for i in range(len(asms)):
        a = 0x100000 + i * 0x2000; b = b""
        while a in mem: b += bytes([mem[a]]); a += 1
        out.append(b.hex())
    return out, None, ""
def write(path, title, rows, flag, head):
    """rows: (table, page, clocks, assembly)"""
    code, bad, msg = assemble([r[3] for r in rows], flag, head)
    if bad:
        for i in sorted(bad): print("rejected", rows[i], file=sys.stderr)
        rows = [r for i, r in enumerate(rows) if i not in bad]; code, bad, msg = assemble([r[3] for r in rows], flag, head)
        if bad: sys.exit("second pass failed\n" + msg[:1500])
    seen = {}
    with open(path, "w") as f:
        f.write(f"# {title}  table\tpage\tclocks\tassembly\tcode\n")
        for r, c in zip(rows, code):
            if not c: sys.exit(f"no code for {r}")
            if seen.get(c, r[2]) != r[2]: print(f"conflict {r} first={seen[c]}", file=sys.stderr)
            if c in seen: continue
            seen[c] = r[2]; f.write("\t".join(map(str, r)) + f"\t{c}\n")
    print(f"rows={len(seen)}")
