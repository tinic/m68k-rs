//! 68040 timing from the MC68040 User's Manual, section 10.
//!
//! The manual gives two times for each instruction: the clocks in the
//! `<ea>` calculate stage, and the clocks in the execute stage as a lead
//! time and a base time (`2L + 1`).  The lead can pass while the instruction
//! before it still executes.  So the time of an instruction depends on its
//! neighbours, and the model keeps the clocks at which the stages become
//! free ([`Pipeline040`]) and charges what each instruction adds to the end
//! of the execute stage.  The examples of section 10.2 are unit tests.
//!
//! The rows by addressing mode (10.4, 10.6, 10.7.2) are generated from the
//! text of the manual, in `timing_040_tables`; this file has the list of
//! 10.5, the floating-point stages of 10.7.3 and the choice of the row.
//! The assumptions of 10.1 apply: all accesses hit the caches and are
//! aligned, and the host bus bills memory latency.  The manual names no
//! clocks for an address that uses a register which the instruction before
//! it changes, and the model has none.

use super::cpu::CpuCore;
use super::timing_040_tables as t;
use super::timing_060::InsnWords;

/// `<ea>` calculate clocks, lead and base clocks of the execute stage.
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
struct Times {
    calculate: i32,
    lead: i32,
    base: i32,
    /// A wait for the execute stage holds the calculate stage as well.
    interlocked: bool,
}

const fn times(calculate: i32, lead: i32, base: i32) -> Times {
    Times {
        calculate,
        lead,
        base,
        interlocked: false,
    }
}

const fn locked(calculate: i32, lead: i32, base: i32) -> Times {
    Times {
        interlocked: true,
        ..times(calculate, lead, base)
    }
}

/// Clocks at which the stages of the integer unit and of the floating-point
/// unit become free.
#[derive(Debug, Clone, PartialEq, Eq)]
#[cfg_attr(feature = "serde", derive(serde::Serialize, serde::Deserialize))]
pub struct Pipeline040 {
    calculate: i64,
    /// The instruction in the `<ea>` fetch stage moves on.
    fetch: i64,
    execute: i64,
    conversion: i64,
    fpu_execute: i64,
    normalization: i64,
    /// Results of FP0-FP7.
    fpu_registers: [i64; 8],
}

impl Default for Pipeline040 {
    /// Full, as behind a one-clock instruction.
    fn default() -> Self {
        Self {
            calculate: 0,
            fetch: 1,
            execute: Self::DEPTH,
            conversion: 0,
            fpu_execute: 0,
            normalization: 0,
            fpu_registers: [0; 8],
        }
    }
}

impl Pipeline040 {
    /// Clocks from the start of the calculate stage to that of the execute
    /// stage (figure 10-1).
    const DEPTH: i64 = 2;

    /// Issue an instruction that cannot finish before clock `not_before`;
    /// returns the clocks it adds.
    fn issue(&mut self, times: Times, not_before: i64) -> i32 {
        let start = self.calculate;
        let ready = start + Self::DEPTH + i64::from(times.lead);
        let base = ready.max(self.execute);
        let wait = if times.interlocked { base - ready } else { 0 };
        self.calculate = (start + i64::from(times.calculate) + wait).max(self.fetch);
        self.fetch = base;
        let end = (base + i64::from(times.base)).max(not_before);
        let added = end - self.execute;
        self.execute = end;
        added as i32
    }

    /// An instruction or exception without a row: nothing overlaps it.
    fn flush(&mut self, clocks: i32) -> i32 {
        self.execute += i64::from(clocks);
        self.calculate = self.execute - Self::DEPTH;
        self.fetch = self.execute - 1;
        clocks
    }

    /// The last result of the floating-point unit is there.
    fn fpu_idle(&self) -> i64 {
        self.conversion
            .max(self.fpu_execute)
            .max(self.normalization)
    }

