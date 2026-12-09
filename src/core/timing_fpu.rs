//! Floating-point instruction times for the MC68881/MC68882 coprocessors
//! (with a 68020 or 68030) and for the 68040, from Motorola's manuals.
//!
//! The opcode word alone does not name the operation or the operand format,
//! so the FPU dispatcher calls these with the first extension word and
//! leaves the result for the CPU model's cycle function.

/// Operand of a general floating-point instruction (`1111 001 000 <ea>`).
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
enum Operand {
    /// FPm to FPn.
    FpReg,
    /// `<ea>` to FPn; the format field of the extension word.
    Source(u16),
    /// FMOVE FPn to `<ea>`; the format field.
    Dest(u16),
    /// FMOVECR.
    ConstRom,
}

fn operand(opcode: u16, w2: u16) -> Option<Operand> {
    if opcode & 0xFFC0 != 0xF200 {
        return None;
    }
    let fmt = (w2 >> 10) & 7;
    match w2 >> 13 {
        0 => Some(Operand::FpReg),
        2 if fmt == 7 => Some(Operand::ConstRom),
        2 => Some(Operand::Source(fmt)),
        3 => Some(Operand::Dest(fmt)),
        _ => None,
    }
}

// Formats of the extension word: 0 long, 1 single, 2 extended, 3 packed,
// 4 word, 5 double, 6 byte.
const FMT_SINGLE: u16 = 1;
const FMT_EXTENDED: u16 = 2;
const FMT_DOUBLE: u16 = 5;

fn is_integer_format(fmt: u16) -> bool {
    matches!(fmt, 0 | 4 | 6)
}

/// The operations that take both operands (the destination register is an
/// input): the "dyadic" rows of the coprocessor tables.
fn is_dyadic(opmode: u16) -> bool {
    matches!(opmode, 0x20..=0x28 | 0x38)
}

/// MC68881/MC68882 User's Manual Tables 8-2 and 8-3, column "FPn to FPm":
/// overall execution time in clocks for the 68881 and for the 68882.
fn coprocessor_register_time(opmode: u16) -> Option<(i32, i32)> {
    Some(match opmode {
        0x00 => (33, 21),          // FMOVE
        0x01 | 0x03 => (55, 58),   // FINT, FINTRZ
        0x02 => (687, 690),        // FSINH
        0x04 => (107, 110),        // FSQRT
        0x06 => (571, 574),        // FLOGNP1
        0x08 => (545, 548),        // FETOXM1
        0x09 => (661, 664),        // FTANH
        0x0A => (403, 406),        // FATAN
        0x0C => (581, 584),        // FASIN
        0x0D => (693, 696),        // FATANH
        0x0E => (391, 394),        // FSIN
        0x0F => (473, 476),        // FTAN
        0x10 => (497, 500),        // FETOX
        0x11 | 0x12 => (567, 570), // FTWOTOX, FTENTOX
        0x14 => (525, 528),        // FLOGN
        0x15 | 0x16 => (581, 584), // FLOG10, FLOG2
        0x18 | 0x1A => (35, 38),   // FABS, FNEG
        0x19 => (607, 610),        // FCOSH
        0x1C => (625, 628),        // FACOS
        0x1D => (391, 394),        // FCOS
        0x1E => (45, 48),          // FGETEXP
        0x1F => (31, 34),          // FGETMAN
        0x20 => (103, 108),        // FDIV
        0x21 => (70, 75),          // FMOD
        0x22 | 0x28 => (51, 56),   // FADD, FSUB
        0x23 => (71, 76),          // FMUL
        0x24 => (69, 74),          // FSGLDIV
        0x25 => (100, 105),        // FREM
        0x26 => (41, 46),          // FSCALE
        0x27 => (59, 64),          // FSGLMUL
        0x30..=0x37 => (451, 454), // FSINCOS
        0x38 => (33, 38),          // FCMP
        0x3A => (33, 36),          // FTST
        _ => return None,
    })
}

