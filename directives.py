# -*- coding: utf-8 -*-
"""
Assembler directives for the i8080 assembler.
"""
from typing import Dict, List, Optional, Tuple, Union, Any
from dataclasses import dataclass

@dataclass
class Directive:
    """Base class for assembler directives."""
    name: str
    min_args: int
    max_args: int
    
    def process(self, args: List[str], symbol_table: Any, current_address: int) -> Tuple[int, bytes]:
        """
        Process the directive.
        
        Args:
            args: List of arguments to the directive
            symbol_table: The symbol table
            current_address: Current assembly address
            
        Returns:
            Tuple of (size_in_bytes, bytes_written)
        """
        raise NotImplementedError("Subclasses must implement process()")

class OrgDirective(Directive):
    """.ORG directive - set the current assembly address."""
    
    def __init__(self):
        super().__init__(".org", 1, 1)
    
    def process(self, args: List[str], symbol_table: Any, current_address: int) -> Tuple[int, bytes]:
        try:
            new_address = symbol_table.evaluate_expression(args[0])
            if new_address < 0 or new_address > 0xFFFF:
                raise ValueError(f"Address 0x{new_address:04X} out of range")
            # Update the location counter in the symbol table
            symbol_table.set_location_counter(new_address)
            # Return the difference to update the assembler's location counter
            return new_address - current_address, b''
        except (ValueError, KeyError) as e:
            raise ValueError(f"Invalid address expression: {args[0]}: {e}")

class DbDirective(Directive):
    """.DB directive - define byte(s)."""
    
    def __init__(self):
        super().__init__(".db", 1, None)
    
    def _parse_string_literal(self, s: str) -> bytes:
        r"""
        Разбор строкового литерала с поддержкой escape-последовательностей.
        
        Поддерживаемые escape-последовательности:
        \\ - обратный слэш
        \" - двойная кавычка
        \' - одинарная кавычка
        \n - новая строка (LF)
        \r - возврат каретки (CR)
        \t - табуляция
        \xHH - символ с кодом HH (шестнадцатеричный)
        \0 - нулевой байт
        
        Args:
            s: Строковый литерал (без внешних кавычек)
            
        Returns:
            bytes: Байтовое представление строки
            
        Raises:
            ValueError: При неверном формате строки или escape-последовательности
        """
        result = bytearray()
        i = 0
        n = len(s)
        
        while i < n:
            if s[i] == '\\' and i + 1 < n:
                # Обработка escape-последовательностей
                i += 1
                if s[i] == '\\':
                    result.append(ord('\\'))
                elif s[i] == '"':
                    result.append(ord('"'))
                elif s[i] == '\'':
                    result.append(ord('\''))
                elif s[i] == 'n':
                    result.append(ord('\n'))
                elif s[i] == 'r':
                    result.append(ord('\r'))
                elif s[i] == 't':
                    result.append(ord('\t'))
                elif s[i] == '0':
                    result.append(0)
                elif s[i] == 'x' and i + 2 <= n:
                    # Шестнадцатеричная escape-последовательность \xHH
                    try:
                        hex_str = s[i+1:i+3]
                        if len(hex_str) != 2 or not all(c in '0123456789ABCDEFabcdef' for c in hex_str):
                            raise ValueError
                        result.append(int(hex_str, 16))
                        i += 2
                    except (ValueError, IndexError):
                        raise ValueError(f"Некорректная шестнадцатеричная escape-последовательность в строке")
                else:
                    raise ValueError(f"Неизвестная escape-последовательность: \\{s[i]}")
            else:
                # Обычный символ
                result.append(ord(s[i]))
            i += 1
            
        return bytes(result)
    
    def process(self, args: List[str], symbol_table: Any, current_address: int) -> Tuple[int, bytes]:
        result = bytearray()
        
        for arg in args:
            # Обработка строк в кавычках
            if len(arg) >= 2 and ((arg[0] == '"' and arg[-1] == '"') or (arg[0] == '\'' and arg[-1] == '\'')):
                try:
                    # Извлекаем содержимое строки и обрабатываем escape-последовательности
                    s = arg[1:-1]  # Удаляем кавычки
                    result.extend(self._parse_string_literal(s))
                except ValueError as e:
                    raise ValueError(f"Ошибка в строковом литерале '{arg}': {e}")
            else:
                # Числовое значение
                try:
                    value = symbol_table.evaluate_expression(arg)
                    if value < -128 or value > 255:
                        raise ValueError(f"Значение 0x{value:04X} выходит за допустимый диапазон для .db")
                    result.append(value & 0xFF)
                except (ValueError, KeyError) as e:
                    raise ValueError(f"Некорректное байтовое значение: {arg}: {e}")
        
        return len(result), bytes(result)

