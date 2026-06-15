"""
i8080 opcode definitions and helper functions.
"""
import sys
from dataclasses import dataclass
from typing import Dict, List, Optional, Tuple, Union

@dataclass
class Opcode:
    mnemonic: str
    opcode: int
    size: int
    cycles: Tuple[int, int]  # (min_cycles, max_cycles)
    operands: List[Tuple[str, int]]  # (type, size)
    flags: str = ''  # Affected flags (Z, S, P, CY, AC)

# i8080 opcode definitions
OPCODES = {
    # Input/Output
    'IN': [
        Opcode('IN', 0xDB, 2, (10, 10), [('d8', 1)]),  # IN d8
    ],
    'OUT': [
        Opcode('OUT', 0xD3, 2, (10, 10), [('d8', 1)]),  # OUT d8
    ],
    # 8-bit Load/Move/Transfer
    'MOV': [
        Opcode('MOV', 0x40, 1, (5, 5), [('r', 1), ('r', 1)]),  # MOV r1, r2
    ],
    'MVI': [
        Opcode('MVI', 0x06, 2, (7, 7), [('r', 1), ('d8', 1)]),  # MVI r, d8
    ],
    'LXI': [
        Opcode('LXI', 0x01, 3, (10, 10), [('rp', 1), ('d16', 2)]),  # LXI rp, d16
    ],
    'LDA': [
        Opcode('LDA', 0x3A, 3, (13, 13), [('a16', 2)]),  # LDA a16
    ],
    'LDAX': [
        Opcode('LDAX', 0x0A, 1, (7, 7), [('rp', 1)]),  # LDAX rp
    ],
    'STA': [
        Opcode('STA', 0x32, 3, (13, 13), [('a16', 2)]),  # STA a16
    ],
    'STAX': [
        Opcode('STAX', 0x02, 1, (7, 7), [('rp', 1)]),  # STAX rp
    ],
    'LHLD': [
        Opcode('LHLD', 0x2A, 3, (16, 16), [('a16', 2)]),  # LHLD a16
    ],
    'SHLD': [
        Opcode('SHLD', 0x22, 3, (16, 16), [('a16', 2)]),  # SHLD a16
    ],
    'XCHG': [
        Opcode('XCHG', 0xEB, 1, (4, 4), []),  # XCHG
    ],
    'XTHL': [
        Opcode('XTHL', 0xE3, 1, (18, 18), []),  # XTHL
    ],
    'SPHL': [
        Opcode('SPHL', 0xF9, 1, (6, 6), []),  # SPHL
    ],
    'PCHL': [
        Opcode('PCHL', 0xE9, 1, (6, 6), []),  # PCHL
    ],
    'PUSH': [
        Opcode('PUSH', 0xC5, 1, (11, 11), [('rp', 1)]),  # PUSH rp
    ],
    'POP': [
        Opcode('POP', 0xC1, 1, (10, 10), [('rp', 1)]),  # POP rp
    ],
    
    # 8-bit Arithmetic/Logical
    'ADD': [
        Opcode('ADD', 0x80, 1, (4, 4), [('r', 1)], 'Z,S,P,CY,AC'),  # ADD r
    ],
    'ADC': [
        Opcode('ADC', 0x88, 1, (4, 4), [('r', 1)], 'Z,S,P,CY,AC'),  # ADC r
    ],
    'SUB': [
        Opcode('SUB', 0x90, 1, (4, 4), [('r', 1)], 'Z,S,P,CY,AC'),  # SUB r
    ],
    'SBB': [
        Opcode('SBB', 0x98, 1, (4, 4), [('r', 1)], 'Z,S,P,CY,AC'),  # SBB r
    ],
    'ANA': [
        Opcode('ANA', 0xA0, 1, (4, 4), [('r', 1)], 'Z,S,P,CY,AC'),  # ANA r
    ],
    'XRA': [
        Opcode('XRA', 0xA8, 1, (4, 4), [('r', 1)], 'Z,S,P,CY,AC'),  # XRA r
    ],
    'ORA': [
        Opcode('ORA', 0xB0, 1, (4, 4), [('r', 1)], 'Z,S,P,CY,AC'),  # ORA r
    ],
    'CMP': [
        Opcode('CMP', 0xB8, 1, (4, 4), [('r', 1)], 'Z,S,P,CY,AC'),  # CMP r
    ],
    
    # 8-bit Immediate Arithmetic/Logical
    'ADI': [
        Opcode('ADI', 0xC6, 2, (7, 7), [('d8', 1)], 'Z,S,P,CY,AC'),  # ADI d8
    ],
    'ACI': [
        Opcode('ACI', 0xCE, 2, (7, 7), [('d8', 1)], 'Z,S,P,CY,AC'),  # ACI d8
    ],
    'SUI': [
        Opcode('SUI', 0xD6, 2, (7, 7), [('d8', 1)], 'Z,S,P,CY,AC'),  # SUI d8
    ],
    'SBI': [
        Opcode('SBI', 0xDE, 2, (7, 7), [('d8', 1)], 'Z,S,P,CY,AC'),  # SBI d8
    ],
    'ANI': [
        Opcode('ANI', 0xE6, 2, (7, 7), [('d8', 1)], 'Z,S,P,CY,AC'),  # ANI d8
    ],
    'XRI': [
        Opcode('XRI', 0xEE, 2, (7, 7), [('d8', 1)], 'Z,S,P,CY,AC'),  # XRI d8
    ],
    'ORI': [
        Opcode('ORI', 0xF6, 2, (7, 7), [('d8', 1)], 'Z,S,P,CY,AC'),  # ORI d8
    ],
    'CPI': [
        Opcode('CPI', 0xFE, 2, (7, 7), [('d8', 1)], 'Z,S,P,CY,AC'),  # CPI d8
    ],
    
    # 16-bit Arithmetic
    'DAD': [
        Opcode('DAD', 0x09, 1, (10, 10), [('rp', 1)], 'CY'),  # DAD rp
    ],
    'INX': [
        Opcode('INX', 0x03, 1, (5, 5), [('rp', 1)]),  # INX rp
    ],
    'DCX': [
        Opcode('DCX', 0x0B, 1, (5, 5), [('rp', 1)]),  # DCX rp
    ],
    'INR': [
        Opcode('INR', 0x04, 1, (5, 10), [('r', 1)], 'Z,S,P,AC'),  # INR r
    ],
    'DCR': [
        Opcode('DCR', 0x05, 1, (5, 10), [('r', 1)], 'Z,S,P,AC'),  # DCR r
    ],
    
    # Rotate and Shift
    'RLC': [
        Opcode('RLC', 0x07, 1, (4, 4), [], 'CY'),  # RLC
    ],
    'RRC': [
        Opcode('RRC', 0x0F, 1, (4, 4), [], 'CY'),  # RRC
    ],
    'RAL': [
        Opcode('RAL', 0x17, 1, (4, 4), [], 'CY'),  # RAL
    ],
    'RAR': [
        Opcode('RAR', 0x1F, 1, (4, 4), [], 'CY'),  # RAR
    ],
    
    # Control
    'NOP': [
        Opcode('NOP', 0x00, 1, (4, 4), []),  # NOP
    ],
    'HLT': [
        Opcode('HLT', 0x76, 1, (7, 7), []),  # HLT
    ],
    'DI': [
        Opcode('DI', 0xF3, 1, (4, 4), []),  # DI
    ],
    'EI': [
        Opcode('EI', 0xFB, 1, (4, 4), []),  # EI
    ],
    'CMA': [
        Opcode('CMA', 0x2F, 1, (4, 4), []),  # CMA
    ],
    'STC': [
        Opcode('STC', 0x37, 1, (4, 4), [], 'CY'),  # STC
    ],
    'CMC': [
        Opcode('CMC', 0x3F, 1, (4, 4), [], 'CY'),  # CMC
    ],
    'DAA': [
        Opcode('DAA', 0x27, 1, (4, 4), [], 'Z,S,P,CY,AC'),  # DAA
    ],
    
    # I/O
    # IN/OUT определены в начале файла с правильным типом 'n'
    
    # Jump
    'JMP': [
        Opcode('JMP', 0xC3, 3, (10, 10), [('a16', 2)]),  # JMP a16
    ],
    'JC': [
        Opcode('JC', 0xDA, 3, (10, 10), [('a16', 2)]),  # JC a16
    ],
    'JNC': [
        Opcode('JNC', 0xD2, 3, (10, 10), [('a16', 2)]),  # JNC a16
    ],
    'JZ': [
        Opcode('JZ', 0xCA, 3, (10, 10), [('a16', 2)]),  # JZ a16
    ],
    'JNZ': [
        Opcode('JNZ', 0xC2, 3, (10, 10), [('a16', 2)]),  # JNZ a16
    ],
    'JM': [
        Opcode('JM', 0xFA, 3, (10, 10), [('a16', 2)]),  # JM a16
    ],
    'JP': [
        Opcode('JP', 0xF2, 3, (10, 10), [('a16', 2)]),  # JP a16
    ],
    'JPE': [
        Opcode('JPE', 0xEA, 3, (10, 10), [('a16', 2)]),  # JPE a16
    ],
    'JPO': [
        Opcode('JPO', 0xE2, 3, (10, 10), [('a16', 2)]),  # JPO a16
    ],
    
    # Call
    'CALL': [
        Opcode('CALL', 0xCD, 3, (17, 17), [('a16', 2)]),  # CALL a16
    ],
    'CC': [
        Opcode('CC', 0xDC, 3, (11, 17), [('a16', 2)]),  # CC a16
    ],
    'CNC': [
        Opcode('CNC', 0xD4, 3, (11, 17), [('a16', 2)]),  # CNC a16
    ],
    'CZ': [
        Opcode('CZ', 0xCC, 3, (11, 17), [('a16', 2)]),  # CZ a16
    ],
    'CNZ': [
        Opcode('CNZ', 0xC4, 3, (11, 17), [('a16', 2)]),  # CNZ a16
    ],
    'CM': [
        Opcode('CM', 0xFC, 3, (11, 17), [('a16', 2)]),  # CM a16
    ],
    'CP': [
        Opcode('CP', 0xF4, 3, (11, 17), [('a16', 2)]),  # CP a16
    ],
    'CPE': [
        Opcode('CPE', 0xEC, 3, (11, 17), [('a16', 2)]),  # CPE a16
    ],
    'CPO': [
        Opcode('CPO', 0xE4, 3, (11, 17), [('a16', 2)]),  # CPO a16
    ],
    
    # Return
    'RET': [
        Opcode('RET', 0xC9, 1, (10, 10), []),  # RET
    ],
    'RC': [
        Opcode('RC', 0xD8, 1, (5, 11), []),  # RC
    ],
    'RNC': [
        Opcode('RNC', 0xD0, 1, (5, 11), []),  # RNC
    ],
    'RZ': [
        Opcode('RZ', 0xC8, 1, (5, 11), []),  # RZ
    ],
    'RNZ': [
        Opcode('RNZ', 0xC0, 1, (5, 11), []),  # RNZ
    ],
    'RM': [
        Opcode('RM', 0xF8, 1, (5, 11), []),  # RM
    ],
    'RP': [
        Opcode('RP', 0xF0, 1, (5, 11), []),  # RP
    ],
    'RPE': [
        Opcode('RPE', 0xE8, 1, (5, 11), []),  # RPE
    ],
    'RPO': [
        Opcode('RPO', 0xE0, 1, (5, 11), []),  # RPO
    ],
    
    # Restart
    'RST': [
        Opcode('RST', 0xC7, 1, (11, 11), [('n', 1)]),  # RST n
    ],
}

