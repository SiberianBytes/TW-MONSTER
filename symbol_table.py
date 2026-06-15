"""
Symbol Table implementation for the i8080 assembler.
"""
import ast
import operator
import re
from typing import Any, Callable, Dict, List, Optional, Tuple, Union

from errors import error_collector, AssemblyError, AssemblyWarning

class SymbolTable:
    """
    Symbol table for the assembler.
    
    Handles labels, constants, and other symbols defined in the source code.
    """
    
    def __init__(self):
        """Initialize a new symbol table."""
        self.symbols: Dict[str, Dict[str, Union[int, str, bool]]] = {}
        self.equ_values: Dict[str, int] = {}
        self.current_address: int = 0
        self.pass_num: int = 1
        
        # For conditional assembly
        self.conditions: List[bool] = []  # Stack of conditions for .IF/.ELSE/.ENDIF
        self.assembly_enabled: bool = True  # Current assembly state
        self.condition_stack: List[bool] = []  # Stack for nested conditions
        
        # For listing control
        self.title: Optional[str] = None
        self.listing_enabled: bool = True
        self.default_radix: int = 10  # Default number base (10 = decimal)
    
    def set_pass(self, pass_num: int) -> None:
        """Set the current pass number (1 or 2)."""
        self.pass_num = pass_num
    
    def set_location_counter(self, address: int) -> None:
        """Set the current location counter address."""
        self.current_address = address
    
    def get_location_counter(self) -> int:
        """Get the current location counter address."""
        return self.current_address
    
    def increment_location_counter(self, increment: int = 1) -> None:
        """Increment the location counter by the specified amount."""
        self.current_address += increment
    
    def define_label(self, name: str, value: Optional[int] = None, 
                    is_equ: bool = False, is_set: bool = False) -> bool:
        """
        Define a new label or update an existing one.
        
        Args:
            name: The name of the label
            value: The value to assign (defaults to current address)
            is_equ: Whether this is an EQU definition
            is_set: Whether this is a SET definition (can be redefined)
            
        Returns:
            bool: True if the label was defined successfully, False if it already exists
        """
        if name in self.symbols and not is_set:
            # Check if this is a redefinition
            if not self.symbols[name].get('is_set', False):
                return False
        
        value = value if value is not None else self.current_address
        self.symbols[name] = {
            'value': value,
            'is_equ': is_equ,
            'is_set': is_set,
            'defined': True,
            'references': self.symbols.get(name, {}).get('references', [])
        }
        return True
    
    def add_reference(self, name: str, address: int) -> None:
        """
        Add a reference to a symbol.
        
        Args:
            name: The name of the symbol
            address: The address where the symbol is referenced
        """
        if name not in self.symbols:
            self.symbols[name] = {
                'value': 0,  # Placeholder, will be resolved later
                'is_equ': False,
                'is_set': False,
                'defined': False,
                'references': [address]
            }
        else:
            if 'references' not in self.symbols[name]:
                self.symbols[name]['references'] = []
            self.symbols[name]['references'].append(address)
    
    def get_symbol(self, name: str) -> Optional[Dict[str, Union[int, str, bool]]]:
        """
        Get a symbol's definition.
        
        Args:
            name: The name of the symbol
            
        Returns:
            The symbol's definition or None if not found
        """
        return self.symbols.get(name)
    
    def get_symbol_value(self, name: str) -> Optional[int]:
        """
        Get a symbol's value.
        
        Args:
            name: The name of the symbol
            
        Returns:
            The symbol's value or None if not found
        """
        if name in self.symbols:
            return self.symbols[name].get('value')
        return None
    
    def is_defined(self, name: str) -> bool:
        """
        Check if a symbol is defined.
        
        Args:
            name: The name of the symbol
            
        Returns:
            bool: True if the symbol is defined, False otherwise
        """
        return name in self.symbols and self.symbols[name].get('defined', False)
    
    def get_undefined_symbols(self) -> List[str]:
        """
        Get a list of all undefined symbols.
        
        Returns:
            List of undefined symbol names
        """
        return [name for name, sym in self.symbols.items() 
                if not sym.get('defined', False)]

    def get_printable_symbol_table(self) -> str:
        """
        Returns a string representation of the symbol table for printing.
        """
        if not self.symbols:
            return "Symbol table is empty."

        lines = ["Symbol Table:", "-------------"]
        for name, data in sorted(self.symbols.items()):
            value = data.get('value', 'N/A')
            if isinstance(value, int):
                value_str = f"0x{value:04X}"
            else:
                value_str = str(value)
            lines.append(f"{name:<20} {value_str}")
        return "\n".join(lines)
    
    def resolve_equ_expressions(self) -> List[Tuple[str, str]]:
        """
        Resolve all EQU expressions.
        
        Returns:
            List of (symbol, error_message) for any errors
        """
        errors = []
        # First pass: collect all EQU definitions
        for name, sym in self.symbols.items():
            if sym.get('is_equ', False):
                try:
                    # TODO: Implement expression evaluation
                    # For now, just store the value as is
                    if isinstance(sym['value'], str):
                        sym['value'] = self.evaluate_expression(sym['value'])
                except (ValueError, KeyError) as e:
                    errors.append((name, f"Error in EQU expression: {e}"))
        return errors
    
    def evaluate_expression(self, expr: str, line_number: Optional[int] = None, 
                          file_name: Optional[str] = None) -> int:
        """
        Вычисляет числовое выражение, включая арифметические и битовые операции.
        
        Поддерживает:
        - Арифметические операции: +, -, *, /, //, %, **
        - Битовые операции: |, &, ^, ~, <<, >>
        - Группировку с помощью скобок
        - Унарные операции: +, -
        - Числа в разных системах счисления
        - Символы (метки и константы)
        
        Args:
            expr: Выражение для вычисления (например, "(2 + 3) * label")
            line_number: Номер строки для сообщений об ошибках
            file_name: Имя файла для сообщений об ошибках
            
        Returns:
            Вычисленное целочисленное значение
            
        Raises:
            AssemblyError: Если выражение некорректно
        """
        # Если ассемблирование отключено, возвращаем 0
        if not self.is_assembly_enabled():
            return 0
            
        class ExpressionEvaluator(ast.NodeVisitor):
            """Вычисляет выражения, используя AST."""
            def __init__(self, symbol_table, line_number=None, file_name=None):
                self.symbol_table = symbol_table
                self.line_number = line_number
                self.file_name = file_name
                self.operators = {
                    # Арифметические операции
                    ast.Add: ('+', operator.add),
                    ast.Sub: ('-', operator.sub),
                    ast.Mult: ('*', operator.mul),
                    ast.Div: ('/', operator.truediv),
                    ast.FloorDiv: ('//', operator.floordiv),
                    ast.Mod: ('%', operator.mod),
                    ast.Pow: ('**', operator.pow),
                    # Бинарные операции
                    ast.BitOr: ('|', operator.or_),
                    ast.BitAnd: ('&', operator.and_),
                    ast.BitXor: ('^', operator.xor),
                    ast.LShift: ('<<', operator.lshift),
                    ast.RShift: ('>>', operator.rshift),
                    # Унарные операции
                    ast.USub: ('-', operator.neg),
                    ast.UAdd: ('+', operator.pos),
                    ast.Invert: ('~', operator.invert),
                }
            
            def _add_error(self, message: str, node=None) -> None:
                """Добавляет сообщение об ошибке в коллектор."""
                line = self.line_number
                if node and hasattr(node, 'lineno'):
                    line = node.lineno
                error_collector.add_error(message, line_number=line, file_name=self.file_name)
            
            def visit_Num(self, node):
                return node.n
                
            def visit_Constant(self, node):
                if isinstance(node.value, (int, float)):
                    return int(node.value)
                self._add_error(
                    f"Неподдерживаемый тип константы: {type(node.value).__name__}",
                    node
                )
                return 0
                
            def visit_Name(self, node):
                name = node.id
                if name == '$':
                    return self.symbol_table.current_address
                if name in self.symbol_table.symbols:
                    return self.symbol_table.symbols[name].get('value', 0)
                elif name in self.symbol_table.equ_values:
                    return self.symbol_table.equ_values[name]
                else:
                    if self.symbol_table.pass_num == 1:
                        # На первом проходе возвращаем 0 для неопределенных символов
                        return 0
                    
                    self._add_error(f"Неизвестный символ: {name}", node)
                    return 0
            
            def visit_UnaryOp(self, node):
                op_type = type(node.op)
                if op_type not in self.operators:
                    self._add_error(f"Неподдерживаемая унарная операция: {op_type.__name__}", node)
                    return 0
                    
                op_name, op_func = self.operators[op_type]
                try:
                    operand = self.visit(node.operand)
                    return op_func(operand)
                except Exception as e:
                    self._add_error(f"Ошибка при выполнении унарной операции {op_name}: {e}", node)
                    return 0
            
            def visit_BinOp(self, node):
                left = self.visit(node.left)
                right = self.visit(node.right)
                
                op_type = type(node.op)
                if op_type not in self.operators:
                    self._add_error(f"Неподдерживаемая бинарная операция: {op_type.__name__}", node)
                    return 0
                
                op_name, op_func = self.operators[op_type]
                try:
                    result = op_func(left, right)
                    # Проверка на переполнение
                    if not -0x10000 <= result <= 0xFFFF:
                        self._add_error(
                            f"Результат выходит за допустимый диапазон 16-битного числа: {result}",
                            node
                        )
                    return result & 0xFFFF  # Обрезаем до 16 бит
                except ZeroDivisionError:
                    self._add_error("Деление на ноль", node)
                    return 0
                except Exception as e:
                    self._add_error(
                        f"Ошибка при выполнении операции {op_name} между {left} и {right}: {e}",
                        node
                    )
                    return 0
            
            def visit_Expression(self, node):
                return self.visit(node.body)
            
            def generic_visit(self, node):
                if isinstance(node, ast.Expression):
                    return super().generic_visit(node)
                self._add_error(
                    f"Неподдерживаемый элемент в выражении: {type(node).__name__}",
                    node
                )
                return 0
        
        # Удаляем лишние пробелы для лучшего отображения в сообщениях об ошибках
        expr = expr.strip()
        
        # Проверяем пустое выражение
        if not expr:
            error_collector.add_error(
                "Пустое выражение",
                line_number=line_number,
                file_name=file_name
            )
            return 0
        
        try:
            if expr.strip() == '$':
                return self.current_address
            # Сначала проверяем, является ли выражение шестнадцатеричным числом с суффиксом 'h'
            expr_upper = expr.upper()
            if expr_upper.endswith('H'):
                hex_str = expr_upper[:-1]
                if not hex_str:
                    error_collector.add_error(
                        "Отсутствует значение после суффикса 'h'",
                        line_number=line_number,
                        file_name=file_name
                    )
                    return 0
                # Удаляем ведущие нули, кроме последнего, если число не равно нулю
                if hex_str != '0':
                    hex_str = hex_str.lstrip('0') or '0'
                try:
                    return int(hex_str, 16)
                except ValueError:
                    pass  # Продолжаем обработку, если не удалось разобрать как hex
            
            # Пытаемся разобрать как простое число или символ
            try:
                return self._parse_number(expr)
            except ValueError:
                if expr in self.symbols:
                    return self.symbols[expr].get('value', 0)
                elif expr in self.equ_values:
                    return self.equ_values[expr]
                elif re.match(r'^[A-Za-z_.][A-Za-z0-9_.]*$', expr):
                    if self.pass_num == 1:
                        return 0
                    error_collector.add_error(
                        f"Неизвестный символ: {expr}",
                        line_number=line_number,
                        file_name=file_name
                    )
                    return 0
                
                # Если это не простое число и не символ, разбираем как выражение
                try:
                    # Заменяем шестнадцатеричные числа с суффиксом 'h' на 0x... перед парсингом
                    import re
                    def replace_hex(match):
                        hex_str = match.group(1).upper()
                        if not hex_str:
                            return '0x0'
                        if hex_str != '0':
                            hex_str = hex_str.lstrip('0') or '0'
                        return f'0x{hex_str}'
                    
                    # Заменяем все вхождения шаблона числа с суффиксом 'h' на 0x...
                    expr_processed = re.sub(r'([0-9A-Fa-f]*)H\b', replace_hex, expr_upper)
                    expr_processed = re.sub(r'(?<![A-Za-z0-9_])\$(?![A-Za-z0-9_])',
                                            str(self.current_address), expr_processed)
                    
                    tree = ast.parse(expr_processed, mode='eval')
                except SyntaxError as e:
                    error_collector.add_error(
                        f"Синтаксическая ошибка в выражении: {expr}\n{e.msg}",
                        line_number=line_number,
                        file_name=file_name
                    )
                    return 0
                
                evaluator = ExpressionEvaluator(self, line_number, file_name)
                result = evaluator.visit(tree)
                return int(result)  # Всегда возвращаем целое число
                
        except Exception as e:
            error_collector.add_error(
                f"Ошибка при вычислении выражения '{expr}': {str(e)}",
                line_number=line_number,
                file_name=file_name
            )
            return 0
    
    def push_condition(self, condition: bool) -> None:
        """Push a condition onto the condition stack."""
        self.condition_stack.append(self.assembly_enabled)
        self.assembly_enabled = condition and self.assembly_enabled
    
    def pop_condition(self) -> None:
        """Pop a condition from the condition stack."""
        if not self.condition_stack:
            raise IndexError("No condition to pop")
        self.assembly_enabled = self.condition_stack.pop()
    
    def toggle_condition(self) -> None:
        """Toggle the current condition (for .ELSE)."""
        if not self.condition_stack:
            raise IndexError("No condition to toggle")
        self.assembly_enabled = not self.assembly_enabled and self.condition_stack[-1]
    
    def is_assembly_enabled(self) -> bool:
        """Check if assembly is currently enabled."""
        return self.assembly_enabled
    
    def _parse_number(self, s: str, line_number: Optional[int] = None, 
                     file_name: Optional[str] = None) -> int:
        """
        Разбирает число из строки с поддержкой различных систем счисления.
        
        Поддерживает:
        - Десятичные: 1234, -42, +100
        - Шестнадцатеричные: $1234, 0x1234, 1234h, -0x1A, +$FF
        - Двоичные: %1010, 0b1010, 1010b, -%101, +0b1101
        - Восьмеричные: &1234, 0o1234, 1234o, 1234q, -&77, +0o777
        
        Args:
            s: Строка с числом
            line_number: Номер строки для сообщений об ошибках
            file_name: Имя файла для сообщений об ошибках
            
        Returns:
            Распознанное целое число в диапазоне -65535..65535
            
        Raises:
            ValueError: Если строка не является корректным числом
        """
        if not isinstance(s, str):
            error_collector.add_error(
                f"Ожидалась строка, получен {type(s).__name__}",
                line_number=line_number,
                file_name=file_name
            )
            return 0
            
        s = s.strip().lower()
        if not s:
            error_collector.add_error(
                "Пустая строка вместо числа",
                line_number=line_number,
                file_name=file_name
            )
            return 0
        
        # Определяем знак числа
        sign = 1
        if s[0] == '-':
            sign = -1
            s = s[1:]
        elif s[0] == '+':
            s = s[1:]
        
        if not s:
            error_collector.add_error(
                "Отсутствует число после знака",
                line_number=line_number,
                file_name=file_name
            )
            return 0
        
        # Функция для проверки допустимых символов в числе
        def is_valid_number(num_str: str, base: int) -> bool:
            try:
                int(num_str, base)
                return True
            except ValueError:
                return False
        
        # Функция для парсинга числа с обработкой ошибок
        def parse_with_base(num_str: str, base: int, prefix: str = '') -> int:
            try:
                value = int(num_str, base)
                # Проверяем на переполнение 16-битного числа со знаком
                if not -32768 <= value * sign <= 65535:
                    error_collector.add_warning(
                        f"Число {prefix}{num_str} выходит за допустимый диапазон 16-битного числа",
                        line_number=line_number,
                        file_name=file_name
                    )
                return value * sign
            except ValueError:
                error_collector.add_error(
                    f"Недопустимые символы в {base}-ричном числе: {prefix}{num_str}",
                    line_number=line_number,
                    file_name=file_name
                )
                return 0
        
        # Обработка двоичных чисел (0b1010 или 1010b или %1010)
        if s.startswith('0b'):
            return parse_with_base(s[2:], 2, '0b')
        if s.startswith('%'):
            return parse_with_base(s[1:], 2, '%')
        if s.endswith('b'):
            if len(s) == 1:
                error_collector.add_error(
                    "Отсутствует значение после префикса 'b'",
                    line_number=line_number,
                    file_name=file_name
                )
                return 0
            return parse_with_base(s[:-1], 2, s[-1] + 'b')
            
        # Обработка восьмеричных чисел (0o755, &755, 755o, 755q)
        if s.startswith('0o'):
            return parse_with_base(s[2:], 8, '0o')
        if s.startswith('&'):
            return parse_with_base(s[1:], 8, '&')
        if s.endswith('o') or s.endswith('q'):
            if len(s) == 1:
                error_collector.add_error(
                    f"Отсутствует значение после суффикса '{s[0]}'",
                    line_number=line_number,
                    file_name=file_name
                )
                return 0
            return parse_with_base(s[:-1], 8, s[-1])
        # Убрана поддержка восьмеричных чисел с ведущим нулём (например, 0777)
        # чтобы избежать конфликта с шестнадцатеричными числами, начинающимися с 0 (например, 0FFFFh)
            
        # Обработка шестнадцатеричных чисел (0xDEAD, $DEAD, DEADh)
        if s.startswith('0x'):
            return parse_with_base(s[2:], 16, '0x')
        if s.startswith('$'):
            return parse_with_base(s[1:], 16, '$')
        if s.endswith('h'):
            if len(s) == 1:
                error_collector.add_error(
                    "Отсутствует значение после суффикса 'h'",
                    line_number=line_number,
                    file_name=file_name
                )
                return 0
            # Удаляем ведущие нули, кроме последнего, если число не равно нулю
            hex_str = s[:-1]
            if hex_str != '0':
                hex_str = hex_str.lstrip('0') or '0'
            return parse_with_base(hex_str, 16, s[-1] + 'h')
            
        # Обработка десятичных чисел (по умолчанию)
        if not s.isdigit() and not (s[0] in '+-' and s[1:].isdigit()):
            # Если это не число, пробуем вычислить как выражение
            try:
                return self.evaluate_expression(('-' if sign == -1 else '') + s, 
                                             line_number, file_name)
            except Exception as e:
                error_collector.add_error(
                    f"Не удалось разобрать число или выражение: {s}\n{str(e)}",
                    line_number=line_number,
                    file_name=file_name
                )
                return 0
        
        return parse_with_base(s, self.default_radix)

    def get_printable_symbol_table(self) -> str:
        """
        Returns a string representation of the symbol table for printing.
        """
        if not self.symbols:
            return "Symbol table is empty."

        lines = ["Symbol Table:", "-------------"]
        for name, data in sorted(self.symbols.items()):
            value = data.get('value', 'N/A')
            if isinstance(value, int):
                value_str = f"0x{value:04X}"
            else:
                value_str = str(value)
            lines.append(f"{name:<20} {value_str}")
        return "\n".join(lines)
    
    def get_printable_equ_table(self) -> str:
        """
        Returns a string representation of the EQU constants for printing.
        """
        equ_symbols = {name: data for name, data in self.symbols.items() 
                      if data.get('is_equ', False)}
        
        if not equ_symbols:
            return "EQU table is empty."
        
        lines = ["EQU Constants:", "--------------"]
        for name, data in sorted(equ_symbols.items()):
            value = data.get('value', 'N/A')
            if isinstance(value, int):
                value_str = f"0x{value:04X} ({value})"
            else:
                value_str = str(value)
            is_set = " (SET)" if data.get('is_set', False) else ""
            lines.append(f"{name:<20} {value_str}{is_set}")
        return "\n".join(lines)