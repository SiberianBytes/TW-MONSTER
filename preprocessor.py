"""
Preprocessor for the i8080 assembler.

Handles includes, macros, conditionals, and other preprocessor directives.
"""

import os
import re
import shlex
from typing import Dict, List, Optional, Tuple, Union, Set, Any, Match, Pattern
from pathlib import Path

from symbol_table import SymbolTable
from errors import error_collector
from utils import split_args

class PreprocessorError(Exception):
    """Exception raised for preprocessor errors."""
    pass

class Preprocessor:
    """
    Preprocessor for the i8080 assembler.
    
    Handles:
    - Includes
    - Macros
    - Conditionals (IF/ELSE/ENDIF)
    - Symbol definitions (EQU, SET, etc.)
    - Comments and line continuations
    """
    
    def __init__(self, include_paths: Optional[List[str]] = None):
        """
        Initialize the preprocessor.
        
        Args:
            include_paths: List of directories to search for included files
        """
        self.include_paths = include_paths or []
        self.symbols = SymbolTable()
        self.macros: Dict[str, Dict[str, Any]] = {}
        self.if_stack: List[bool] = []
        self.processed_files: Set[str] = set()
        self.line_directives: Dict[int, Tuple[str, int]] = {}
        self.current_file: str = ""
        self.current_line: int = 0
        self.macro_nest_level: int = 0
        self.in_macro_definition: bool = False
        self.current_macro: Optional[Dict[str, Any]] = None
        self.string_delimiter: str = '"'
        self.escaped_chars: Dict[str, str] = {
            'n': '\n',
            'r': '\r',
            't': '\t',
            '0': '\0',
            '"': '"',
            "'": "'",
            '\\': '\\'
        }
    
    def preprocess(self, filename: str) -> Tuple[List[str], Dict[int, Tuple[str, int]]]:
        """
        Preprocess a source file.
        
        Args:
            filename: Path to the source file
            
        Returns:
            Tuple of (processed_lines, line_directives)
        """
        self.current_file = os.path.abspath(filename)
        self.current_line = 0
        self.processed_files = set()
        self.line_directives = {}
        
        # Add the directory of the source file to the include path
        source_dir = os.path.dirname(self.current_file)
        if source_dir and source_dir not in self.include_paths:
            self.include_paths.insert(0, source_dir)
        
        return self._process_file(self.current_file)
    
    def _process_string_literal(self, s: str) -> str:
        """Process a string literal, handling escape sequences.
        
        Args:
            s: String literal to process (including quotes)
            
        Returns:
            Processed string with escape sequences replaced
        """
        result = []
        i = 0
        # Skip the opening quote
        if s and s[0] in '"\'':
            i = 1
            
        while i < len(s):
            if s[i] == '\\' and i + 1 < len(s):
                # Handle escape sequence
                esc_char = s[i+1]
                if esc_char in self.escaped_chars:
                    result.append(self.escaped_chars[esc_char])
                else:
                    # Unknown escape sequence, treat as literal
                    result.append(esc_char)
                i += 2
            elif s[i] in '"\'' and s[i] == s[0]:
                # Closing quote, skip it
                i += 1
                break
            else:
                result.append(s[i])
                i += 1
                
        return ''.join(result)

    def _process_string_literals(self, line: str) -> str:
        """Process all string literals in a line.
        
        Args:
            line: Input line to process
            
        Returns:
            Line with string literals processed
        """
        if '"' not in line and "'" not in line:
            return line
            
        result = []
        i = 0
        n = len(line)
        
        while i < n:
            if line[i] in '"\'':
                # Found start of string
                start_quote = line[i]
                start_pos = i
                i += 1
                
                # Find the end of the string
                while i < n:
                    if line[i] == '\\' and i + 1 < n:
                        # Skip escaped characters
                        i += 2
                    elif line[i] == start_quote:
                        # Found end of string
                        i += 1
                        break
                    else:
                        i += 1
                
                # Extract and process the string literal
                string_literal = line[start_pos:i]
                processed = self._process_string_literal(string_literal)
                result.append(f'"{processed}"')
            else:
                # Not in a string, just copy the character
                result.append(line[i])
                i += 1
        
        return ''.join(result)

    def _process_file(self, filename: str) -> Tuple[List[str], Dict[int, Tuple[str, int]]]:
        """
        Process a single file.
        
        Args:
            filename: Path to the file to process
            
        Returns:
            Tuple of (processed_lines, line_directives)
        """
        if filename in self.processed_files:
            return [], {}
        
        self.processed_files.add(filename)
        self.current_file = os.path.abspath(filename)
        
        try:
            with open(filename, 'r', encoding='utf-8') as f:
                lines = f.readlines()
        except IOError as e:
            error_msg = f"Could not open file '{filename}': {e}"
            error_collector.add_error(
                error_msg,
                file_name=self.current_file,
                line_number=self.current_line
            )
            raise PreprocessorError(error_msg)
        
        output = []
        self.current_line = 0
        
        while self.current_line < len(lines):
            line = lines[self.current_line]
            self.current_line += 1
            
            # Track original file and line number
            output_line_num = len(output)
            self.line_directives[output_line_num] = (self.current_file, self.current_line)
            
            try:
                # Handle line continuation
                while line.rstrip().endswith('\\'):
                    if self.current_line >= len(lines):
                        break
                    # Remove the backslash and append the next line
                    line = line.rstrip('\\\n\r') + ' ' + lines[self.current_line].lstrip()
                    self.current_line += 1
                
                # Remove comments (everything after ';')
                line = line.split(';', 1)[0]
                
                # Skip empty lines
                if not line.strip():
                    output.append('\n')
                    continue
                
                # Handle preprocessor directives
                if line.lstrip().startswith('.'):
                    directive = line.strip().split()[0].lower()
                    
                    if directive == '.include':
                        include_file = self._parse_include(line)
                        include_path = self._find_include_file(include_file)
                        if include_path:
                            included_lines, _ = self._process_file(include_path)
                            output.extend(included_lines)
                        else:
                            raise PreprocessorError(
                                f"Could not find include file '{include_file}'"
                            )
                        continue
                    elif directive in ('.if', '.ifdef', '.ifndef'):
                        self._handle_if(directive, line)
                        continue
                    elif directive == '.else':
                        self._handle_else()
                        continue
                    elif directive in ('.endif', '.end'):
                        self._handle_endif()
                        continue
                    elif directive == '.define':
                        self._handle_define(line)
                        continue
                    elif directive == '.undef':
                        self._handle_undef(line)
                        continue
                    elif directive == '.macro':
                        self._handle_macro_definition(lines)
                        continue
                    elif directive == '.endm':
                        # Should be handled by _handle_macro_definition
                        continue
                    elif directive in ('.equ', '.set'):
                        pass
                    elif directive in ('.org', '.db', '.dw', '.ds', '.title', '.list', '.nolist',
                                       '.page', '.radix', '.end'):
                        # Pass through to assembler
                        if self.if_stack and not all(self.if_stack):
                            continue
                        output.append(line if line.endswith('\n') else line + '\n')
                        continue
                    else:
                        raise PreprocessorError(f"Unknown preprocessor directive: {directive}")
                
                # Skip if we're in a false conditional block
                if self.if_stack and not all(self.if_stack):
                    continue
                
                # Handle macro expansion (result may contain multiple lines)
                expanded_text = self._expand_macros(line)
                
                # Split the expanded text into separate logical lines so that
                # the assembler receives them one by one.
                for exp_line in expanded_text.splitlines():
                    # Skip completely empty lines that may appear after expansion
                    if not exp_line.strip():
                        continue
                    
                    # Process string literals inside the expanded line
                    exp_line = self._process_string_literals(exp_line)
                    
                    # Ensure the line we store keeps the newline terminator that
                    # was removed by splitlines(). This keeps behaviour identical
                    # to reading lines from the original file.
                    if not exp_line.endswith('\n'):
                        exp_line += '\n'
                    
                    output.append(exp_line)
                
            except PreprocessorError as e:
                error_collector.add_error(
                    str(e),
                    file_name=self.current_file,
                    line_number=self.current_line,
                    line_content=line.strip()
                )
                # Continue processing to find more errors
                continue
        
        return output, self.line_directives

    def _parse_include(self, line: str) -> str:
        """
        Parse an include directive and return the filename.
        
        Supports both quoted and unquoted filenames.
        Handles spaces in paths when properly quoted.
        """
        try:
            # Use shlex to properly handle quoted paths with spaces
            parts = shlex.split(line.strip())
            if len(parts) < 2:
                raise PreprocessorError("Missing filename in .include directive")
            
            filename = parts[1]
            # Remove any remaining quotes (shlex should handle this, but just in case)
            return filename.strip('\'\"')
        except ValueError as e:
            raise PreprocessorError(f"Invalid .include syntax: {e}")

    def _find_include_file(self, filename: str) -> Optional[str]:
        """Search for an include file in the include paths."""
        # Try as absolute path first
        if os.path.isabs(filename) and os.path.isfile(filename):
            return filename
        
        # Try relative to current file's directory
        current_dir = os.path.dirname(self.current_file)
        test_path = os.path.join(current_dir, filename)
        if os.path.isfile(test_path):
            return test_path
        
        # Try include paths
        for include_path in self.include_paths:
            test_path = os.path.join(include_path, filename)
            if os.path.isfile(test_path):
                return test_path
        
        return None
    
    def _handle_if(self, directive: str, line: str) -> None:
        """Handle .if, .ifdef, .ifndef directives."""
        condition = line.strip().split(maxsplit=1)
        if len(condition) < 2:
            raise PreprocessorError(f"Missing condition in {directive} directive")
        
        condition = condition[1].split(';')[0].strip()  # Remove comments
        
        if directive == '.if':
            result = bool(self.symbols.evaluate_expression(condition))
        elif directive == '.ifdef':
            result = condition in self.symbols.symbols
        elif directive == '.ifndef':
            result = condition not in self.symbols.symbols
        else:
            raise PreprocessorError(f"Unexpected directive: {directive}")
        
        self.if_stack.append(result)
    
    def _handle_else(self) -> None:
        """Handle .else directive."""
        if not self.if_stack:
            raise PreprocessorError(".else without matching .if")
        
        # Invert the last condition
        self.if_stack[-1] = not self.if_stack[-1]
    
    def _handle_endif(self) -> None:
        """Handle .endif directive."""
        if not self.if_stack:
            raise PreprocessorError(".endif without matching .if")
        
        self.if_stack.pop()
    
    def _handle_define(self, line: str) -> None:
        """Handle .define directive."""
        parts = line.strip().split(maxsplit=2)
        if len(parts) < 2:
            raise PreprocessorError("Missing symbol name in .define directive")
        
        symbol = parts[1]
        value = parts[2] if len(parts) > 2 else '1'
        
        # TODO: Handle more complex expressions
        self.symbols.define_label(symbol, value)
    
    def _handle_undef(self, line: str) -> None:
        """Handle .undef directive."""
        symbol = line.strip().split(maxsplit=1)
        if len(symbol) < 2:
            raise PreprocessorError("Missing symbol name in .undef directive")
        
        symbol = symbol[1].split(';')[0].strip()  # Remove comments
        
        if symbol in self.symbols.symbols:
            del self.symbols.symbols[symbol]
    
    def _handle_equ(self, line: str, is_set: bool = False) -> None:
        """Handle .equ and .set directives."""
        parts = line.strip().split(maxsplit=2)
        if len(parts) < 3:
            raise PreprocessorError(f"Invalid {'.set' if is_set else '.equ'} directive")
        
        symbol = parts[1]
        value = parts[2].split(';')[0].strip()  # Remove comments
        
        # TODO: Evaluate expression
        try:
            value = int(value, 0)  # Auto-detect base
        except ValueError:
            # Could be a symbol or expression, will be resolved later
            pass
        
        self.symbols.define_label(symbol, value, is_equ=True, is_set=is_set)
    
    def _handle_macro_definition(self, lines: List[str]) -> None:
        """
        Handle macro definition.
        
        Syntax: .macro name [param1[, param2[, ...]]]
        """
        if self.in_macro_definition:
            self.macro_nest_level += 1
            return
            
        self.in_macro_definition = True
        saved_line = self.current_line
        
        try:
            # Get the macro header line
            macro_line = lines[self.current_line - 1].strip()
            macro_parts = macro_line.split()
            
            if len(macro_parts) < 2:
                raise PreprocessorError("Missing macro name in .macro directive")
            
            macro_name = macro_parts[1]
            params = []
            
            # Parse parameters if any
            if len(macro_parts) > 2:
                params = [p.strip() for p in ' '.join(macro_parts[2:]).split(',')]
            
            # Collect macro body
            body = []
            in_macro = True
            
            while self.current_line < len(lines) and in_macro:
                line = lines[self.current_line]
                self.current_line += 1
                
                # Check for nested macro definitions
                line_stripped = line.strip()
                if line_stripped.lower().startswith('.macro'):
                    self.macro_nest_level += 1
                    body.append(line)
                elif line_stripped.lower() == '.endm':
                    if self.macro_nest_level > 0:
                        self.macro_nest_level -= 1
                        if self.macro_nest_level == 0:
                            in_macro = False
                            break
                        body.append(line)
                    else:
                        in_macro = False
                        break
                else:
                    body.append(line)
            
            if in_macro:
                raise PreprocessorError("Unterminated macro definition")
            
            # Store the macro
            self.macros[macro_name] = {
                'params': params,
                'body': body,
                'file': self.current_file,
                'line': saved_line
            }
            
            # Debug output


            
        except Exception as e:
            raise PreprocessorError(f"Error in macro definition: {e}")
        finally:
            self.in_macro_definition = False
            if self.macro_nest_level > 0:
                self.macro_nest_level = 0

    def _expand_macros(self, line: str) -> str:
        """Expand macros (simple and parameterised) in a single source line.
        If a macro expands to multiple lines, they are inserted using literal
        new-line characters so that the caller will later split the output
        correctly.  The method recurses until no more macro invocations remain
        in the resulting text.
        """
        # Fast-path – nothing to do.
        if not self.macros:
            return line

        stripped = line.strip()
        if not stripped or stripped.startswith(';'):
            return line

        for name, macro in self.macros.items():
            # Whole-word match of macro name (preserves leading whitespace)
            pattern = r'(^|\s)' + re.escape(name) + r'(?=\s|$)'
            match = re.search(pattern, line)
            if not match:
                continue

            # ---------------- Simple (no-parameter) macro ----------------
            if not macro['params']:
                expanded = re.sub(
                    pattern,
                    lambda m: m.group(1) + '\n'.join(macro['body']),
                    line,
                    1,
                )
                return self._expand_macros(expanded)

            # -------------- Parameterised macro -------------------------
            remainder = line[match.end():].lstrip()

            # Аргументы в скобках: MACRO (a, b)
            if remainder.startswith('('):
                args, end_pos = self._parse_macro_paren_args(line, match, remainder)
            else:
                # Аргументы через пробел/запятую: MACRO arg1, arg2
                args = split_args(remainder)
                end_pos = match.end() + len(remainder)

            if len(args) != len(macro['params']):
                raise PreprocessorError(
                    f"Macro '{name}' expects {len(macro['params'])} parameters, got {len(args)}")

            expanded_lines: list[str] = []
            for body_line in macro['body']:
                substituted = body_line
                for param, arg in zip(macro['params'], args):
                    substituted = re.sub(r'\b' + re.escape(param) + r'\b', arg, substituted)
                expanded_lines.append(substituted)

            body_text = '\n'.join(expanded_lines)
            new_line = line[:match.start()] + match.group(1) + body_text + line[end_pos:]
            return self._expand_macros(new_line)

        return line

    def _parse_macro_paren_args(self, line: str, match, remainder: str) -> tuple:
        """Извлекает аргументы макроса из скобочной формы MACRO(a, b)."""
        depth = 0
        idx = 0
        in_quote = None
        while idx < len(remainder):
            ch = remainder[idx]
            if in_quote:
                if ch == '\\' and idx + 1 < len(remainder):
                    idx += 2
                    continue
                elif ch == in_quote:
                    in_quote = None
            else:
                if ch in ('\"', "'"):
                    in_quote = ch
                elif ch == '(':
                    depth += 1
                elif ch == ')':
                    if depth == 0:
                        break
                    depth -= 1
            idx += 1

        if idx >= len(remainder) or remainder[idx] != ')':
            raise PreprocessorError(f"Unbalanced parentheses in macro call")

        args_string = remainder[1:idx]
        args = []
        buf = []
        depth = 0
        in_quote = None
        i = 0
        while i < len(args_string):
            ch = args_string[i]
            if in_quote:
                if ch == '\\' and i + 1 < len(args_string):
                    buf.append(ch)
                    buf.append(args_string[i + 1])
                    i += 2
                    continue
                elif ch == in_quote:
                    in_quote = None
                buf.append(ch)
            else:
                if ch in ('\"', "'"):
                    in_quote = ch
                    buf.append(ch)
                elif ch == '(':
                    depth += 1
                    buf.append(ch)
                elif ch == ')':
                    depth -= 1
                    buf.append(ch)
                elif ch == ',' and depth == 0:
                    args.append(''.join(buf).strip())
                    buf = []
                else:
                    buf.append(ch)
            i += 1
        if buf:
            args.append(''.join(buf).strip())

        end_pos = match.end() + idx + 1
        return args, end_pos