/// MC68881/MC68882 User's Manual Table 8-1, cache case: the time the main
/// processor needs to calculate the address of a coprocessor operand.
fn coprocessor_ea_time(opcode: u16) -> Option<i32> {
    Some(match ((opcode >> 3) & 7, opcode & 7) {
        (0 | 1, _) => 0,
        (2, _) => 2,
        (3 | 4, _) => 6,
        (5, _) => 2,
        (6, _) => 4,
        (7, 0) => 2,
        (7, 1) => 4,
        (7, 2) => 2,
        (7, 3) => 4,
        (7, 4) => 0,
        _ => return None,
    })
}

/// Overall execution time in clocks of a floating-point instruction on an
/// MC68881 (`mc68882` false) or MC68882 with a 68020 or 68030: Tables 8-2
/// and 8-3 of the coprocessors' manual, with the address calculation of
/// Table 8-1.
///
/// The tables have one row for each operation and one column for each
/// operand format.  The columns for a memory operand are the register
/// column plus a constant: on the 68881 an integer adds 27 clocks, a
/// single 19, a double 25 and an extended 23, and each 2 more for an
/// operation with two operands; on the 68882 an integer adds 30 (38 with
/// two operands), a single 13, a double 19 and an extended 25.  A source
/// in a data register of the main processor is 5 clocks less than one in
/// memory, a destination 2 less (the notes below the tables).  On the
/// 68882 the instructions overlap in part ("head" and "tail" times); this
/// function gives the total, as if each ran alone.
///
/// `None` for packed decimal and for what the two tables do not list
/// (FMOVEM, the control registers, FSAVE, FRESTORE).
pub fn fpu_cycles_6888x(mc68882: bool, opcode: u16, w2: u16) -> Option<i32> {
    let pick = |(a, b): (i32, i32)| if mc68882 { b } else { a };
    let opmode = w2 & 0x7F;
    let data_register = (opcode >> 3) & 7 == 0;
    match operand(opcode, w2)? {
        Operand::FpReg => Some(pick(coprocessor_register_time(opmode)?)),
        Operand::ConstRom => Some(pick((29, 32))),
        Operand::Source(fmt) => {
            let base = pick(coprocessor_register_time(opmode)?);
            let dyadic = is_dyadic(opmode);
            let add = match (mc68882, fmt) {
                (false, f) if is_integer_format(f) => 27,
                (false, FMT_SINGLE) => 19,
                (false, FMT_DOUBLE) => 25,
                (false, FMT_EXTENDED) => 23,
                // FMOVE of an integer to FPn: 48 clocks, 27 above the register.
                (true, f) if is_integer_format(f) && opmode == 0 => 27,
                (true, f) if is_integer_format(f) => {
                    if dyadic {
                        38
                    } else {
                        30
                    }
                }
                (true, FMT_SINGLE) => 13,
                (true, FMT_DOUBLE) => 19,
                (true, FMT_EXTENDED) => 25,
                _ => return None,
            } + if !mc68882 && dyadic { 2 } else { 0 };
            let ea = if data_register {
                -5
            } else {
                coprocessor_ea_time(opcode)?
            };
            Some(base + add + ea)
        }
        Operand::Dest(fmt) => {
            let base = match (mc68882, fmt) {
                (false, f) if is_integer_format(f) => 100,
                (false, FMT_SINGLE) => 80,
                (false, FMT_DOUBLE) => 86,
                (false, FMT_EXTENDED) => 72,
                (true, f) if is_integer_format(f) => 110,
                (true, FMT_SINGLE) => 38,
                (true, FMT_DOUBLE) => 44,
                (true, FMT_EXTENDED) => 50,
                _ => return None,
            };
            let ea = if data_register {
                -2
            } else {
                coprocessor_ea_time(opcode)?
            };
            Some(base + ea)
        }
    }
}