class DwDirective(Directive):
    """.DW directive - define word(s) (16-bit)."""
    
    def __init__(self):
        super().__init__(".dw", 1, None)
    
    def process(self, args: List[str], symbol_table: Any, current_address: int) -> Tuple[int, bytes]:
        result = bytearray()
        
        for arg in args:
            try:
                value = symbol_table.evaluate_expression(arg)
                if value < -32768 or value > 65535:
                    raise ValueError(f"Value 0x{value:04X} out of range for .dw")
                result.extend([value & 0xFF, (value >> 8) & 0xFF])
            except (ValueError, KeyError) as e:
                raise ValueError(f"Invalid word value: {arg}: {e}")
        
        return len(result), bytes(result)

class DsDirective(Directive):
    """.DS directive - define storage (reserve bytes)."""
    
    def __init__(self):
        super().__init__(".ds", 1, 2)
    
    def process(self, args: List[str], symbol_table: Any, current_address: int) -> Tuple[int, bytes]:
        try:
            count = symbol_table.evaluate_expression(args[0])
            if count < 0:
                raise ValueError("Count cannot be negative")
                
            # Optional fill value (default: 0)
            fill = 0
            if len(args) > 1:
                fill = symbol_table.evaluate_expression(args[1])
                if fill < 0 or fill > 255:
                    raise ValueError("Fill value must be 0-255")
            
            return count, bytes([fill] * count)
        except (ValueError, KeyError) as e:
            raise ValueError(f"Invalid .ds arguments: {', '.join(args)}: {e}")

class EquDirective(Directive):
    """.EQU directive - define a constant."""
    
    def __init__(self):
        super().__init__(".equ", 2, 2)
    
    def process(self, args: List[str], symbol_table: Any, current_address: int) -> Tuple[int, bytes]:
        symbol = args[0]
        value = args[1]
        
        try:
            # Evaluate the expression
            eval_value = symbol_table.evaluate_expression(value)
            symbol_table.define_label(symbol, eval_value, is_equ=True)
            return 0, b''
        except (ValueError, KeyError) as e:
            raise ValueError(f"Invalid .equ expression: {value}: {e}")

class SetDirective(EquDirective):
    """.SET directive - define a modifiable constant."""
    
    def __init__(self):
        super().__init__()
        self.name = ".set"
    
    def process(self, args: List[str], symbol_table: Any, current_address: int) -> Tuple[int, bytes]:
        symbol = args[0]
        value = args[1]
        
        try:
            # Evaluate the expression
            eval_value = symbol_table.evaluate_expression(value)
            symbol_table.define_label(symbol, eval_value, is_equ=True, is_set=True)
            return 0, b''
        except (ValueError, KeyError) as e:
            raise ValueError(f"Invalid .set expression: {value}: {e}")

class IfDirective(Directive):
    """.IF directive - conditional assembly."""
    
    def __init__(self):
        super().__init__(".if", 1, 1)
    
    def process(self, args: List[str], symbol_table: Any, current_address: int) -> Tuple[int, bytes]:
        try:
            condition = symbol_table.evaluate_expression(args[0])
            symbol_table.push_condition(condition)
            return 0, b''
        except (ValueError, KeyError) as e:
            raise ValueError(f"Invalid .if condition: {args[0]}: {e}")


class ElseDirective(Directive):
    """.ELSE directive - else part of conditional assembly."""
    
    def __init__(self):
        super().__init__(".else", 0, 0)
    
    def process(self, args: List[str], symbol_table: Any, current_address: int) -> Tuple[int, bytes]:
        if not symbol_table.conditions:
            raise ValueError(".ELSE without matching .IF")
        symbol_table.toggle_condition()
        return 0, b''


class EndifDirective(Directive):
    """.ENDIF directive - end of conditional assembly."""
    
    def __init__(self):
        super().__init__(".endif", 0, 0)
    
    def process(self, args: List[str], symbol_table: Any, current_address: int) -> Tuple[int, bytes]:
        try:
            symbol_table.pop_condition()
            return 0, b''
        except IndexError:
            raise ValueError(".ENDIF without matching .IF")


