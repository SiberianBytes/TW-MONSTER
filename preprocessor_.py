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
                        self._handle_equ(line, directive == '.set')
                        continue
                    elif directive in ('.org', '.db', '.dw', '.ds'):
                        # Pass through to assembler
                        pass
                    else:
                        raise PreprocessorError(f"Unknown preprocessor directive: {directive}")
                
                # Skip if we're in a false conditional block
                if self.if_stack and not all(self.if_stack):
                    continue
                
                # Handle macro expansion
                line = self._expand_macros(line)
                
                # Process string literals
                line = self._process_string_literals(line)
                
                # Add the processed line to the output
                output.append(line)
                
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
            # TODO: Evaluate expression
            result = False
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
        try:
            parts = line.split(None, 2)
            if len(parts) < 3:
                raise PreprocessorError("Syntax error in .equ/.set directive")
                
            name = parts[1]
            value = parts[2].split(';')[0].strip()  # Remove any trailing comments
            
            # Evaluate the expression
            try:
                # Simple constant evaluation
                if value.startswith('0x') or value.startswith('0X'):
                    int_value = int(value[2:], 16)
                elif value.startswith('0b') or value.startswith('0B'):
                    int_value = int(value[2:], 2)
                elif value.startswith('0'):
                    int_value = int(value, 8)
                else:
                    int_value = int(value)
                
                self.symbols.define(name, int_value, is_redefinable=is_set)
            except ValueError:
                # If it's not a simple integer, store as a string expression
                self.symbols.define(name, value, is_redefinable=is_set)
                
        except Exception as e:
            raise PreprocessorError(f"Error in .equ/.set directive: {e}")

    def _handle_macro_definition(self, lines: List[str]) -> None:
        """
        Handle macro definition.
        
        Args:
            lines: List of all lines in the file (for reading ahead)
        """
        if self.in_macro_definition:
            raise PreprocessorError("Nested macro definitions are not supported")
            
        # Get the macro definition line
        line = lines[self.current_line - 1]
        parts = line.strip().split()
        
        if len(parts) < 2:
            raise PreprocessorError("Macro name expected after .macro")
            
        macro_name = parts[1]
        params = []
        
        # Parse parameters if any
        if len(parts) > 2:
            # Join the rest of the line and split by commas
            param_str = ' '.join(parts[2:])
            params = [p.strip() for p in param_str.split(',') if p.strip()]
        
        # Collect macro body until .endm
        macro_body = []
        self.in_macro_definition = True
        
        while self.current_line < len(lines):
            line = lines[self.current_line]
            self.current_line += 1
            
            # Check for .endm
            if line.strip().lower() == '.endm':
                self.in_macro_definition = False
                break
                
            macro_body.append(line)
        else:
            # If we get here, we reached the end of the file without .endm
            raise PreprocessorError("Unterminated macro definition")
            macro_name = macro_parts[1]
            
            # Parse parameters
            params = []
            if len(macro_parts) > 2:
                # Join remaining parts and split by comma, handling spaces in quoted strings
                param_str = ' '.join(macro_parts[2:])
                try:
                    # Use shlex to handle quoted parameters with spaces
                    lexer = shlex.shlex(param_str, posix=True)
                    lexer.whitespace = ','
                    lexer.whitespace_split = True
                    params = [p.strip() for p in lexer if p.strip()]
                except ValueError as e:
                    raise PreprocessorError(f"Invalid macro parameters: {e}")
            
            # Collect macro body
            body = []
            in_macro = True
            start_line = self.current_line
            
            while self.current_line < len(lines):
                line = lines[self.current_line].rstrip()
                self.current_line += 1
                
                # Check for nested macro definitions
                if line.strip().lower().startswith('.macro'):
                    self.macro_nest_level += 1
                    body.append(line)
                elif line.strip().lower() == '.endm':
                    self.macro_nest_level -= 1
                    if self.macro_nest_level == 0:
                        in_macro = False
                        break
                    body.append(line)
                else:
                    body.append(line)
            
            if in_macro:
                raise PreprocessorError("Unterminated macro definition")
            
            # Store the macro
            self.macros[macro_name] = {
                'params': params,
                'body': body,
                'file': self.current_file,
                'line': start_line
            }
            
        except Exception as e:
            raise PreprocessorError(f"Error in macro definition: {e}")
        finally:
            self.in_macro_definition = False
            if self.macro_nest_level > 0:
                self.macro_nest_level = 0
        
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
                line = lines[self.current_line].strip()
                self.current_line += 1
                
                if line.lower().startswith('.endm'):
                    in_macro = False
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
            
        except Exception as e:
            raise PreprocessorError(f"Error in macro definition: {e}")
    
    def _expand_macros(self, line: str) -> str:
        """
        Expand macros in a line of code.
        
        Supports both simple and parameterized macros.
        """
        if not self.macros:
            return line
            
        # Skip if line is empty or a comment
        stripped_line = line.strip()
        if not stripped_line or stripped_line.startswith(';'):
            return line
            
        # Check for macro invocations (macro name at start of line or after whitespace)
        for macro_name, macro in self.macros.items():
            # Look for macro name as a whole word
            pattern = r'(^|\s)' + re.escape(macro_name) + r'\b'
            match = re.search(pattern, line)
            
            if match:
                # Handle simple macros (no parameters)
                if not macro['params']:
                    # Replace just the macro name with its body
                    line = re.sub(pattern, lambda m: m.group(1) + '\n'.join(macro['body']), line, 1)
                else:
                    # Handle parameterized macros
                    param_pattern = r'(^|\s)' + re.escape(macro_name) + r'\s*'
                    param_match = re.match(param_pattern + r'\(([^)]*)\)', line[match.start():])
                    
                    if param_match:
                        # Extract parameters
                        param_str = param_match.group(2)
                        params = []
                        
                        # Parse parameters, handling strings and nested parentheses
                        in_quotes = False
                        in_single_quotes = False
                        paren_level = 0
                        current_param = ''
                        
                        for c in param_str:
                            if c == '"' and not in_single_quotes:
                                in_quotes = not in_quotes
                                current_param += c
                            elif c == "'" and not in_quotes:
                                in_single_quotes = not in_single_quotes
                                current_param += c
                            elif c == '(' and not in_quotes and not in_single_quotes:
                                paren_level += 1
                                current_param += c
                            elif c == ')' and not in_quotes and not in_single_quotes and paren_level > 0:
                                paren_level -= 1
                                current_param += c
                            elif c == ',' and not in_quotes and not in_single_quotes and paren_level == 0:
                                params.append(current_param.strip())
                                current_param = ''
                            else:
                                current_param += c
                        
                        # Add the last parameter
                        if current_param.strip():
                            params.append(current_param.strip())
                        
                        # Check parameter count
                        if len(params) != len(macro['params']):
                            raise PreprocessorError(
                                f"Macro '{macro_name}' expects {len(macro['params'])} parameters, "
                                f"got {len(params)} at {self.current_file}:{self.current_line}"
                            )
                        
                        # Replace parameters in macro body
                        macro_body = '\n'.join(macro['body'])
                        for param_name, param_value in zip(macro['params'], params):
                            # Replace parameter with value, but only as whole words
                            macro_body = re.sub(
                                r'\\b' + re.escape(param_name) + r'\\b',
                                param_value,
                                macro_body
                            )
                        
                        # Replace the macro invocation with the expanded body
                        line = line[:match.start()] + macro_body + line[match.start() + len(param_match.group(0)):]
        
        return line
