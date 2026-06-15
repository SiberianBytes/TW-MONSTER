"""
Симулятор процессора Intel 8080.
"""
from dataclasses import dataclass, field
from typing import Callable, Dict, List, Optional, Tuple


@dataclass
class CPUState:
    """Состояние процессора."""
    a: int = 0
    b: int = 0
    c: int = 0
    d: int = 0
    e: int = 0
    h: int = 0
    l: int = 0
    sp: int = 0
    pc: int = 0
    flags: int = 0  # S Z 0 A 0 P 0 CY (bits: 7,6,4,2,0)
    halted: bool = False
    interrupts_enabled: bool = False
    cycles: int = 0

    @property
    def bc(self) -> int:
        return (self.b << 8) | self.c

    @bc.setter
    def bc(self, val: int) -> None:
        self.b = (val >> 8) & 0xFF
        self.c = val & 0xFF

    @property
    def de(self) -> int:
        return (self.d << 8) | self.e

    @de.setter
    def de(self, val: int) -> None:
        self.d = (val >> 8) & 0xFF
        self.e = val & 0xFF

    @property
    def hl(self) -> int:
        return (self.h << 8) | self.l

    @hl.setter
    def hl(self, val: int) -> None:
        self.h = (val >> 8) & 0xFF
        self.l = val & 0xFF

    @property
    def cy(self) -> bool:
        return bool(self.flags & 0x01)

    @cy.setter
    def cy(self, val: bool) -> None:
        if val:
            self.flags |= 0x01
        else:
            self.flags &= ~0x01

    @property
    def p(self) -> bool:
        return bool(self.flags & 0x04)

    @p.setter
    def p(self, val: bool) -> None:
        if val:
            self.flags |= 0x04
        else:
            self.flags &= ~0x04

    @property
    def ac(self) -> bool:
        return bool(self.flags & 0x10)

    @ac.setter
    def ac(self, val: bool) -> None:
        if val:
            self.flags |= 0x10
        else:
            self.flags &= ~0x10

    @property
    def z(self) -> bool:
        return bool(self.flags & 0x40)

    @z.setter
    def z(self, val: bool) -> None:
        if val:
            self.flags |= 0x40
        else:
            self.flags &= ~0x40

    @property
    def s(self) -> bool:
        return bool(self.flags & 0x80)

    @s.setter
    def s(self, val: bool) -> None:
        if val:
            self.flags |= 0x80
        else:
            self.flags &= ~0x80