class IncludeDirective(Directive):
    """.INCLUDE directive - include another source file."""
    
    def __init__(self):
        super().__init__(".include", 1, 1)
    
    def process(self, args: List[str], symbol_table: Any, current_address: int) -> Tuple[int, bytes]:
        filename = args[0].strip('"\'')
        try:
            with open(filename, 'r', encoding='utf-8') as f:
                # The actual inclusion is handled by the preprocessor
                # This is just a placeholder
                return 0, b''
        except IOError as e:
            raise ValueError(f"Could not include file '{filename}': {e}")


class MacroDirective(Directive):
    """
    .MACRO directive - define a macro with optional parameters.
    
    Syntax: .MACRO name [param1, param2, ...]
    """
    
    def __init__(self):
        super().__init__(".macro", 1, None)
        self.macro_name = ""
        self.parameters = []
        self.macro_body = []
        self.in_macro_definition = False
        self.local_labels = set()
    
    def process(self, args: List[str], symbol_table: Any, current_address: int) -> Tuple[int, bytes]:
        if not hasattr(symbol_table, 'macros'):
            symbol_table.macros = {}
        
        if not self.in_macro_definition:
            # Start of macro definition
            self.macro_name = args[0].upper()
            self.parameters = [p.strip() for p in args[1:]] if len(args) > 1 else []
            self.macro_body = []
            self.local_labels = set()
            self.in_macro_definition = True
            
            # Store the current state in the symbol table
            symbol_table.current_macro = {
                'name': self.macro_name,
                'parameters': self.parameters,
                'body': self.macro_body,
                'local_labels': self.local_labels,
                'start_line': getattr(symbol_table, 'line_number', 0)
            }
        else:
            # Inside macro definition, add to body
            line = ' '.join(args)
            self.macro_body.append(line)
            
            # Check for local label definitions (labels starting with a dot)
            if line.strip().endswith(':'):
                label = line.split(':')[0].strip()
                if label.startswith('.'):
                    self.local_labels.add(label)
        
        return 0, b''
    
    def expand(self, macro_name: str, args: List[str], symbol_table: Any) -> List[str]:
        """
        Expand a macro call with the given arguments.
        
        Args:
            macro_name: Name of the macro to expand
            args: List of arguments to pass to the macro
            symbol_table: The symbol table
            
        Returns:
            List of expanded source lines
        """
        if not hasattr(symbol_table, 'macros') or macro_name not in symbol_table.macros:
            raise ValueError(f"Undefined macro: {macro_name}")
            
        macro = symbol_table.macros[macro_name]
        param_count = len(macro['parameters'])
        
        if len(args) != param_count:
            raise ValueError(f"Macro {macro_name} expects {param_count} arguments, got {len(args)}")
        
        # Create parameter substitution mapping
        params = {}
        for i, param in enumerate(macro['parameters']):
            params[param] = args[i]
        
        # Process macro body with parameter substitution
        expanded_lines = []
        local_label_count = 0
        local_label_map = {}
        
        for line in macro['body']:
            # Skip empty lines and comments
            line = line.split(';')[0].strip()
            if not line:
                continue
                
            # Handle directives inside macro
            if line.startswith('.'):
                # Skip macro definition directives
                if line.lower().startswith(('.macro', '.endm')):
                    continue
                
                # Process other directives
                directive_name = line.split()[0].lower()
                directive = get_directive(directive_name)
                if directive:
                    # Process the directive with the current context
                    directive_args = line.split()[1:] if ' ' in line else []
                    try:
                        size, data = directive.process(directive_args, symbol_table, 0)
                        if data:
                            # If the directive produces data, add it to the output
                            expanded_lines.append(f".db {','.join(f'0x{b:02X}' for b in data)}")
                        continue
                    except Exception as e:
                        raise ValueError(f"Error in macro {macro_name}: {e}")
            
            # Handle local labels
            if ':' in line:
                label, rest = line.split(':', 1)
                label = label.strip()
                if label.startswith('.'):
                    # Generate a unique local label
                    unique_label = f"{macro_name}_local_{local_label_count}"
                    local_label_map[label] = unique_label
                    local_label_count += 1
                    line = f"{unique_label}:{rest}"
            
            # Substitute parameters
            for param, value in params.items():
                line = re.sub(r'\b' + re.escape(param) + r'\b', value, line)
            
            # Substitute local labels
            for old_label, new_label in local_label_map.items():
                line = line.replace(old_label, new_label)
            
            expanded_lines.append(line)
        
        return expanded_lines