# Register encodings
REGISTERS = {
    'B': 0, 'C': 1, 'D': 2, 'E': 3, 'H': 4, 'L': 5, 'M': 6, 'A': 7,
    'b': 0, 'c': 1, 'd': 2, 'e': 3, 'h': 4, 'l': 5, 'm': 6, 'a': 7
}

# Register pair encodings (BC=0, DE=1, HL=2, SP=3, PSW=3)
REGISTER_PAIRS = {
    'B': 0, 'D': 1, 'H': 2, 'SP': 3, 'PSW': 3,
    'b': 0, 'd': 1, 'h': 2, 'sp': 3, 'psw': 3
}

# Special register pairs for LDAX/STAX
INDIRECT_PAIRS = {
    'B': 0, 'D': 1, 'b': 0, 'd': 1
}

def get_opcode(mnemonic: str, operands: list = None) -> Optional[Opcode]:
    """
    Find an opcode by mnemonic and optional operands.
    
    Handles special cases for instructions like LDAX, STAX, RST, etc.
    
    Args:
        mnemonic: Instruction mnemonic (e.g., 'MOV', 'ADD')
        operands: List of operand strings (e.g., ['A', 'B'] for 'MOV A,B')
        
    Returns:
        Opcode: The matching opcode definition, or None if not found
    """
    mnemonic = mnemonic.upper()

    
    if mnemonic not in OPCODES:

        return None
    
    opcode_variants = OPCODES[mnemonic]
    
    # If no operands specified, return the first variant
    if not operands:
        return opcode_variants[0]
    
    # MOV M,M is an alias for HLT
    if mnemonic == 'MOV' and len(operands) == 2:
        if operands[0].upper() == 'M' and operands[1].upper() == 'M':
            return Opcode('HLT', 0x76, 1, (7, 7), [])

    # Special handling for LDAX/STAX with register pairs
    if mnemonic in ('LDAX', 'STAX') and operands and len(operands) == 1:
        reg = operands[0].upper()
        if reg in ('B', 'D', 'BC', 'DE'):
            # LDAX/STAX B/D
            opcode = 0x02 if mnemonic == 'STAX' else 0x0A
            pair_enc = INDIRECT_PAIRS[reg.upper()]
            return Opcode(mnemonic, opcode | (pair_enc << 4), 1, (7, 7), [('rp', 1)])
    
    # Special handling for LXI instruction with register pairs
    if mnemonic == 'LXI' and operands and len(operands) == 2:
        rp = operands[0].upper()
        if rp in REGISTER_PAIRS:
            # LXI rp, d16
            rp_code = REGISTER_PAIRS[rp]
            return Opcode('LXI', 0x01 | (rp_code << 4), 3, (10, 10), [('rp', 1), ('d16', 2)])
    
    # Special handling for RST instruction
    if mnemonic == 'RST' and operands and len(operands) == 1:
        try:
            val = int(operands[0])
            if 0 <= val <= 7:
                return Opcode('RST', 0xC7 | (val << 3), 1, (11, 11), [('n', 1)])
        except ValueError:
            pass
    

    
    # Try to find best match based on operand types
    for op in opcode_variants:
        if len(op.operands) != len(operands):
            continue
                
        match = True
        for (op_type, _), operand in zip(op.operands, operands):

            if not _operand_matches_type(operand, op_type):
                match = False
                break
                    
        if match:

            return op
    
    return None