class I8080:
    """Эмулятор Intel 8080."""

    MEMORY_SIZE = 0x10000

    def __init__(self):
        self.memory = bytearray(self.MEMORY_SIZE)
        self.ports_in: Dict[int, Callable[[], int]] = {}
        self.ports_out: Dict[int, Callable[[int], None]] = {}
        self.state = CPUState()
        self.last_instruction = ''
        self.breakpoints: set = set()

    def reset(self, pc: int = 0, sp: int = 0xFFFF) -> None:
        self.state = CPUState(pc=pc & 0xFFFF, sp=sp & 0xFFFF)
        self.last_instruction = ''

    def load_program(self, data: bytes, origin: int = 0) -> None:
        origin &= 0xFFFF
        for i, b in enumerate(data):
            if origin + i < self.MEMORY_SIZE:
                self.memory[origin + i] = b
        self.state.pc = origin

    def read8(self, addr: int) -> int:
        return self.memory[addr & 0xFFFF]

    def write8(self, addr: int, val: int) -> None:
        self.memory[addr & 0xFFFF] = val & 0xFF

    def read16(self, addr: int) -> int:
        addr &= 0xFFFF
        return self.memory[addr] | (self.memory[(addr + 1) & 0xFFFF] << 8)

    def write16(self, addr: int, val: int) -> None:
        addr &= 0xFFFF
        self.memory[addr] = val & 0xFF
        self.memory[(addr + 1) & 0xFFFF] = (val >> 8) & 0xFF

    def push(self, val: int) -> None:
        self.state.sp = (self.state.sp - 1) & 0xFFFF
        self.write8(self.state.sp, val >> 8)
        self.state.sp = (self.state.sp - 1) & 0xFFFF
        self.write8(self.state.sp, val & 0xFF)

    def pop(self) -> int:
        lo = self.read8(self.state.sp)
        self.state.sp = (self.state.sp + 1) & 0xFFFF
        hi = self.read8(self.state.sp)
        self.state.sp = (self.state.sp + 1) & 0xFFFF
        return lo | (hi << 8)

    def _parity(self, val: int) -> bool:
        return bin(val & 0xFF).count('1') % 2 == 0

    def _set_szp(self, val: int) -> None:
        val &= 0xFF
        self.state.s = val >= 0x80
        self.state.z = val == 0
        self.state.p = self._parity(val)

    def _get_reg(self, code: int) -> int:
        if code == 0:
            return self.state.b
        if code == 1:
            return self.state.c
        if code == 2:
            return self.state.d
        if code == 3:
            return self.state.e
        if code == 4:
            return self.state.h
        if code == 5:
            return self.state.l
        if code == 6:
            return self.read8(self.state.hl)
        return self.state.a

    def _set_reg(self, code: int, val: int) -> None:
        val &= 0xFF
        if code == 0:
            self.state.b = val
        elif code == 1:
            self.state.c = val
        elif code == 2:
            self.state.d = val
        elif code == 3:
            self.state.e = val
        elif code == 4:
            self.state.h = val
        elif code == 5:
            self.state.l = val
        elif code == 6:
            self.write8(self.state.hl, val)
        else:
            self.state.a = val

    def _add(self, val: int, with_carry: bool = False) -> None:
        carry_in = 1 if with_carry and self.state.cy else 0
        result = self.state.a + val + carry_in
        self.state.ac = ((self.state.a & 0x0F) + (val & 0x0F) + carry_in) > 0x0F
        self.state.cy = result > 0xFF
        self.state.a = result & 0xFF
        self._set_szp(self.state.a)

    def _sub(self, val: int, with_borrow: bool = False) -> None:
        borrow_in = 1 if with_borrow and self.state.cy else 0
        result = self.state.a - val - borrow_in
        self.state.ac = (self.state.a & 0x0F) < (val & 0x0F) + borrow_in
        self.state.cy = result < 0
        self.state.a = result & 0xFF
        self._set_szp(self.state.a)

    def _logic(self, val: int, op: str) -> None:
        if op == 'ana':
            self.state.a &= val
            self.state.cy = False
            self.state.ac = True
        elif op == 'ora':
            self.state.a |= val
            self.state.cy = False
            self.state.ac = False
        elif op == 'xra':
            self.state.a ^= val
            self.state.cy = False
            self.state.ac = False
        self._set_szp(self.state.a)

    def _cmp(self, val: int) -> None:
        result = self.state.a - val
        self.state.cy = result < 0
        self.state.ac = (self.state.a & 0x0F) < (val & 0x0F)
        self._set_szp(result & 0xFF)

    def _inr(self, code: int) -> None:
        val = self._get_reg(code) + 1
        self._set_reg(code, val)
        self._set_szp(val)
        self.state.ac = val & 0x0F == 0

    def _dcr(self, code: int) -> None:
        val = self._get_reg(code) - 1
        self._set_reg(code, val)
        self._set_szp(val)
        self.state.ac = (val & 0x0F) == 0x0F

    def _dad(self, rp: int) -> None:
        pairs = [self.state.bc, self.state.de, self.state.hl, self.state.sp]
        val = self.state.hl + pairs[rp]
        self.state.cy = val > 0xFFFF
        self.state.hl = val & 0xFFFF

    def _condition(self, cc: int) -> bool:
        s = self.state
        return {
            0: not s.z,       # NZ
            1: s.z,           # Z
            2: not s.cy,      # NC
            3: s.cy,          # C
            4: not s.p,       # PO
            5: s.p,           # PE
            6: not s.s,       # P
            7: s.s,           # M
        }.get(cc, False)

    def step(self) -> int:
        """Выполнить одну инструкцию. Возвращает число тактов."""
        if self.state.halted:
            return 0
        pc = self.state.pc
        op = self.read8(pc)
        cycles = 4
        s = self.state

        # MOV
        if 0x40 <= op <= 0x7F:
            if op == 0x76:
                s.halted = True
                self.last_instruction = 'HLT'
                s.pc += 1
                s.cycles += 7
                return 7
            dst, src = (op >> 3) & 7, op & 7
            self._set_reg(dst, self._get_reg(src))
            self.last_instruction = f'MOV {dst},{src}'
            s.pc += 1
            s.cycles += 5
            return 5

        # MVI
        if (op & 0xC7) == 0x06:
            self._set_reg((op >> 3) & 7, self.read8(pc + 1))
            self.last_instruction = 'MVI'
            s.pc += 2
            s.cycles += 7
            return 7

        # INR/DCR
        if (op & 0xC7) == 0x04:
            self._inr((op >> 3) & 7)
            self.last_instruction = 'INR'
            s.pc += 1
            s.cycles += 5
            return 5
        if (op & 0xC7) == 0x05:
            self._dcr((op >> 3) & 7)
            self.last_instruction = 'DCR'
            s.pc += 1
            s.cycles += 5
            return 5

        # INX/DCX
        if (op & 0xCF) == 0x03:
            rp = (op >> 4) & 3
            pairs = [s.bc, s.de, s.hl, s.sp]
            pairs[rp] = (pairs[rp] + 1) & 0xFFFF
            s.bc, s.de, s.hl, s.sp = pairs[0], pairs[1], pairs[2], pairs[3]
            self.last_instruction = 'INX'
            s.pc += 1
            s.cycles += 5
            return 5
        if (op & 0xCF) == 0x0B:
            rp = (op >> 4) & 3
            pairs = [s.bc, s.de, s.hl, s.sp]
            pairs[rp] = (pairs[rp] - 1) & 0xFFFF
            s.bc, s.de, s.hl, s.sp = pairs[0], pairs[1], pairs[2], pairs[3]
            self.last_instruction = 'DCX'
            s.pc += 1
            s.cycles += 5
            return 5

        # DAD
        if (op & 0xCF) == 0x09:
            self._dad((op >> 4) & 3)
            self.last_instruction = 'DAD'
            s.pc += 1
            s.cycles += 10
            return 10

        # LXI
        if (op & 0xCF) == 0x01:
            rp = (op >> 4) & 3
            val = self.read16(pc + 1)
            if rp == 0:
                s.bc = val
            elif rp == 1:
                s.de = val
            elif rp == 2:
                s.hl = val
            else:
                s.sp = val
            self.last_instruction = 'LXI'
            s.pc += 3
            s.cycles += 10
            return 10

        # LDAX/STAX
        if (op & 0xEF) == 0x0A:
            addr = s.bc if ((op >> 4) & 3) == 0 else s.de
            s.a = self.read8(addr)
            self.last_instruction = 'LDAX'
            s.pc += 1
            s.cycles += 7
            return 7
        if (op & 0xEF) == 0x02:
            addr = s.bc if ((op >> 4) & 3) == 0 else s.de
            self.write8(addr, s.a)
            self.last_instruction = 'STAX'
            s.pc += 1
            s.cycles += 7
            return 7

        # Arithmetic/logical register
        for base, fn in ((0x80, lambda v: self._add(v)), (0x88, lambda v: self._add(v, True)),
                         (0x90, lambda v: self._sub(v)), (0x98, lambda v: self._sub(v, True)),
                         (0xA0, lambda v: self._logic(v, 'ana')), (0xA8, lambda v: self._logic(v, 'xra')),
                         (0xB0, lambda v: self._logic(v, 'ora')), (0xB8, lambda v: self._cmp(v))):
            if base <= op <= base + 7:
                fn(self._get_reg(op & 7))
                self.last_instruction = 'ALU'
                s.pc += 1
                s.cycles += 4
                return 4

        # Immediate
        imm_ops = {
            0xC6: ('ADI', lambda v: self._add(v)),
            0xCE: ('ACI', lambda v: self._add(v, True)),
            0xD6: ('SUI', lambda v: self._sub(v)),
            0xDE: ('SBI', lambda v: self._sub(v, True)),
            0xE6: ('ANI', lambda v: self._logic(v, 'ana')),
            0xEE: ('XRI', lambda v: self._logic(v, 'xra')),
            0xF6: ('ORI', lambda v: self._logic(v, 'ora')),
            0xFE: ('CPI', lambda v: self._cmp(v)),
        }
        if op in imm_ops:
            name, fn = imm_ops[op]
            fn(self.read8(pc + 1))
            self.last_instruction = name
            s.pc += 2
            s.cycles += 7
            return 7

        # IN/OUT
        if op == 0xDB:
            port = self.read8(pc + 1)
            s.a = self.ports_in.get(port, lambda: 0)()
            self.last_instruction = f'IN {port:02X}H'
            s.pc += 2
            s.cycles += 10
            return 10
        if op == 0xD3:
            port = self.read8(pc + 1)
            val = self.read8(pc + 1)
            if port in self.ports_out:
                self.ports_out[port](s.a)
            self.last_instruction = f'OUT {val:02X}H'
            s.pc += 2
            s.cycles += 10
            return 10

        # Single-byte misc
        singles = {
            0x00: ('NOP', 4, lambda: None),
            0x07: ('RLC', 4, lambda: setattr(s, 'a', ((s.a << 1) | (s.cy and 1)) & 0xFF) or setattr(s, 'cy', s.a >= 0x80)),
            0x0F: ('RRC', 4, lambda: (setattr(s, 'cy', bool(s.a & 1)), setattr(s, 'a', ((s.a >> 1) | (0x80 if s.cy else 0)) & 0xFF))),
            0x17: ('RAL', 4, None),
            0x1F: ('RAR', 4, None),
            0x27: ('DAA', 4, self._daa),
            0x2F: ('CMA', 4, lambda: setattr(s, 'a', (~s.a) & 0xFF)),
            0x37: ('STC', 4, lambda: setattr(s, 'cy', True)),
            0x3F: ('CMC', 4, lambda: setattr(s, 'cy', not s.cy)),
            0xEB: ('XCHG', 4, self._xchg),
            0xE3: ('XTHL', 20, self._xthl),
            0xE9: ('PCHL', 5, lambda: setattr(s, 'pc', s.hl)),
            0xF9: ('SPHL', 5, lambda: setattr(s, 'sp', s.hl)),
            0xF3: ('DI', 4, lambda: setattr(s, 'interrupts_enabled', False)),
            0xFB: ('EI', 4, lambda: setattr(s, 'interrupts_enabled', True)),
        }
        if op in singles:
            name, cyc, fn = singles[op]
            if op == 0x17:
                new_cy = bool(s.a & 0x80)
                s.a = ((s.a << 1) | (1 if s.cy else 0)) & 0xFF
                s.cy = new_cy
            elif op == 0x1F:
                new_cy = bool(s.a & 1)
                s.a = ((s.a >> 1) | (0x80 if s.cy else 0)) & 0xFF
                s.cy = new_cy
            elif fn:
                fn()
            self.last_instruction = name
            if name != 'PCHL':
                s.pc += 1
            s.cycles += cyc
            return cyc

        # Memory direct
        mem_ops = {0x3A: 'LDA', 0x32: 'STA', 0x2A: 'LHLD', 0x22: 'SHLD'}
        if op in mem_ops:
            addr = self.read16(pc + 1)
            if op == 0x3A:
                s.a = self.read8(addr)
            elif op == 0x32:
                self.write8(addr, s.a)
            elif op == 0x2A:
                s.hl = self.read16(addr)
            elif op == 0x22:
                self.write16(addr, s.hl)
            self.last_instruction = mem_ops[op]
            s.pc += 3
            cyc = 13 if op in (0x3A, 0x32) else 16
            s.cycles += cyc
            return cyc

        # PUSH/POP
        if (op & 0xCF) == 0xC5:
            rp = (op >> 4) & 3
            val = [s.bc, s.de, s.hl, (s.a << 8) | s.flags][rp]
            self.push(val)
            self.last_instruction = 'PUSH'
            s.pc += 1
            s.cycles += 11
            return 11
        if (op & 0xCF) == 0xC1:
            rp = (op >> 4) & 3
            val = self.pop()
            if rp == 0:
                s.bc = val
            elif rp == 1:
                s.de = val
            elif rp == 2:
                s.hl = val
            else:
                s.a = (val >> 8) & 0xFF
                s.flags = val & 0xFF
            self.last_instruction = 'POP'
            s.pc += 1
            s.cycles += 10
            return 10

        # RST
        if (op & 0xC7) == 0xC7:
            self.push(s.pc)
            s.pc = ((op >> 3) & 7) * 8
            self.last_instruction = f'RST {(op >> 3) & 7}'
            s.cycles += 11
            return 11

        # JMP/CALL conditional
        jump_ops = {
            0xC3: (0, False), 0xC2: (0, True), 0xCA: (1, True), 0xD2: (2, True),
            0xDA: (3, True), 0xE2: (4, True), 0xEA: (5, True), 0xF2: (6, True),
            0xFA: (7, True), 0xCD: (0, False), 0xC4: (0, True), 0xCC: (1, True),
            0xD4: (2, True), 0xDC: (3, True), 0xE4: (4, True), 0xEC: (5, True),
            0xF4: (6, True), 0xFC: (7, True),
        }
        if op in jump_ops:
            cc, conditional = jump_ops[op]
            addr = self.read16(pc + 1)
            taken = (not conditional) or self._condition(cc)
            if taken:
                if op >= 0xCD:
                    self.push(s.pc + 3)
                    s.pc = addr
                    self.last_instruction = 'CALL'
                    s.cycles += 17
                    return 17
                s.pc = addr
                self.last_instruction = 'JMP'
                s.cycles += 10
                return 10
            s.pc += 3
            self.last_instruction = 'Jcc'
            s.cycles += 10
            return 10

        # RET conditional
        ret_ops = {0xC9: (0, False), 0xC0: (0, True), 0xC8: (1, True), 0xD0: (2, True),
                   0xD8: (3, True), 0xE0: (4, True), 0xE8: (5, True), 0xF0: (6, True),
                   0xF8: (7, True)}
        if op in ret_ops:
            cc, conditional = ret_ops[op]
            if (not conditional) or self._condition(cc):
                s.pc = self.pop()
                self.last_instruction = 'RET'
                s.cycles += 10
                return 10
            s.pc += 1
            self.last_instruction = 'Rcc'
            s.cycles += 5
            return 5

        # Unknown opcode
        s.pc += 1
        self.last_instruction = f'??? {op:02X}H'
        s.cycles += 4
        return 4

    def _daa(self) -> None:
        a = self.state.a
        if self.state.ac or (a & 0x0F) > 9:
            a += 6
        if self.state.cy or a > 0x9F:
            a += 0x60
            self.state.cy = True
        self.state.a = a & 0xFF
        self._set_szp(self.state.a)

    def _xchg(self) -> None:
        self.state.de, self.state.hl = self.state.hl, self.state.de

    def _xthl(self) -> None:
        lo = self.read8(self.state.sp)
        hi = self.read8(self.state.sp + 1)
        self.write8(self.state.sp, self.state.l)
        self.write8(self.state.sp + 1, self.state.h)
        self.state.l = lo
        self.state.h = hi

    def run(self, max_steps: int = 100000) -> int:
        steps = 0
        while steps < max_steps and not self.state.halted:
            if self.state.pc in self.breakpoints:
                break
            self.step()
            steps += 1
        return steps

    def get_registers_display(self) -> str:
        s = self.state
        flags = f"S={int(s.s)} Z={int(s.z)} AC={int(s.ac)} P={int(s.p)} CY={int(s.cy)}"
        return (
            f"A={s.a:02X}  B={s.b:02X}  C={s.c:02X}  D={s.d:02X}  E={s.e:02X}\n"
            f"H={s.h:02X}  L={s.l:02X}  SP={s.sp:04X}  PC={s.pc:04X}\n"
            f"BC={s.bc:04X}  DE={s.de:04X}  HL={s.hl:04X}\n"
            f"Flags: {flags}  IE={int(s.interrupts_enabled)}  Halted={int(s.halted)}\n"
            f"Cycles: {s.cycles}  Last: {self.last_instruction}"
        )

    def get_memory_dump(self, start: int, count: int = 16) -> List[str]:
        lines = []
        for row in range(0, count, 16):
            addr = (start + row) & 0xFFFF
            hex_bytes = ' '.join(f'{self.read8(addr + i):02X}' for i in range(16))
            ascii_part = ''.join(
                chr(self.read8(addr + i)) if 32 <= self.read8(addr + i) < 127 else '.'
                for i in range(16)
            )
            lines.append(f'{addr:04X}: {hex_bytes}  {ascii_part}')
        return lines
