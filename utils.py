"""Вспомогательные функции для ассемблера i8080."""
from typing import List


def split_args(text: str) -> List[str]:
    """
    Разбивает строку аргументов по запятым с учётом кавычек и скобок.
    """
    args: List[str] = []
    buf: List[str] = []
    depth = 0
    in_quote = None
    i = 0
    n = len(text)

    while i < n:
        ch = text[i]
        if in_quote:
            buf.append(ch)
            if ch == '\\' and i + 1 < n:
                buf.append(text[i + 1])
                i += 2
                continue
            if ch == in_quote:
                in_quote = None
        else:
            if ch in ('"', "'"):
                in_quote = ch
                buf.append(ch)
            elif ch == '(':
                depth += 1
                buf.append(ch)
            elif ch == ')':
                depth -= 1
                buf.append(ch)
            elif ch == ',' and depth == 0:
                arg = ''.join(buf).strip()
                if arg:
                    args.append(arg)
                buf = []
            else:
                buf.append(ch)
        i += 1

    arg = ''.join(buf).strip()
    if arg:
        args.append(arg)
    return args


def parse_operands(line: str) -> tuple:
    """
    Разбирает строку инструкции на мнемонику и список операндов.
    """
    line = line.strip()
    if not line:
        return '', []

    # EQU / SET без точки: NAME EQU expr
    upper = line.upper()
    for sep in (' EQU ', ' SET '):
        if sep in upper:
            idx = upper.index(sep)
            name = line[:idx].strip()
            value = line[idx + len(sep):].strip()
            if name and not name.startswith('.'):
                directive = '.EQU' if sep.strip() == 'EQU' else '.SET'
                return directive, [name, value]

    # NAME = value
    if '=' in line and not line.startswith('.'):
        name, _, value = line.partition('=')
        name = name.strip()
        value = value.strip()
        if name and value and ' ' not in name:
            return '.EQU', [name, value]

    # Мнемоника и операнды
    comma_parts = [p.strip() for p in line.split(',', 1)]
    first = comma_parts[0].split(None, 1)
    mnemonic = first[0]
    operands = []
    if len(first) > 1:
        operands.append(first[1].strip())
    if len(comma_parts) > 1:
        operands.append(comma_parts[1].strip())
    return mnemonic, operands