    /// A general floating-point instruction, 10.7.3.  The operand reaches
    /// the conversion stage at the end of the execute stage, and each stage
    /// takes the next instruction when it is free.
    fn issue_fpu(&mut self, times: Times, fpu: FpuStages) -> i32 {
        let start = self.calculate;
        let operands = fpu
            .sources
            .into_iter()
            .flatten()
            .map(|r| self.fpu_registers[usize::from(r)])
            .max()
            .unwrap_or(0);
        if fpu.store {
            // The value is converted during the lead time and then stored.
            let first = (start + Self::DEPTH).max(self.execute).max(operands);
            let first = first.max(self.conversion);
            let end = first + i64::from(fpu.conversion.0 + fpu.execute + fpu.normalization.0);
            self.conversion = first + i64::from(fpu.conversion.1);
            return self.issue(times, end);
        }
        // The execute stage holds the operand until the conversion is free.
        let added = self.issue(times, self.conversion);
        let first = self.execute.max(operands);
        let converted = first + i64::from(fpu.conversion.0);
        self.conversion = first + i64::from(fpu.conversion.1);
        let mut result = converted;
        if fpu.execute != 0 {
            let executed = converted.max(self.fpu_execute) + i64::from(fpu.execute);
            self.fpu_execute = executed;
            let normalize = executed.max(self.normalization);
            self.normalization = normalize + i64::from(fpu.normalization.1);
            result = normalize + i64::from(fpu.normalization.0);
        }
        if let Some(r) = fpu.destination {
            self.fpu_registers[usize::from(r)] = result;
        }
        added
    }
}

/// One row of 10.7.3 for normalized operands.  A pair holds the clocks
/// until the next stage can start and the clocks the stage is busy.  Half
/// clocks are rounded up over the whole row.
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
struct FpuStages {
    conversion: (i32, i32),
    execute: i32,
    normalization: (i32, i32),
    sources: [Option<u8>; 2],
    destination: Option<u8>,
    store: bool,
}

fn ea_of(op: u16) -> (u16, u16) {
    ((op >> 3) & 7, op & 7)
}

/// The column of the tables for an `<ea>` field and its index word, and
/// whether the base register is the PC, which adds a clock to the calculate
/// and to the lead time in the rows for the full format (10.1).
fn column(mode: u16, reg: u16, index: u16) -> (usize, bool) {
    let pc = mode == 7;
    let indexed = if index & 0x0100 == 0 {
        if pc { t::EA_IDXPC } else { t::EA_IDX }
    } else if index & 7 == 0 {
        if index & 0x30 > 0x10 {
            t::EA_FULL
        } else {
            t::EA_BRX
        }
    } else {
        // Without an index, postindexed is the same as preindexed.
        let post = index & 4 != 0 && index & 0x40 == 0;
        match (post, index & 3 > 1) {
            (false, false) => t::EA_MI,
            (false, true) => t::EA_MIO,
            (true, false) => t::EA_PI,
            (true, true) => t::EA_PIO,
        }
    };
    match (mode, reg) {
        (0, _) => (t::EA_DN, false),
        (1, _) => (t::EA_AN, false),
        (2, _) => (t::EA_IND, false),
        (3, _) => (t::EA_POST, false),
        (4, _) => (t::EA_PRE, false),
        (5, _) => (t::EA_D16, false),
        (7, 0 | 1) => (t::EA_ABS, false),
        (7, 2) => (t::EA_D16PC, false),
        (7, 4) => (t::EA_IMM, false),
        _ => (indexed, pc && index & 0x0100 != 0 && index & 0x80 == 0),
    }
}

/// Look a row up; `None` where the manual has no entry.
fn row(table: &t::Row, op: u16, words: &InsnWords) -> Option<Times> {
    let (mode, reg) = ea_of(op);
    cell(table, mode, reg, words.index[0])
}

fn cell(table: &t::Row, mode: u16, reg: u16, index: u16) -> Option<Times> {
    let (column, pc) = column(mode, reg, index);
    let (c, l, b) = table[column];
    let extra = i32::from(pc);
    // Every instruction with an index extension word is interlocked (10.1).
    let interlocked = column >= t::EA_IDX;
    (c != 0).then_some(Times {
        calculate: i32::from(c) + extra,
        lead: i32::from(l) + extra,
        base: i32::from(b),
        interlocked,
    })
}