def _operand_matches_type(operand: str, op_type: str) -> bool:
    """
    Check if an operand matches the expected type.
    
    Args:
        operand: The operand string to check
        op_type: The expected operand type ('r', 'rp', 'd8', 'd16', 'a16', 'p8', 'n')
        
    Returns:
        bool: True if the operand matches the type, False otherwise
    """
    if not operand:
        return False
        
    operand = operand.upper()
    
    if op_type == 'r':
        return operand in REGISTERS
    elif op_type == 'rp':
        return operand in REGISTER_PAIRS
    elif op_type in ('d8', 'd16', 'a16'):
        # Check if it's a valid number (decimal, hex with 0x or h suffix, binary, octal)
        try:
            # Handle hex with h suffix (e.g., 0FFFFh)
            if operand.upper().endswith('H'):
                # Remove the h suffix and convert to int with base 16
                num = int(operand[:-1], 16)
            else:
                # Try to convert to int (handles decimal, 0x, 0b, 0 prefixes)
                num = int(operand, 0)
                
            # Check range based on type
            if op_type == 'd8' and not (0 <= num <= 0xFF):
                return False
            elif op_type in ('d16', 'a16') and not (0 <= num <= 0xFFFF):
                return False
                
            return True
        except (ValueError, TypeError):
            # Not a valid number, could be a label or expression
            # For now, assume it's a valid expression that will be evaluated later
            return True
    elif op_type == 'n':
        # For RST instruction (0-7)
        try:
            # Handle hex with h suffix (e.g., 0FFh)
            if operand.upper().endswith('H'):
                # Remove the h suffix and convert to int with base 16
                num = int(operand[:-1], 16)
            else:
                # Try to convert to int (handles decimal, 0x, 0b, 0 prefixes)
                num = int(operand, 0)
                
            # Check range for RST (0-7)
            return 0 <= num <= 7
        except (ValueError, TypeError):
            # Not a valid number, could be a label or expression
            return True
    
    return False

def get_register_encoding(reg: str) -> int:
    """
    Get the binary encoding for a register.
    
    Args:
        reg: Register name (A, B, C, D, E, H, L, M)
        
    Returns:
        int: 3-bit register encoding (0-7)
    """
    return REGISTERS.get(reg.upper(), 0)

def get_register_pair_encoding(rp: str) -> int:
    """
    Get the binary encoding for a register pair.
    
    Args:
        rp: Register pair name (B=BC, D=DE, H=HL, SP=SP/PSW)
        
    Returns:
        int: 2-bit register pair encoding (0-3)
    """
    rp_upper = rp.upper()
    if rp_upper in REGISTER_PAIRS:
        return REGISTER_PAIRS[rp_upper]
    return 0  # Default to BC if invalid

# Debug: Print all opcodes when this module is imported
if __name__ != "__main__":
    pass
