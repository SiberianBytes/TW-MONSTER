; Тест логических команд
    .ORG 300h

    MVI A, 0F0h
    MVI B, 0FFh
    
    ; Логические операции
    ANA B
    ORA B
    XRA B
    CMA
    RLC
    RRC
    RAL
    RAR
    
    ; Проверка битов
    BIT_LOOP:
        RAR
        JC BIT_SET
        JMP BIT_LOOP
    BIT_SET:
        HLT