impl Times {
    fn plus(self, calculate: i32, base: i32) -> Self {
        Self {
            calculate: self.calculate + calculate,
            base: self.base + base,
            ..self
        }
    }

    fn lock(self) -> Self {
        Self {
            interlocked: true,
            ..self
        }
    }
}

/// What the instruction did, where the time depends on it.
#[derive(Debug, Clone, Copy, Default)]
struct Outcome {
    /// A branch was taken, a DBcc looped.
    taken: bool,
    /// The condition of a DBcc or FDBcc was true, a CAS2 exchanged.
    condition: bool,
}

fn move_times(op: u16, words: &InsnWords) -> Option<Times> {
    let (mode, reg) = ea_of(op);
    let (dst_mode, dst_reg) = ((op >> 6) & 7, (op >> 9) & 7);
    if dst_mode == 1 {
        let word = i32::from(op >> 12 == 3 && mode != 0 && !(mode == 7 && reg == 4));
        return Some(row(&t::MOVEA, op, words)?.plus(0, word));
    }
    let source_indexed = mode == 6 || mode == 7 && reg == 3;
    let dst_index = words.index[usize::from(source_indexed)];
    let (destination, _) = column(dst_mode, dst_reg, dst_index);
    let table = match destination {
        t::EA_DN => &t::MOVE_DN,
        t::EA_IND => &t::MOVE_IND,
        t::EA_POST => &t::MOVE_POST,
        t::EA_PRE => &t::MOVE_PRE,
        t::EA_D16 => &t::MOVE_D16,
        t::EA_ABS => &t::MOVE_ABS,
        t::EA_IDX => &t::MOVE_IDX,
        t::EA_MI => &t::MOVE_MI,
        t::EA_MIO => &t::MOVE_MIO,
        t::EA_PI => &t::MOVE_PI,
        t::EA_PIO => &t::MOVE_PIO,
        _ => &t::MOVE_FULL,
    };
    // 10.4 lists An with Dn, and one row for a base displacement.
    let mode = if mode == 1 { 0 } else { mode };
    let mut index = words.index[0];
    if index & 0x0107 == 0x0100 {
        index |= 0x20;
    }
    let mut times = cell(table, mode, reg, index)?;
    times.interlocked |= destination >= t::EA_IDX;
    Some(times)
}

fn bit_field_times(op: u16, words: &InsnWords) -> Option<Times> {
    let (table, dynamic) = match (op >> 8) & 7 {
        0 => (&t::BFTST, &t::BFTST_2),
        1 | 3 => (&t::BFEXT, &t::BFEXT_2),
        5 => (&t::BFFFO, &t::BFFFO_2),
        7 => (&t::BFINS, &t::BFINS_2),
        _ => (&t::BFCHG, &t::BFCHG_2),
    };
    if ea_of(op).0 == 0 {
        // T1 for an immediate offset and width, T2 for one in a register.
        let in_register = words.operand & 0x0820 != 0;
        return Some(row(if in_register { dynamic } else { table }, op, words)?.lock());
    }
    let (calculate, base) = match (words.crosses_long, (op >> 8) & 7) {
        (false, _) | (_, 0) => (0, 0),
        (_, 1 | 3 | 5) => (0, 2),
        (_, 7) => (7, 7),
        _ => (10, 9),
    };
    Some(row(table, op, words)?.plus(calculate, base).lock())
}

