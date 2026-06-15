"""Verify assembler output against expected opcodes in test file."""
import re
import sys

def main():
    expected = []
    with open('i8080_instruction_test.asm', encoding='utf-8') as f:
        for line in f:
            m = re.search(r';\s*((?:[0-9A-F]{2}\s*)+)', line, re.I)
            if m:
                bytes_str = m.group(1).strip().split()
                expected.extend(int(b, 16) for b in bytes_str)

    with open('test_out.bin', 'rb') as f:
        actual = list(f.read())

    print(f'Expected {len(expected)} bytes, got {len(actual)} bytes')
    mismatches = []
    for i, (e, a) in enumerate(zip(expected, actual)):
        if e != a:
            mismatches.append((i, e, a))
    if len(expected) != len(actual):
        print(f'Length mismatch')
    for i, e, a in mismatches[:30]:
        print(f'  offset {i}: expected 0x{e:02X}, got 0x{a:02X}')
    print(f'Total mismatches: {len(mismatches)}')
    if not mismatches and len(expected) == len(actual):
        print('ALL OK')
        return 0
    return 1

if __name__ == '__main__':
    sys.exit(main())