/// Clocks of a floating-point instruction on the 68040: the time in the
/// integer unit, which transfers the operand (M68040UM 10.7.2, "Integer
/// Unit Support Timings", the execute column), and the time in the
/// floating-point unit until the result is there (10.7.3, the sum of the
/// conversion, execution and normalization stages for normalized
/// operands).
///
/// An operand in a data register is one clock more in the integer unit
/// than one behind an address register.  In the floating-point unit an
/// add or subtract takes 7 clocks, a multiply 9, a divide 42, a square
/// root 107 and a compare 6; a move into a register 3 (2 from another
/// register, 4 for an extended operand), and an integer operand about 8.
/// A move to memory is all integer unit time: 3 clocks for a single or
/// double, 4 for an extended, 11 for an integer.
///
/// `None` for the instructions the 68040 leaves to its software package,
/// for packed decimal, FMOVEM and the control registers.
pub fn fpu_cycles_040(opcode: u16, w2: u16) -> Option<(i32, i32)> {
    let (mode, reg) = ((opcode >> 3) & 7, opcode & 7);
    // 10.7.2, execute column; "1L" is one clock that the stage holds.
    let source_time = |fmt: u16| -> Option<i32> {
        let extended = i32::from(fmt == FMT_EXTENDED);
        Some(
            extended
                + match (mode, reg) {
                    (0, _) => 3,
                    (2..=5, _) => 2,
                    (6, _) => 5,
                    (7, 0 | 1) => 3,
                    (7, 2) => 4,
                    (7, 3) => 6,
                    (7, 4) => 3,
                    _ => return None,
                },
        )
    };
    let opmode = w2 & 0x7F;
    // 10.7.3 for normalized operands; the rounding variants of the 68040
    // (FSADD, FDADD, ...) take the time of the plain operation.
    let unit_time = |fmt: Option<u16>| -> Option<i32> {
        let extended = i32::from(fmt == Some(FMT_EXTENDED));
        let integer = fmt.is_some_and(is_integer_format);
        Some(
            match opmode {
                0x00 | 0x40 | 0x44 | 0x18 | 0x58 | 0x5C | 0x1A | 0x5A | 0x5E => match fmt {
                    None => 2,
                    Some(_) if integer => 8,
                    Some(_) => 3 + extended,
                },
                0x22 | 0x62 | 0x66 | 0x28 | 0x68 | 0x6C => 7 + extended,
                0x23 | 0x63 | 0x67 => 9 + extended,
                0x20 | 0x60 | 0x64 => 42 + extended,
                0x04 | 0x41 | 0x45 => 107 + extended,
                0x38 => 6 + extended,
                0x3A => 3 + extended,
                _ => return None,
            } + if integer
                && !matches!(
                    opmode,
                    0x00 | 0x40 | 0x44 | 0x18 | 0x58 | 0x5C | 0x1A | 0x5A | 0x5E
                ) {
                6
            } else {
                0
            },
        )
    };
    match operand(opcode, w2)? {
        Operand::FpReg => Some((3, unit_time(None)?)),
        Operand::Source(3) | Operand::Dest(3 | 7) | Operand::ConstRom => None,
        Operand::Source(fmt) => Some((source_time(fmt)?, unit_time(Some(fmt))?)),
        Operand::Dest(fmt) => {
            let time = match (mode, reg) {
                (0, _) if is_integer_format(fmt) => 12,
                (0, _) => 4,
                (2..=5, _) | (7, 0 | 1) => {
                    if is_integer_format(fmt) {
                        11
                    } else {
                        3 + i32::from(fmt == FMT_EXTENDED)
                    }
                }
                (6, _) => {
                    if is_integer_format(fmt) {
                        11
                    } else {
                        5 + i32::from(fmt == FMT_EXTENDED)
                    }
                }
                _ => return None,
            };
            // The move waits for the value and delivers it: one stage.
            Some((time, 1))
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    // fmove.s (a0),fp1 = F210 4480; d1,fp1 = F201 4480; fp0,(a0) = F210 6400;
    // fp0,d2 = F202 6400; fsmul/fmul.s = opmode 23 with format single.
    #[test]
    fn mc68881_table_8_2() {
        let t = |op, w2| fpu_cycles_6888x(false, op, w2);
        assert_eq!(t(0xF200, 0x0400), Some(33)); // fmove fp1,fp0
        assert_eq!(t(0xF210, 0x4400), Some(52 + 2)); // fmove.s (a0),fp0
        assert_eq!(t(0xF201, 0x4400), Some(52 - 5)); // fmove.s d1,fp0
        assert_eq!(t(0xF210, 0x4423), Some(92 + 2)); // fmul.s (a0),fp0
        assert_eq!(t(0xF210, 0x5423), Some(98 + 2)); // fmul.d (a0),fp0
        assert_eq!(t(0xF200, 0x0423), Some(71)); // fmul fp1,fp0
        assert_eq!(t(0xF210, 0x4020), Some(132 + 2)); // fdiv.l (a0),fp0
        assert_eq!(t(0xF210, 0x6400), Some(80 + 2)); // fmove.s fp0,(a0)
        assert_eq!(t(0xF202, 0x6400), Some(80 - 2)); // fmove.s fp0,d2
        assert_eq!(t(0xF200, 0x040E), Some(391)); // fsin fp1,fp0
        assert_eq!(t(0xF210, 0x4C00), None); // packed
    }

    #[test]
    fn mc68882_table_8_3() {
        let t = |op, w2| fpu_cycles_6888x(true, op, w2);
        assert_eq!(t(0xF200, 0x0400), Some(21)); // fmove fp1,fp0
        assert_eq!(t(0xF210, 0x4400), Some(34 + 2)); // fmove.s (a0),fp0
        assert_eq!(t(0xF210, 0x4000), Some(48 + 2)); // fmove.l (a0),fp0
        assert_eq!(t(0xF210, 0x4423), Some(89 + 2)); // fmul.s (a0),fp0
        assert_eq!(t(0xF210, 0x4022), Some(94 + 2)); // fadd.l (a0),fp0
        assert_eq!(t(0xF210, 0x4004), Some(140 + 2)); // fsqrt.l (a0),fp0
        assert_eq!(t(0xF210, 0x6400), Some(38 + 2)); // fmove.s fp0,(a0)
        assert_eq!(t(0xF210, 0x7400), Some(44 + 2)); // fmove.d fp0,(a0)
        assert_eq!(t(0xF200, 0x5C00), Some(32)); // fmovecr
    }

    #[test]
    fn mc68040_tables_10_7() {
        // (integer unit, floating-point unit)
        assert_eq!(fpu_cycles_040(0xF210, 0x4422), Some((2, 7))); // fadd.s (a0),fp0
        assert_eq!(fpu_cycles_040(0xF201, 0x4422), Some((3, 7))); // fadd.s d1,fp0
        assert_eq!(fpu_cycles_040(0xF210, 0x4423), Some((2, 9))); // fmul.s (a0),fp0
        assert_eq!(fpu_cycles_040(0xF210, 0x4823), Some((3, 10))); // fmul.x (a0),fp0
        assert_eq!(fpu_cycles_040(0xF200, 0x0420), Some((3, 42))); // fdiv fp1,fp0
        assert_eq!(fpu_cycles_040(0xF210, 0x4400), Some((2, 3))); // fmove.s (a0),fp0
        assert_eq!(fpu_cycles_040(0xF210, 0x6400), Some((3, 1))); // fmove.s fp0,(a0)
        assert_eq!(fpu_cycles_040(0xF202, 0x6400), Some((4, 1))); // fmove.s fp0,d2
        assert_eq!(fpu_cycles_040(0xF200, 0x040E), None); // fsin: software
    }
}