fn group_4(op: u16, words: &InsnWords) -> Option<Times> {
    let (mode, _) = ea_of(op);
    Some(match op & 0x0FC0 {
        0x00C0 => row(&t::FROMSR, op, words)?.lock(),
        0x02C0 => row(&t::FROMCCR, op, words)?,
        0x04C0 => row(&t::TOCCR, op, words)?,
        0x06C0 => row(&t::TOSR, op, words)?.lock(),
        0x0800 if mode == 1 => times(3, 2, 1), // LINK.L
        0x0800 => row(&t::NBCD, op, words)?,
        0x0840 if mode == 0 => times(1, 0, 2), // SWAP
        0x0840 => row(&t::PEA, op, words)?,
        0x0880 if mode == 0 => times(1, 0, 2), // EXT.W
        0x08C0 | 0x09C0 if mode == 0 => times(1, 0, 1), // EXT.L, EXTB.L
        0x0880 | 0x08C0 | 0x0C80 | 0x0CC0 => {
            // D' + A': "if no data registers specified the number one".
            let list = words.operand;
            let reversed = mode == 4;
            let (data, address) = if reversed {
                (list >> 8, list & 0xFF)
            } else {
                (list & 0xFF, list >> 8)
            };
            let address = address.count_ones() as i32;
            let n = (data.count_ones() as i32).max(1) + address;
            let load = op & 0x0400 != 0;
            let words_to_registers = load && op & 0x40 == 0 && address != 0;
            let extra = if words_to_registers {
                (address - 2, address)
            } else {
                (0, 0)
            };
            let table = if load { &t::MOVEMFROM } else { &t::MOVEMTO };
            row(table, op, words)?.plus(n + extra.0, n + extra.1).lock()
        }
        0x0AC0 => row(&t::TAS, op, words)?.lock(),
        0x0A00..=0x0A80 => row(&t::ADD, op, words)?, // TST
        0x0C00 if words.operand & 0x0800 != 0 => row(&t::MULS_2, op, words)?,
        0x0C00 => row(&t::MULU_2, op, words)?,
        0x0C40 => row(&t::DIVL, op, words)?.lock(),
        0x0E40 => match op & 0x3F {
            0x10..=0x17 => times(3, 2, 1),  // LINK.W
            0x18..=0x1F => times(2, 1, 1),  // UNLK
            0x20..=0x27 => locked(7, 1, 6), // MOVE An,USP
            0x28..=0x2F => times(3, 2, 1),  // MOVE USP,An
            0x30 => locked(521, 0, 521),    // RESET
            0x31 => locked(8, 1, 7),        // NOP
            0x33 => locked(2, 0, 13),       // RTE, stack format $0
            0x34 => locked(6, 1, 5),        // RTD
            0x35 => locked(5, 0, 5),        // RTS
            0x36 => locked(5, 0, 5),        // TRAPV, not taken
            0x37 => locked(7, 1, 6),        // RTR
            0x3A => locked(11, 1, 10),      // MOVEC Rc,Rn
            0x3B => locked(7, 1, 6),        // MOVEC Rn,Rc
            _ => return None,
        },
        0x0E80 => row(&t::JSR, op, words)?,
        0x0EC0 => row(&t::JMP, op, words)?,
        _ if op & 0x01C0 == 0x01C0 => row(&t::LEA, op, words)?,
        _ if op & 0x0140 == 0x0100 => row(&t::CHK, op, words)?.lock(),
        0x0200..=0x0280 => row(&t::CLR, op, words)?,
        _ => row(&t::NEG, op, words)?, // NEGX, NEG, NOT
    })
}

