"""Запуск всех тестовых .asm файлов."""
import glob
import os
import sys
from assembler import Assembler, AssemblerError

def main():
    os.chdir(os.path.dirname(os.path.abspath(__file__)))
    files = sorted(glob.glob('*.asm'))
    ok, fail = 0, 0
    for f in files:
        try:
            Assembler().assemble_file(f, '_test_out.bin')
            print(f'OK  {f}')
            ok += 1
        except AssemblerError as e:
            print(f'FAIL {f}: {e}')
            fail += 1
    print(f'\nИтого: {ok} OK, {fail} FAIL')
    return 0 if fail == 0 else 1

if __name__ == '__main__':
    sys.exit(main())
