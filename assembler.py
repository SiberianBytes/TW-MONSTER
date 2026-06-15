"""
Основной модуль ассемблера i8080.

Обеспечивает двухпроходную ассемблирование исходного кода в машинный код.
"""
import sys
from typing import Dict, List, Tuple, Optional, Union, BinaryIO
from pathlib import Path

from preprocessor import Preprocessor
from symbol_table import SymbolTable
from utils import split_args, parse_operands
from directives import (
    OrgDirective, DbDirective, DwDirective, DsDirective, 
    EquDirective, SetDirective, IfDirective, ElseDirective, 
    EndifDirective, EndDirective, Directive,
    TitleDirective, ListDirective, PageDirective, RadixDirective
)
from opcodes import get_opcode, OPCODES

class AssemblerError(Exception):
    """Исключение, возникающее при ошибках ассемблирования."""
    pass

class Assembler:
    """
    Основной класс ассемблера i8080.
    
    Обрабатывает исходный код, управляет таблицей символов и генерирует
    машинный код.
    """
    
    def __init__(self, include_paths: Optional[List[str]] = None):
        """
        Инициализация ассемблера.
        
        Args:
            include_paths: Список путей для поиска включаемых файлов
        """
        self.symbol_table = SymbolTable()
        self.preprocessor = Preprocessor(include_paths=include_paths)
        self.directives = self._setup_directives()
        self.current_address = 0
        self.pass_num = 1  # 1 или 2
        self.verbose = False
        # Файл вывода будет установлен при запуске второго прохода
        self.output_file: Optional[str] = None
    
    def _setup_directives(self) -> Dict[str, Directive]:
        """Инициализация поддерживаемых директив ассемблера."""
        directives = {
            '.ORG': OrgDirective(),
            '.DB': DbDirective(),
            '.DW': DwDirective(),
            '.DS': DsDirective(),
            '.EQU': EquDirective(),
            '.SET': SetDirective(),
            '.IF': IfDirective(),
            '.ELSE': ElseDirective(),
            '.ENDIF': EndifDirective(),
            '.END': EndDirective(),
            '.TITLE': TitleDirective(),
            '.LIST': ListDirective(True),
            '.NOLIST': ListDirective(False),
            '.PAGE': PageDirective(),
            '.RADIX': RadixDirective(),
        }
        return directives
    
    def assemble_file(self, input_file: str, output_file: str, verbose: bool = False) -> None:
        """
        Ассемблирование исходного файла в выходной файл.
        
        Args:
            input_file: Путь к исходному файлу
            output_file: Путь для сохранения скомпилированного файла
        """
        # Первый проход - сбор символов и их значений
        print(f"Открыт файл '{input_file}' для ассемблирования.")
        print("Шаг 1/2: построение таблицы символов...")
        self.pass_num = 1
        self.symbol_table.set_pass(self.pass_num)
        self.current_address = 0
        self.output_file = None
        self.verbose = verbose
        if hasattr(self, '_expr_cache'):
            self._expr_cache.clear()
        self._process_file(input_file)
        if verbose:
            print(self.symbol_table.get_printable_symbol_table())
            print()  # Пустая строка для разделения
            print(self.symbol_table.get_printable_equ_table())
        print("Первый проход завершён.")
        
        # Второй проход - генерация кода
        print("Шаг 2/2: генерация машинного кода...")
        self.pass_num = 2
        self.symbol_table.set_pass(self.pass_num)
        self.current_address = 0
        self.output_file = output_file
        self.verbose = verbose
        # Очищаем выходной файл перед вторым проходом
        with open(output_file, 'wb'):
            pass
        self._process_file(input_file, output_file)
        print(f"Второй проход завершён. Машинный код сохранён в '{output_file}'.")
    
    def _process_file(self, input_file: str, output_file: Optional[str] = None) -> None:
        """
        Обработка файла в текущем проходе.
        
        Args:
            input_file: Путь к исходному файлу
            output_file: Путь для сохранения результата (None для первого прохода)
        """
        # Инициализируем переменную для номера строки
        line_num = 0
        try:
            # Предварительная обработка (макросы, включения и т.д.)
            processed_lines, line_map = self.preprocessor.preprocess(input_file)
            
            for processed_line_num, line in enumerate(processed_lines, 1):
                try:
                    info = line_map.get(processed_line_num - 1)
                    if isinstance(info, tuple) and len(info) == 2:
                        original_line_num = info[1]
                    else:
                        original_line_num = processed_line_num
                    self._process_line(line.strip(), original_line_num, output_file)
                except StopIteration:
                    break
                except Exception as e:
                    info = line_map.get(processed_line_num - 1)
                    if isinstance(info, tuple) and len(info) == 2:
                        original_line_num = info[1]
                    else:
                        original_line_num = processed_line_num
                    raise AssemblerError(f"Ошибка в строке {original_line_num}: {str(e)}")
                
        except Exception as e:
            # Если ошибка произошла до обработки строк или в preprocess
            if line_num == 0:
                raise AssemblerError(f"Ошибка при обработке файла: {str(e)}")
            else:
                # Перевыбрасываем уже обработанное исключение
                raise
    
    def _log(self, message: str) -> None:
        if self.verbose:
            print(message)

    def _process_line(self, line: str, line_num: int, output_file: Optional[str] = None) -> None:
        """
        Обработка одной строки исходного кода.
        
        Args:
            line: Строка исходного кода
            line_num: Номер строки (для сообщений об ошибках)
            output_file: Файл для записи результата (None для первого прохода)
        """
        if not line or line.startswith(';'):
            return  # Пропускаем пустые строки и комментарии

        # Пропускаем строки, если условная компиляция отключена
        if not self.symbol_table.is_assembly_enabled():
            return

        self.symbol_table.set_location_counter(self.current_address)
        # Обработка меток
        label = None
        if ':' in line:
            label_part, _, rest_of_line = line.partition(':')
            label = label_part.strip()
            line = rest_of_line.strip()

        # Теперь определяем метку, если она была
        if label:
            self._log(f"Pass {self.pass_num}, Line {line_num}: Found label '{label}' at address 0x{self.current_address:04X}")
            if not self.symbol_table.define_label(label, self.current_address) and self.pass_num == 1:
                raise AssemblerError(f"Повторное определение метки: {label}")

        if line.startswith('.'):
            parts = line.split(None, 1)
            directive_name = parts[0].upper()
            if directive_name in ('.EQU', '.SET') and len(parts) > 1:
                rest = parts[1].strip()
                sp = rest.split(None, 1)
                args = [sp[0], sp[1]] if len(sp) == 2 else [rest]
            else:
                args = split_args(parts[1]) if len(parts) > 1 else []
            if directive_name.startswith(('.EQU', '.SET')):
                self._log(f"Pass {self.pass_num}, Line {line_num}: Processing EQU/SET: {line}")
            self._process_directive(directive_name, args, line_num)
            return

        mnemonic_or_dir, operands_or_args = parse_operands(line)

        if mnemonic_or_dir.startswith('.'):
            self._process_directive(mnemonic_or_dir, operands_or_args, line_num)
            return

        if not line:
            return

        self._log(f"Pass {self.pass_num}, Line {line_num}: Processing instruction '{line}'")
        self._process_instruction(mnemonic_or_dir, operands_or_args, line_num, output_file)
        
    def _process_directive(self, directive_name: str, args: List[str], line_num: int) -> None:
        directive_name = directive_name.upper()
        if directive_name not in self.directives:
            raise AssemblerError(f"Неизвестная директива: {directive_name}")

        self._log(f"Pass {self.pass_num}, Line {line_num}: Processing directive '{directive_name}' with args {args}")
        directive = self.directives[directive_name]
        try:
            size, data = directive.process(args, self.symbol_table, self.current_address)
        except StopIteration:
            raise
        self._log(f"Pass {self.pass_num}, Line {line_num}: Address after directive '{directive_name}' is 0x{self.current_address:04X} -> 0x{self.current_address + size:04X}")

        if self.pass_num == 2 and data and self.output_file:
            with open(self.output_file, 'ab') as f:
                f.write(data)

        self.current_address += size
    
    def _process_instruction(self, mnemonic: str, operands: List[str], line_num: int, output_file: Optional[str] = None) -> None:
        mnemonic = mnemonic.upper()
        opcode = get_opcode(mnemonic, operands)
        if not opcode:
            raise AssemblerError(f"Неизвестная инструкция или некорректные операнды: {mnemonic} {', '.join(operands)}")

        if self.pass_num == 2 and output_file:
            machine_code = self._gen_machine_code(opcode, operands, line_num)
            with open(output_file, 'ab') as f:
                f.write(machine_code)

        self.current_address += opcode.size
    
    def _get_register_code(self, reg: str) -> int:
        """
        Получение кода регистра.
        
        Args:
            reg: Имя регистра (A, B, C, D, E, H, L, M)
            
        Returns:
            int: Код регистра (0-7)
            
        Raises:
            ValueError: Если регистр не существует
        """
        reg = reg.upper()
        reg_map = {
            'B': 0, 'C': 1, 'D': 2, 'E': 3,
            'H': 4, 'L': 5, 'M': 6, 'A': 7
        }
        
        if reg not in reg_map:
            raise ValueError(f"Неизвестный регистр: {reg}")
            
        return reg_map[reg]
    
    def _get_register_pair_code(self, rp: str) -> int:
        """
        Получение кода регистровой пары.
        
        Args:
            rp: Имя регистровой пары (BC, DE, HL, SP)
            
        Returns:
            int: Код регистровой пары (0-3)
            
        Raises:
            ValueError: Если регистровая пара не существует
        """
        rp = rp.upper()
        rp_map = {
            'B': 0, 'BC': 0, 'D': 1, 'DE': 1,
            'H': 2, 'HL': 2, 'SP': 3, 'PSW': 3
        }
        
        if rp not in rp_map:
            raise ValueError(f"Неизвестная регистровая пара: {rp}")
            
        return rp_map[rp]

    def _gen_machine_code(self, opcode, operands: List[str], line_num: int = 0, file_name: str = None) -> bytes:
        """Исправленная генерация машинного кода (поддержка RST, INR/DCR и др.)."""
        if file_name is None:
            file_name = "<unknown>"

        mnem = opcode.mnemonic.upper()
        machine = bytearray([opcode.opcode])
        operands_upper = [op.upper() for op in operands]

        # Быстрый случай: инструкции без операндов (NOP, RLC и др.)
        if not operands:
            return bytes(machine)

        # --- Специальные случаи ---
        # RST n (n = 0..7)
        if mnem == 'RST':
            if len(operands) != 1:
                raise AssemblerError("RST требует один операнд")
            n = self._evaluate_expression(operands[0], line_num, file_name)
            if not (0 <= n <= 7):
                raise AssemblerError(f"Недопустимый номер вектора RST: {n}")
            machine[0] = 0xC7 | (n << 3)
            return bytes(machine)

        # MVI r, d8 | MVI M, d8
        if mnem == 'MVI' and len(operands) == 2:
            reg = operands_upper[0]
            value = self._evaluate_expression(operands[1], line_num, file_name)
            if not (0 <= value <= 0xFF):
                raise AssemblerError("8-битное значение вне диапазона")
            if reg == 'M':
                machine[0] = 0x36
            else:
                machine[0] = 0x06 | (self._get_register_code(reg) << 3)
            machine.append(value & 0xFF)
            return bytes(machine)

        # LXI rp, d16
        if mnem == 'LXI' and len(operands) == 2:
            rp_code = self._get_register_pair_code(operands_upper[0])
            value = self._evaluate_expression(operands[1], line_num, file_name)
            if not (0 <= value <= 0xFFFF):
                raise AssemblerError("16-битное значение вне диапазона")
            machine[0] = 0x01 | (rp_code << 4)
            machine.extend([value & 0xFF, (value >> 8) & 0xFF])
            return bytes(machine)

        # LDAX / STAX
        if mnem in ('LDAX', 'STAX') and len(operands) == 1:
            rp = operands_upper[0]
            if rp in ('B', 'BC'):
                rp_code = 0
            elif rp in ('D', 'DE'):
                rp_code = 1
            else:
                raise AssemblerError(f"{mnem} допускает только BC или DE")
            machine[0] = (0x0A if mnem == 'LDAX' else 0x02) | (rp_code << 4)
            return bytes(machine)

        # LDA/STA/LHLD/SHLD a16
        if mnem in ('LDA', 'STA', 'LHLD', 'SHLD') and len(operands) == 1:
            addr = self._evaluate_expression(operands[0], line_num, file_name)
            if not (0 <= addr <= 0xFFFF):
                raise AssemblerError("16-битный адрес вне диапазона")
            base_map = {'LDA': 0x3A, 'STA': 0x32, 'LHLD': 0x2A, 'SHLD': 0x22}
            machine[0] = base_map[mnem]
            machine.extend([addr & 0xFF, (addr >> 8) & 0xFF])
            return bytes(machine)

        # --- Обработка операндов по типам ---
        for idx, (operand, (op_type, _)) in enumerate(zip(operands, opcode.operands)):
            opu = operand.upper()
            # Регистры
            if op_type == 'r':
                reg_code = self._get_register_code(opu)
                if mnem == 'MOV' and len(operands) == 2:
                    if idx == 0:
                        machine[0] = (machine[0] & 0b11000111) | (reg_code << 3)
                    else:
                        machine[0] = (machine[0] & 0b11111000) | reg_code
                elif mnem in ('ADD', 'ADC', 'SUB', 'SBB', 'ANA', 'XRA', 'ORA', 'CMP'):
                    base_map = {
                        'ADD': 0x80, 'ADC': 0x88, 'SUB': 0x90, 'SBB': 0x98,
                        'ANA': 0xA0, 'XRA': 0xA8, 'ORA': 0xB0, 'CMP': 0xB8
                    }
                    machine[0] = base_map[mnem] | reg_code
                elif mnem in ('INR', 'DCR'):
                    base = 0x04 if mnem == 'INR' else 0x05
                    machine[0] = base | (reg_code << 3)
            # Регистровые пары
            elif op_type == 'rp':
                rp_code = self._get_register_pair_code(opu)
                if mnem in ('PUSH', 'POP'):
                    machine[0] = (0xC5 if mnem == 'PUSH' else 0xC1) | (rp_code << 4)
                else:
                    machine[0] = (machine[0] & 0b11001111) | (rp_code << 4)
            # 8-битовое непосредственное
            elif op_type == 'd8':
                val = self._evaluate_expression(operand, line_num, file_name)
                if not (0 <= val <= 0xFF):
                    raise AssemblerError("8-битное значение вне диапазона")
                machine.append(val & 0xFF)
            # 16-битовое непосредственное
            elif op_type == 'd16':
                val = self._evaluate_expression(operand, line_num, file_name)
                if not (0 <= val <= 0xFFFF):
                    raise AssemblerError("16-битное значение вне диапазона")
                machine.extend([val & 0xFF, (val >> 8) & 0xFF])
            # 16-битный адрес
            elif op_type == 'a16':
                addr = self._evaluate_expression(operand, line_num, file_name)
                if not (0 <= addr <= 0xFFFF):
                    raise AssemblerError("16-битный адрес вне диапазона")
                machine.extend([addr & 0xFF, (addr >> 8) & 0xFF])
            # 8-битное значение для IN/OUT/RST
            elif op_type == 'n':
                val = self._evaluate_expression(operand, line_num, file_name)
                if not (0 <= val <= 0xFF):
                    raise AssemblerError("8-битное значение вне диапазона")
                machine.append(val & 0xFF)
            else:
                raise AssemblerError(f"Неподдерживаемый тип операнда: {op_type}")

        return bytes(machine)

    def _evaluate_expression(self, expr: str, line_num: int = 0, file_name: str = None) -> int:
        """
        Вычисление значения арифметического выражения.
        
        Поддерживает:
        - Числовые литералы: 123, 0x1A, 1101B, 755O, 1AH, $1A, &H1A
        - Арифметические операции: +, -, *, /, % (деление целочисленное)
        - Битовые операции: &, |, ^, ~, <<, >>
        - Сравнения: ==, !=, <, >, <=, >=
        - Логические операции: and, or, not
        - Скобки для изменения приоритета операций
        - Идентификаторы (метки и константы из таблицы символов)
        - Строковые литералы в кавычках ("строка", 'строка')
        - Конкатенация строк с помощью +
        
        Args:
            expr: Выражение для вычисления
            line_num: Номер строки для сообщений об ошибках (опционально)
            file_name: Имя файла для сообщений об ошибках (опционально)
            
        Returns:
            int: Результат вычисления (для строковых литералов возвращается первый символ)
            
        Raises:
            ValueError: Если выражение не может быть вычислено
        """
        import ast
        import operator
        import re
        
        # Кэширование результатов вычисления
        cache_key = (expr, self.pass_num, line_num, file_name)
        if hasattr(self, '_expr_cache') and cache_key in self._expr_cache:
            return self._expr_cache[cache_key]
            
        if not hasattr(self, '_expr_cache'):
            self._expr_cache = {}
            
        def format_error(msg):
            if line_num and file_name:
                return f"{file_name}:{line_num}: {msg}"
            elif line_num:
                return f"Строка {line_num}: {msg}"
            return msg
        
        expr = expr.strip()
        
        # Простой символ (включая локальные метки .name)
        if re.match(r'^[A-Za-z_.][A-Za-z0-9_.]*$', expr):
            if self.symbol_table.is_defined(expr):
                val = self.symbol_table.get_symbol_value(expr)
                if val is not None:
                    return val
            if expr == '$':
                return self.current_address
            if self.pass_num == 1:
                return 0
            raise ValueError(f"Неизвестный символ: {expr}")

        # Проверка на строковый литерал
        if (len(expr) >= 2 and 
            ((expr[0] == '"' and expr[-1] == '"') or 
             (expr[0] == '\'' and expr[-1] == '\''))):
            # Возвращаем ASCII-код первого символа строки
            if len(expr) == 2:  # Пустая строка
                return 0
            return ord(expr[1])
            
        # Функция для преобразования числовых литералов
        def parse_number(s: str) -> int:
            # Удаляем префиксы/суффиксы и преобразуем в число
            s_upper = s.upper()
            try:
                if s_upper.startswith('0X'):
                    return int(s[2:], 16)
                elif s_upper.startswith('$'):
                    return int(s[1:], 16)
                elif s_upper.startswith('&H'):
                    return int(s[2:], 16)
                elif s_upper.endswith('H'):
                    # Для шестнадцатеричных чисел с суффиксом 'h' убираем суффикс и преобразуем
                    hex_str = s_upper[:-1]
                    if not hex_str:  # Проверяем, что есть цифры перед 'h'
                        raise ValueError("Отсутствует шестнадцатеричное число перед 'h'")
                    # Удаляем ведущие нули, кроме последнего, если число не равно нулю
                    if hex_str != '0':
                        hex_str = hex_str.lstrip('0') or '0'
                    return int(hex_str, 16)
                elif s_upper.endswith('B'):
                    return int(s_upper[:-1], 2)
                elif s_upper.endswith('O') or s_upper.endswith('Q'):
                    return int(s_upper[:-1], 8)
                elif s_upper.isdigit() or (s_upper[0] == '-' and s_upper[1:].isdigit()):
                    return int(s_upper)
                else:
                    # Пробуем найти символ в таблице символов
                    if self.symbol_table.is_defined(s):
                        value = self.symbol_table.get_symbol_value(s)
                        if value is not None:
                            return value
                    raise ValueError(f"Некорректный числовой формат: {s}")
            except ValueError as e:

                raise
            
        # Заменяем все числовые литералы на их десятичные эквиваленты
        def replace_numbers(expr: str) -> str:
            # Ищем все числовые литералы, включая шестнадцатеричные с суффиксом 'h'
            pattern = r'\b(?:0[xX][0-9A-Fa-f]+|\$[0-9A-Fa-f]+|&H[0-9A-Fa-f]+|\b[0-9A-Fa-f]+[Hh]\b|\b[0-9]+[BQO]?\b)'
            
            def replace_match(match):
                try:
                    return str(parse_number(match.group(0)))
                except ValueError:
                    return match.group(0)
            
            return re.sub(pattern, replace_match, expr)
        
        # Обработка унарных операций (например, -5)
        def handle_unary_ops(expr: str) -> str:
            # Заменяем унарные минусы на 'u-'
            expr = re.sub(r'(?<![\w\)\]])-', 'u-', expr)
            return expr
        
        try:
            # Сначала обрабатываем числовые литералы, включая шестнадцатеричные с 'h'
            expr = replace_numbers(expr)
            
            # Затем обрабатываем унарные операции
            expr = handle_unary_ops(expr)
            
            # Отладочная информация

            
            # Если выражение - это просто число, возвращаем его
            try:
                return int(expr)
            except ValueError:
                pass
                
            # Парсим выражение в AST
            try:
                node = ast.parse(expr, mode='eval')
            except SyntaxError as e:




                raise
            
            # Безопасный обработчик операций
            class EvalVisitor(ast.NodeVisitor):
                def __init__(self, symbol_table, assembler):
                    self.symbol_table = symbol_table
                    self.assembler = assembler
                    self.operators = {
                        ast.Add: operator.add,
                        ast.Sub: operator.sub,
                        ast.Mult: operator.mul,
                        ast.Div: operator.floordiv,
                        ast.Mod: operator.mod,
                        ast.BitAnd: operator.and_,
                        ast.BitOr: operator.or_,
                        ast.BitXor: operator.xor,
                        ast.LShift: operator.lshift,
                        ast.RShift: operator.rshift,
                        ast.USub: operator.neg,
                        ast.Invert: operator.inv,
                    }
                
                def visit_Num(self, node):
                    return node.n
                
                def visit_Str(self, node):
                    # Return ASCII code of first character for string literals
                    return ord(node.s[0]) if node.s else 0
                
                def visit_Name(self, node):
                    # Check if this is a symbol in the symbol table
                    if hasattr(self.symbol_table, 'symbols') and node.id in self.symbol_table.symbols:
                        value = self.symbol_table.symbols[node.id].get('value')
                        if value is not None:
                            return value
                    
                    # In first pass, return 0 for unknown symbols
                    if self.symbol_table.pass_num == 1:
                        return 0
                    
                    # Check if this is an assembly-time constant
                    if hasattr(self.assembler, 'macros') and node.id in self.assembler.macros:
                        return self.assembler.macros[node.id]
                    
                    # Check if this is a numeric constant
                    try:
                        # Use symbol_table's _parse_number method
                        return self.symbol_table._parse_number(node.id)
                    except ValueError:
                        pass
                        
                    # Suggest similar symbol names on error
                    similar = []
                    if hasattr(self.symbol_table, 'symbols'):
                        from difflib import get_close_matches
                        similar = get_close_matches(node.id, self.symbol_table.symbols.keys(), n=3, cutoff=0.6)
                    
                    msg = f"Unknown identifier: {node.id}"
                    if similar:
                        msg += f" (did you mean: {', '.join(similar)})"
                    raise ValueError(msg)                

                def visit_UnaryOp(self, node):
                    op = self.operators[type(node.op)]
                    return op(self.visit(node.operand))
                
                def visit_Compare(self, node):
                    left = self.visit(node.left)
                    if len(node.ops) != 1 or len(node.comparators) != 1:
                        raise ValueError("Chained comparisons are not supported, use logical operators")
                    
                    op = node.ops[0]
                    right = self.visit(node.comparators[0])
                    
                    if isinstance(op, ast.Eq):
                        return int(left == right)
                    elif isinstance(op, ast.NotEq):
                        return int(left != right)
                    elif isinstance(op, ast.Lt):
                        return int(left < right)
                    elif isinstance(op, ast.LtE):
                        return int(left <= right)
                    elif isinstance(op, ast.Gt):
                        return int(left > right)
                    elif isinstance(op, ast.GtE):
                        return int(left >= right)
                    else:
                        raise ValueError(f"Unsupported comparison operator: {type(op).__name__}")
                        
                def visit_BoolOp(self, node):
                    values = [self.visit(value) for value in node.values]
                    if isinstance(node.op, ast.And):
                        return int(all(values))
                    else:  # ast.Or
                        return int(any(values))
                        
                def visit_BinOp(self, node):
                    left = self.visit(node.left)
                    right = self.visit(node.right)
                    
                    # Handle string concatenation
                    if isinstance(node.op, ast.Add) and (isinstance(left, str) or isinstance(right, str)):
                        return str(left) + str(right)
                        
                    try:
                        return self.operators[type(node.op)](left, right)
                    except (TypeError, ValueError) as e:
                        raise ValueError(f"Error performing operation: {type(node.op).__name__} between {left!r} and {right!r}: {e}")
                
                def visit_Expression(self, node):
                    return self.visit(node.body)
                
                def generic_visit(self, node):
                    raise ValueError(f"Unsupported expression node: {type(node).__name__}")
            
            evaluator = EvalVisitor(self.symbol_table, self)
            node = ast.parse(expr, mode='eval')
            result = evaluator.visit(node)
            
            # Cache the result
            self._expr_cache[cache_key] = result
            
            # Optimization: Perform constant folding
            if isinstance(result, (int, float)) and not isinstance(expr, (int, float)):
                try:
                    # Try to replace the expression with a constant in the symbol table
                    if hasattr(self.symbol_table, 'symbols'):
                        for name, sym in list(self.symbol_table.symbols.items()):
                            if sym.get('value') == result and isinstance(name, str) and name.isidentifier():
                                # Found a constant with the same value, use its name
                                self.symbol_table.define_constant(name, result)
                except Exception:
                    pass
            
            return result
            
        except SyntaxError as e:
            raise ValueError(f"Синтаксическая ошибка в выражении: {expr}")
        except Exception as e:
            if self.pass_num == 1:
                return 0
            error_msg = str(e)
            # Добавляем контекст к ошибке, если доступен
            if line_num or file_name:
                error_msg = format_error(error_msg)
            else:
                error_msg = f"Ошибка вычисления выражения '{expr}': {error_msg}"
                
            # Предлагаем возможные исправления для часто встречающихся ошибок
            if "Неизвестный идентификатор" in error_msg:
                # Уже есть предложения похожих идентификаторов
                pass
            elif "Неподдерживаемая операция" in error_msg:
                error_msg += "\nПоддерживаемые операции: +, -, *, /, %, &, |, ^, ~, <<, >>, ==, !=, <, >, <=, >=, and, or, not"
                
            raise ValueError(error_msg) from e

    def assemble_string(self, source: str) -> bytes:
        """
        Ассемблирование строки с исходным кодом.
        
        Args:
            source: Исходный код на ассемблере
            
        Returns:
            bytes: Сгенерированный машинный код
        """
            # Используем временный файл для ассемблирования строки
        import tempfile
        with tempfile.NamedTemporaryFile(mode='w+', suffix='.asm', delete=False) as f:
            f.write(source)
            temp_file = f.name
        
        try:
            # Ассемблируем временный файл
            output = tempfile.NamedTemporaryFile(delete=False, suffix='.bin')
            output.close()
            
            self.assemble_file(temp_file, output.name)
            
            # Читаем результат
            with open(output.name, 'rb') as f:
                return f.read()
        finally:
            # Удаляем временные файлы
            import os
            if os.path.exists(temp_file):
                os.unlink(temp_file)
            if os.path.exists(output.name):
                os.unlink(output.name)


def main():
    """
    Точка входа для запуска ассемблера из командной строки.
    """
    import argparse
    import sys
    import os
    
    parser = argparse.ArgumentParser(description='Ассемблер для процессора i8080')
    parser.add_argument('input_file', help='Исходный файл на ассемблере')
    parser.add_argument('-o', '--output', default='a.out', help='Выходной файл (по умолчанию: a.out)')
    parser.add_argument('-v', '--verbose', action='store_true', help='Выводить подробную информацию')
    
    args = parser.parse_args()
    
    if not os.path.exists(args.input_file):
        print(f'Ошибка: файл {args.input_file} не найден', file=sys.stderr)
        return 1
    
    try:
        assembler = Assembler()
        assembler.assemble_file(args.input_file, args.output, args.verbose)
        if args.verbose:
            print(f'Сборка успешно завершена. Результат сохранен в {args.output}')
        return 0
    except Exception as e:
        print(f'Ошибка при ассемблировании: {e}', file=sys.stderr)
        if args.verbose:
            import traceback
            traceback.print_exc()
        return 1


if __name__ == '__main__':
    main()