/// The times of an integer instruction, `None` where the manual has none.
fn integer_times(op: u16, words: &InsnWords, outcome: Outcome) -> Option<Times> {
    let (mode, reg) = ea_of(op);
    let size = (op >> 6) & 3;
    let register = mode == 0;
    // Register form and -(Ay),-(Ax) of the instructions with extend.
    let pair = |a: Times, b: Times| if register { a } else { b };
    Some(match op >> 12 {
        0x0 => match op & 0x0FC0 {
            // MOVEP: words and longs, from and to memory.
            _ if op & 0x0138 == 0x0108 => match size {
                0 => locked(4, 2, 5),
                1 => locked(8, 2, 8),
                2 => locked(11, 2, 9),
                _ => locked(13, 2, 11),
            },
            0x0800 => row(&t::BTST, op, words)?,
            0x0840..=0x08C0 => row(&t::BSET, op, words)?,
            _ if op & 0x01C0 == 0x0100 => row(&t::BTST_2, op, words)?,
            _ if op & 0x0100 != 0 => row(&t::BSET_2, op, words)?,
            0x00C0 | 0x02C0 | 0x04C0 => {
                let address = i32::from(words.operand & 0x8000 != 0);
                let check = words.operand & 0x0800 != 0;
                let table = if check { &t::CHK2 } else { &t::CMP2 };
                let extra = if check { address } else { 0 };
                row(table, op, words)?.plus(extra, extra).lock()
            }
            _ if op & 0x3F == 0x3C && size == 3 && outcome.condition => locked(56, 6, 49), // CAS2
            _ if op & 0x3F == 0x3C && size == 3 => locked(51, 6, 44),
            0x0AC0 | 0x0CC0 | 0x0EC0 => row(&t::CAS, op, words)?.lock(),
            0x0E00..=0x0E80 => {
                let table = match (words.operand & 0x0800 != 0, words.operand & 0x8000 != 0) {
                    (true, _) => &t::MOVESR,
                    (_, true) => &t::MOVESA,
                    _ => &t::MOVESD,
                };
                row(table, op, words)?.lock()
            }
            // ORI, ANDI, EORI to CCR and SR.
            _ if mode == 7 && reg == 4 && size == 0 => times(1, 0, 4),
            _ if mode == 7 && reg == 4 => locked(9, 1, 8),
            0x0C00..=0x0C80 => row(&t::CMPI, op, words)?,
            _ => row(&t::ADDI, op, words)?,
        },
        0x1..=0x3 => move_times(op, words)?,
        0x4 => group_4(op, words)?,
        0x5 if size != 3 => row(&t::ADDQ, op, words)?,
        0x5 if mode == 1 => match (outcome.taken, outcome.condition) {
            (true, _) => locked(3, 0, 3),
            _ => locked(4, 0, 4),
        },
        0x5 if mode == 7 && reg >= 2 => {
            // TRAPF is a one-clock instruction (10.2); the others check.
            if op & 0x0F00 == 0x0100 {
                times(1, 0, 1)
            } else {
                locked(5, 0, 5)
            }
        }
        0x5 => row(&t::SCC, op, words)?,
        0x6 if op & 0x0F00 == 0x0100 => times(2, 1, 1), // BSR
        0x6 if outcome.taken => times(2, 0, 2),
        0x6 => times(3, 0, 3),
        0x7 => times(1, 0, 1),
        0x8 if size == 3 => row(&t::DIVW, op, words)?.lock(),
        // SBCD and ABCD
        0x8 | 0xC if op & 0x01F0 == 0x0100 => pair(times(1, 0, 3), times(3, 1, 3)),
        0x8 if op & 0x01F0 == 0x0140 => pair(times(1, 0, 3), times(3, 2, 3)), // PACK
        0x8 if op & 0x01F0 == 0x0180 => pair(times(1, 0, 4), times(3, 2, 4)), // UNPK
        0x9 if size == 3 => row(&t::SUBA, op, words)?,
        0xD if size == 3 => row(&t::ADDA, op, words)?,
        0x9 | 0xD if op & 0x0130 == 0x0100 => pair(times(1, 0, 1), times(3, 1, 2)), // ADDX, SUBX
        0xB if size == 3 => row(&t::CMPA, op, words)?,
        0xB if op & 0x0138 == 0x0108 => times(3, 1, 2), // CMPM
        0xB if op & 0x0100 == 0 => row(&t::CMP, op, words)?,
        0xC if size == 3 && op & 0x0100 != 0 => row(&t::MULS, op, words)?,
        0xC if size == 3 => row(&t::MULU, op, words)?,
        0xC if op & 0x01F8 == 0x0148 => times(2, 1, 1), // EXG Ay,Ax
        0xC if matches!(op & 0x01F8, 0x0140 | 0x0188) => times(1, 0, 1),
        0x8 | 0x9 | 0xB..=0xD => row(&t::ADD, op, words)?,
        0xE if op & 0x08C0 == 0x08C0 => bit_field_times(op, words)?,
        0xE => {
            let memory = size == 3;
            let kind = if memory { op >> 9 } else { op >> 3 } & 3;
            let (immediate, in_register) = match kind {
                0 if op & 0x0100 != 0 => (&t::ASL, &t::ASL_2),
                0 | 1 => (&t::SHIFT, &t::SHIFT_2),
                2 => (&t::ROX, &t::ROX_2),
                _ => (&t::ROL, &t::ROL_2),
            };
            if memory {
                row(immediate, op, words)?
            } else if op & 0x20 != 0 {
                cell(in_register, 0, 0, 0)?
            } else {
                cell(immediate, 0, 0, 0)?
            }
        }
        0xF => match op & 0x0FC0 {
            // FScc, FDBcc, FTRAPcc, FBcc and FNOP.
            0x0240 if mode == 1 && outcome.condition => times(9, 1, 7),
            0x0240 if mode == 1 => times(11, 1, 9),
            0x0240 if mode == 7 && reg >= 2 => times(6, 1, 5),
            0x0240 => row(&t::FSCC, op, words)?,
            0x0280 | 0x02C0 if outcome.taken => times(7, 0, 7),
            0x0280 | 0x02C0 => times(6, 0, 6),
            0x0300 => row(&t::FSAVE, op, words)?, // idle or null frame
            0x0340 => row(&t::FRESTORE, op, words)?,
            // CINV and CPUSH: line, page, all; nothing modified or pending.
            0x0400..=0x04C0 => {
                let clocks = match (op & 0x20 != 0, (op >> 3) & 3) {
                    (false, 2) => 266,
                    (false, _) => 9,
                    (true, 1) => 6,
                    (true, _) => 267,
                };
                locked(clocks, 0, clocks)
            }
            0x0500 if mode == 2 => locked(27, 1, 26), // PFLUSHAN
            0x0500 => locked(11, 1, 10),
            0x0540 => locked(25, 11, 14), // PTESTR, PTESTW
            0x0600 => match (op >> 3) & 7 {
                4 => locked(6, 1, 7), // (Ax)+,(Ay)+
                1 => locked(5, 0, 8), // xxx.L,(An)+
                _ => locked(4, 0, 7),
            },
            _ => return None,
        },
        _ => return None,
    })
}

