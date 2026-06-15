"""
Дизассемблер для процессора Intel 8080.
"""
from typing import List, Optional, Tuple

REG_NAMES = ['B', 'C', 'D', 'E', 'H', 'L', 'M', 'A']
RP_NAMES = ['B', 'D', 'H', 'SP']


class Disassembler:
    """Дизассемблер машинного кода i8080."""

    def __init__(self, origin: int = 0):
        self.origin = origin & 0xFFFF
        self.labels = {}

    def set_labels(self, labels: dict) -> None:
        """Установить словарь меток {имя: адрес}."""
        self.labels = labels

    def disassemble(self, data: bytes, origin: Optional[int] = None) -> List[str]:
        """Дизассемблирует байты в список строк."""
        if origin is not None:
            self.origin = origin & 0xFFFF
        lines = []
        pc = 0
        while pc < len(data):
            addr = (self.origin + pc) & 0xFFFF
            instr, size = self._decode(data, pc)
            label = self._find_label(addr)
            prefix = f'{label}:' if label else ''
            hex_part = ' '.join(f'{b:02X}' for b in data[pc:pc + size])
            asm = instr.ljust(24)
            lines.append(f'{addr:04X}  {hex_part.ljust(12)} {prefix}{asm}'.rstrip())
            pc += size
        return lines

    def disassemble_to_string(self, data: bytes, origin: Optional[int] = None) -> str:
        return '\n'.join(self.disassemble(data, origin))

    def _find_label(self, addr: int) -> Optional[str]:
        for name, value in self.labels.items():
            if value == addr:
                return name
        return None

    def _decode(self, data: bytes, pc: int) -> Tuple[str, int]:
        if pc >= len(data):
            return '???', 1
        op = data[pc]

        # NOP
        if op == 0x00:
            return 'NOP', 1
        if op == 0x76:
            return 'HLT', 1

        # MOV r1, r2
        if 0x40 <= op <= 0x7F:
            dst = REG_NAMES[(op >> 3) & 7]
            src = REG_NAMES[op & 7]
            if dst == 'M' and src == 'M':
                return 'HLT', 1
            return f'MOV {dst},{src}', 1

        # MVI r, d8
        if (op & 0xC7) == 0x06:
            reg = REG_NAMES[(op >> 3) & 7]
            if pc + 1 >= len(data):
                return f'MVI {reg},???', 1
            return f'MVI {reg},{data[pc + 1]:02X}H', 2

        if op == 0x36:
            if pc + 1 >= len(data):
                return 'MVI M,???', 1
            return f'MVI M,{data[pc + 1]:02X}H', 2

        # INR/DCR
        if (op & 0xC7) == 0x04:
            return f'INR {REG_NAMES[(op >> 3) & 7]}', 1
        if (op & 0xC7) == 0x05:
            return f'DCR {REG_NAMES[(op >> 3) & 7]}', 1

        # INX/DCX/DAD/LXI
        if (op & 0xCF) == 0x03:
            return f'INX {RP_NAMES[(op >> 4) & 3]}', 1
        if (op & 0xCF) == 0x0B:
            return f'DCX {RP_NAMES[(op >> 4) & 3]}', 1
        if (op & 0xCF) == 0x09:
            return f'DAD {RP_NAMES[(op >> 4) & 3]}', 1
        if (op & 0xCF) == 0x01:
            if pc + 2 >= len(data):
                return f'LXI {RP_NAMES[(op >> 4) & 3]},????H', 1
            val = data[pc + 1] | (data[pc + 2] << 8)
            return f'LXI {RP_NAMES[(op >> 4) & 3]},{val:04X}H', 3

        # LDAX/STAX
        if (op & 0xEF) == 0x0A:
            return f'LDAX {RP_NAMES[(op >> 4) & 3]}', 1
        if (op & 0xEF) == 0x02:
            return f'STAX {RP_NAMES[(op >> 4) & 3]}', 1

        # Arithmetic/logical r
        for base, mnem in ((0x80, 'ADD'), (0x88, 'ADC'), (0x90, 'SUB'), (0x98, 'SBB'),
                           (0xA0, 'ANA'), (0xA8, 'XRA'), (0xB0, 'ORA'), (0xB8, 'CMP')):
            if base <= op <= base + 7:
                return f'{mnem} {REG_NAMES[op & 7]}', 1

        # Immediate arithmetic/logical
        imm_map = {
            0xC6: 'ADI', 0xCE: 'ACI', 0xD6: 'SUI', 0xDE: 'SBI',
            0xE6: 'ANI', 0xEE: 'XRI', 0xF6: 'ORI', 0xFE: 'CPI',
            0xDB: 'IN', 0xD3: 'OUT',
        }
        if op in imm_map:
            if pc + 1 >= len(data):
                return f'{imm_map[op]} ???', 1
            return f'{imm_map[op]} {data[pc + 1]:02X}H', 2

        # Rotates / flag ops
        single = {
            0x07: 'RLC', 0x0F: 'RRC', 0x17: 'RAL', 0x1F: 'RAR',
            0x27: 'DAA', 0x2F: 'CMA', 0x37: 'STC', 0x3F: 'CMC',
            0xEB: 'XCHG', 0xE3: 'XTHL', 0xE9: 'PCHL', 0xF9: 'SPHL',
            0xF3: 'DI', 0xFB: 'EI',
            0x20: 'RIM', 0x30: 'SIM',
        }
        if op in single:
            return single[op], 1

        # Memory direct
        mem_map = {0x3A: 'LDA', 0x32: 'STA', 0x2A: 'LHLD', 0x22: 'SHLD'}
        if op in mem_map:
            if pc + 2 >= len(data):
                return f'{mem_map[op]} ????H', 1
            addr = data[pc + 1] | (data[pc + 2] << 8)
            return f'{mem_map[op]} {addr:04X}H', 3

        # PUSH/POP
        if (op & 0xCF) == 0xC5:
            return f'PUSH {RP_NAMES[(op >> 4) & 3]}', 1
        if (op & 0xCF) == 0xC1:
            rp = RP_NAMES[(op >> 4) & 3]
            name = 'PSW' if rp == 'SP' and op == 0xF1 else ('PSW' if op == 0xF5 else rp)
            if op == 0xF5:
                return 'PUSH PSW', 1
            if op == 0xF1:
                return 'POP PSW', 1
            return f'POP {rp}', 1

        # RST
        if (op & 0xC7) == 0xC7:
            return f'RST {(op >> 3) & 7}', 1

        # Jumps / calls / returns
        jmp_map = {
            0xC3: 'JMP', 0xC2: 'JNZ', 0xCA: 'JZ', 0xD2: 'JNC', 0xDA: 'JC',
            0xE2: 'JPO', 0xEA: 'JPE', 0xF2: 'JP', 0xFA: 'JM',
            0xCD: 'CALL', 0xC4: 'CNZ', 0xCC: 'CZ', 0xD4: 'CNC', 0xDC: 'CC',
            0xE4: 'CPO', 0xEC: 'CPE', 0xF4: 'CP', 0xFC: 'CM',
        }
        if op in jmp_map:
            if pc + 2 >= len(data):
                return f'{jmp_map[op]} ????H', 1
            addr = data[pc + 1] | (data[pc + 2] << 8)
            return f'{jmp_map[op]} {addr:04X}H', 3

        ret_map = {
            0xC9: 'RET', 0xC0: 'RNZ', 0xC8: 'RZ', 0xD0: 'RNC', 0xD8: 'RC',
            0xE0: 'RPO', 0xE8: 'RPE', 0xF0: 'RP', 0xF8: 'RM',
        }
        if op in ret_map:
            return ret_map[op], 1

        return f'DB {op:02X}H', 1


def disassemble_file(path: str, origin: int = 0) -> str:
    with open(path, 'rb') as f:
        data = f.read()
    return Disassembler(origin).disassemble_to_string(data)


def main():
    import argparse
    parser = argparse.ArgumentParser(description='Дизассемблер i8080')
    parser.add_argument('input', help='Входной бинарный файл')
    parser.add_argument('-o', '--origin', type=lambda x: int(x, 0), default=0,
                        help='Начальный адрес (по умолчанию 0)')
    parser.add_argument('-O', '--output', help='Выходной файл')
    args = parser.parse_args()
    result = disassemble_file(args.input, args.origin)
    if args.output:
        with open(args.output, 'w', encoding='utf-8') as f:
            f.write(result)
    else:
        print(result)


if __name__ == '__main__':
    main()
