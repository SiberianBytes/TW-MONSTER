; Тест арифметических команд
    .ORG 200h

    ; Инициализация
    LXI H, 1000h
    LXI D, 2000h
    MVI C, 10

LOOP:
    ; Сложение
    LDAX D
    ADD M
    DAA
    STAX D
    
    ; Инкремент/декремент
    INX H
    INX D
    DCR C
    JNZ LOOP
    
    ; Умножение через сложение
    MVI A, 5
    MVI B, 4
    MVI C, 0
MUL_LOOP:
    ADD C
    DCR B
    JNZ MUL_LOOP
    MOV C, A
    HLT