/// The times of a general floating-point instruction in the integer unit
/// (10.7.2) and in the floating-point unit (10.7.3). The second is `None`
/// for the moves that wait until the floating-point unit is idle.
fn fpu_times(op: u16, words: &InsnWords) -> Option<(Times, Option<FpuStages>)> {
    const PLAIN: FpuStages = FpuStages {
        conversion: (2, 2),
        execute: 0,
        normalization: (0, 0),
        sources: [None; 2],
        destination: None,
        store: false,
    };
    let w = words.operand;
    let format = (w >> 10) & 7;
    let opmode = w & 0x7F;
    let destination = ((w >> 7) & 7) as u8;
    let (integer, double, extended) = (matches!(format, 0 | 4 | 6), format == 5, format == 2);
    match w >> 13 {
        kind @ (0 | 2) => {
            let memory = kind == 2;
            let times = if memory {
                let table = match format {
                    0 => &t::FL,
                    1 => &t::FS,
                    2 => &t::FX,
                    4 | 6 => &t::FBW,
                    5 => &t::FD,
                    _ => return None,
                };
                row(table, op, words)?
            } else {
                times(2, 1, 2)
            };
            let x = i32::from(memory && extended);
            let arithmetic = |execute, normalization| {
                // A byte, word or long is converted like for an FMOVE; its
                // own execution and normalization come first.
                let conversion = if memory && integer { 8 } else { 2 + x };
                FpuStages {
                    conversion: (conversion, conversion + 1),
                    execute,
                    normalization,
                    ..PLAIN
                }
            };
            // The result of the last three rounds to single or double.
            let rounds = matches!(opmode, 0x40 | 0x44 | 0x58 | 0x5C | 0x5A | 0x5E);
            let mut fpu = match opmode {
                0x22 | 0x62 | 0x66 | 0x28 | 0x68 | 0x6C => arithmetic(3, (2, 3)),
                0x23 | 0x63 | 0x67 => arithmetic(5, (2, 3)),
                // 37.5 clocks, rounded up.
                0x20 | 0x60 | 0x64 => arithmetic(38, (2, 3)),
                0x04 | 0x41 | 0x45 => arithmetic(103, (2, 3)),
                0x38 => arithmetic(3, (1, 1)),
                0x00 | 0x40 | 0x44 | 0x18 | 0x58 | 0x5C | 0x1A | 0x5A | 0x5E | 0x3A => {
                    let single = matches!(opmode, 0x40 | 0x58 | 0x5A);
                    if memory && integer {
                        // 1.5(11) + 4.5 + 2
                        FpuStages {
                            conversion: (2, 11),
                            execute: 4,
                            normalization: (2, 2),
                            ..PLAIN
                        }
                    } else {
                        let clocks = match (memory, rounds) {
                            (false, false) => 2,
                            (false, true) => 5,
                            (true, true) if extended => 6,
                            (true, _) if extended => 4,
                            (true, true) if double && single => 5,
                            _ => 3,
                        };
                        FpuStages {
                            conversion: (clocks, clocks),
                            ..PLAIN
                        }
                    }
                }
                _ => return None,
            };
            let compares = matches!(opmode, 0x38 | 0x3A);
            fpu.sources = [
                (!memory).then_some(format as u8),
                matches!(opmode & 0x3F, 0x20..=0x28 | 0x38).then_some(destination),
            ];
            fpu.destination = (!compares).then_some(destination);
            Some((times, Some(fpu)))
        }
        3 => {
            let (table, stages) = match format {
                0 | 4 | 6 => (&t::FOI, ((3, 9), 2, (3, 3))),
                1 | 5 => (&t::FOSD, ((3, 3), 0, (0, 0))),
                2 => (&t::FOX, ((4, 4), 0, (0, 0))),
                _ => return None,
            };
            Some((
                row(table, op, words)?,
                Some(FpuStages {
                    conversion: stages.0,
                    execute: stages.1,
                    normalization: stages.2,
                    sources: [Some(destination), None],
                    destination: None,
                    store: true,
                }),
            ))
        }
        4 | 5 => Some((row(&t::FCTL, op, words)?, None)),
        6 | 7 => {
            // Three clocks for each register after the first, one for a
            // list in a data register.
            let dynamic = w & 0x0800 != 0;
            let n = if dynamic {
                1
            } else {
                (w & 0xFF).count_ones() as i32
            };
            let extra = 3 * (n - 1).max(0) + i32::from(dynamic);
            Some((row(&t::FMOVEM, op, words)?.plus(extra, extra).lock(), None))
        }
        _ => None,
    }
}