class EndmDirective(Directive):
    """.ENDM directive - end of macro definition."""
    
    def __init__(self):
        super().__init__(".endm", 0, 0)
    
    def process(self, args: List[str], symbol_table: Any, current_address: int) -> Tuple[int, bytes]:
        if not hasattr(symbol_table, 'current_macro'):
            raise ValueError("No macro definition to end")
            
        # Save the macro definition
        macro = symbol_table.current_macro
        if not hasattr(symbol_table, 'macros'):
            symbol_table.macros = {}
            
        symbol_table.macros[macro['name']] = {
            'parameters': macro['parameters'],
            'body': macro['body'],
            'local_labels': macro['local_labels']
        }
        
        # Clear the current macro state
        delattr(symbol_table, 'current_macro')
        
        return 0, b''


class TitleDirective(Directive):
    """.TITLE directive - set program title."""
    
    def __init__(self):
        super().__init__(".title", 1, 1)
    
    def process(self, args: List[str], symbol_table: Any, current_address: int) -> Tuple[int, bytes]:
        # Title is used for listing output
        symbol_table.title = args[0].strip('"\'')
        return 0, b''


class PageDirective(Directive):
    """.PAGE directive - emit a page break in listing."""
    
    def __init__(self):
        super().__init__(".page", 0, 0)
    
    def process(self, args: List[str], symbol_table: Any, current_address: int) -> Tuple[int, bytes]:
        # Page break is handled by the listing generator
        return 0, b''


class ListDirective(Directive):
    """.LIST/.NOLIST directive - control listing output."""
    
    def __init__(self, enable: bool):
        super().__init__(".list" if enable else ".nolist", 0, 0)
        self.enable = enable
    
    def process(self, args: List[str], symbol_table: Any, current_address: int) -> Tuple[int, bytes]:
        symbol_table.listing_enabled = self.enable
        return 0, b''


class RadixDirective(Directive):
    """.RADIX directive - set default number base."""
    
    def __init__(self):
        super().__init__(".radix", 1, 1)
    
    def process(self, args: List[str], symbol_table: Any, current_address: int) -> Tuple[int, bytes]:
        radix = args[0].lower()
        if radix == 'h':
            symbol_table.default_radix = 16
        elif radix == 'd':
            symbol_table.default_radix = 10
        elif radix == 'o':
            symbol_table.default_radix = 8
        elif radix == 'b':
            symbol_table.default_radix = 2
        else:
            try:
                radix_val = int(radix)
                if radix_val in (2, 8, 10, 16):
                    symbol_table.default_radix = radix_val
                else:
                    raise ValueError("Radix must be 2, 8, 10, or 16")
            except ValueError:
                raise ValueError("Invalid radix. Use H, D, O, B, or 2, 8, 10, 16")
        return 0, b''


class EndDirective(Directive):
    """.END directive - end of assembly."""
    
    def __init__(self):
        super().__init__(".end", 0, 0)
    
    def process(self, args: List[str], symbol_table: Any, current_address: int) -> Tuple[int, bytes]:
        # Signal to stop assembly
        raise StopIteration("End of assembly")


# Map of directive names to their handlers
DIRECTIVES = {
    # Data definition
    '.org': OrgDirective(),
    '.db': DbDirective(),
    '.dw': DwDirective(),
    '.ds': DsDirective(),
    '.equ': EquDirective(),
    '.set': SetDirective(),
    
    # Conditional assembly
    '.if': IfDirective(),
    '.else': ElseDirective(),
    '.endif': EndifDirective(),
    
    # File inclusion
    '.include': IncludeDirective(),
    
    # Macros
    '.macro': MacroDirective(),
    '.endm': EndmDirective(),
    
    # Listing control
    '.title': TitleDirective(),
    '.page': PageDirective(),
    '.list': ListDirective(True),
    '.nolist': ListDirective(False),
    '.radix': RadixDirective(),
    
    # Program structure
    '.end': EndDirective(),
    
    # Aliases
    '.byte': DbDirective(),
    '.word': DwDirective(),
    '.blkb': DsDirective(),
    '.blkw': DsDirective(),
    '.def': EquDirective(),
}

def get_directive(name: str) -> Optional[Directive]:
    """Get a directive by name (case-insensitive)."""
    return DIRECTIVES.get(name.lower())