impl CpuCore {
    /// 68040 cycle cost for the instruction that just retired normally.
    /// `raw` is the handler's 68000-reference count, for what the manual
    /// does not list; exception entries keep the legacy scaled costs.
    pub(crate) fn cycles_040(&mut self, raw: i32) -> i32 {
        let op = self.ir as u16;
        let words = self.oep060.words;
        if self.instruction_exception_vector.is_some() {
            let clocks = self.scale_cycles_for_cpu_type(raw);
            return self.oep060.pipeline_040.flush(clocks);
        }
        if op & 0xFFC0 == 0xF200 {
            let pipeline = &mut self.oep060.pipeline_040;
            return match fpu_times(op, &words) {
                Some((times, Some(fpu))) => pipeline.issue_fpu(times, fpu),
                Some((times, None)) => {
                    pipeline.execute = pipeline.execute.max(pipeline.fpu_idle());
                    pipeline.issue(times, 0)
                }
                None => pipeline.flush((raw / 4).max(1)),
            };
        }
        // A DBcc does not raise change_of_flow: a loop is visible as a PC
        // that is not the fall-through.
        let dbcc = op & 0xF0F8 == 0x50C8;
        let fdbcc = op & 0xFFF8 == 0xF248;
        let outcome = Outcome {
            taken: if dbcc {
                self.pc != self.ppc.wrapping_add(4)
            } else {
                self.change_of_flow
            },
            condition: if fdbcc {
                // The counter of a true condition is untouched.
                let counter = usize::from(op & 7);
                self.dar[counter] == self.dar_save[counter]
            } else {
                self.not_z_flag == 0
            },
        };
        let pipeline = &mut self.oep060.pipeline_040;
        match integer_times(op, &words, outcome) {
            Some(times) => {
                let before = pipeline.execute;
                // FBcc, FScc, FDBcc, FTRAPcc, FSAVE and FRESTORE wait for
                // the floating-point unit.
                if op & 0xFE00 == 0xF200 {
                    pipeline.execute = pipeline.execute.max(pipeline.fpu_idle());
                }
                pipeline.issue(times, 0);
                (pipeline.execute - before) as i32
            }
            None => pipeline.flush((raw / 4).max(1)),
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    const ONE: Times = times(1, 0, 1);

    /// Clocks that `sequence` adds between one-clock instructions.
    fn clocks(sequence: &[Times]) -> Vec<i32> {
        let mut pipeline = Pipeline040::default();
        for _ in 0..4 {
            pipeline.issue(ONE, 0);
        }
        sequence.iter().map(|t| pipeline.issue(*t, 0)).collect()
    }

    #[test]
    fn figure_10_1_simple_instructions() {
        assert_eq!(clocks(&[ONE, ONE, ONE, ONE]), [1, 1, 1, 1]);
    }

    #[test]
    fn figure_10_2_overlap() {
        // LEA $24(PC),A1 / ABCD D0,D1 / LEA $24(PC),A1 / TRAPF: the second
        // LEA has its lead time during the ABCD.
        let (lea, abcd) = (times(4, 3, 1), times(1, 0, 3));
        assert_eq!(clocks(&[lea, abcd, lea, ONE, ONE]), [4, 3, 2, 1, 1]);
    }

    #[test]
    fn figure_10_3_interlocked_stages() {
        // ABCD D0,D1 / ADD.L 4(A0,D3),D2: the ADD waits two clocks, one
        // more than its lead time, and executes for four.
        let (abcd, add) = (times(1, 0, 3), locked(5, 1, 4));
        assert_eq!(clocks(&[abcd, add, ONE, ONE]), [3, 4, 1, 1]);
    }

    fn fpu(op: u16, operand: u16) -> (Times, Option<FpuStages>) {
        let words = InsnWords {
            operand,
            ..InsnWords::default()
        };
        fpu_times(op, &words).unwrap()
    }

    /// Clocks of a floating-point sequence on an idle pipeline.
    fn fpu_clocks(sequence: &[(u16, u16)]) -> Vec<i32> {
        let mut pipeline = Pipeline040::default();
        for _ in 0..4 {
            pipeline.issue(ONE, 0);
        }
        let run = |(op, w): &(u16, u16)| {
            let (times, stages) = fpu(*op, *w);
            pipeline.issue_fpu(times, stages.unwrap())
        };
        sequence.iter().map(run).collect()
    }

    #[test]
    fn the_floating_point_unit_is_a_pipeline() {
        // fadd.s (a0),fp0 / (a0),fp1 / (a0),fp2 / (a0),fp3: the conversion
        // stage takes one operand in three clocks.
        let adds = [0x4422, 0x44A2, 0x4522, 0x45A2].map(|w| (0xF210, w));
        assert_eq!(fpu_clocks(&adds), [2, 3, 3, 3]);
        // fadd.s (a0),fp0 / fmove.s fp0,(a0): 2 + 3 + 2 clocks until the
        // sum is there and three for the store.
        assert_eq!(fpu_clocks(&[(0xF210, 0x4422), (0xF210, 0x6400)]), [2, 10]);
        // The same store of another register does not wait for the sum.
        assert_eq!(fpu_clocks(&[(0xF210, 0x4422), (0xF210, 0x6480)]), [2, 6]);
    }
}
