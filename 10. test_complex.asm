; Комплексный тест
    .TITLE "Complex Test"
    .ORG 1000h

; Макросы
.MACRO PUSH_ALL
    PUSH B
    PUSH D
    PUSH H
    PUSH PSW
.ENDM

.MACRO POP_ALL
    POP PSW
    POP H
    POP D
    POP B
.ENDM

; Основная программа
START:
    LXI SP, 0FFFFh
    CALL INIT
    CALL PROCESS_DATA
    HLT

; Инициализация
INIT:
    MVI A, 0FFh
    OUT 01h
    RET

; Обработка данных
PROCESS_DATA:
    PUSH_ALL
    LXI H, DATA
    LXI D, RESULT
    MVI B, 10
PROCESS_LOOP:
    MOV A, M
    CALL PROCESS_BYTE
    STAX D
    INX H
    INX D
    DCR B
    JNZ PROCESS_LOOP
    POP_ALL
    RET

; Обработка байта
PROCESS_BYTE:
    CPI 'A'
    JC NOT_LETTER
    CPI 'Z'+1
    JNC NOT_UPPER
    ADI 32       ; В нижний регистр
    RET
NOT_UPPER:
    CPI 'a'
    JC NOT_LETTER
    CPI 'z'+1
    JNC NOT_LETTER
    SUI 32       ; В верхний регистр
    RET
NOT_LETTER:
    MVI A, '.'
    RET

; Данные
DATA:       .DB "Hello, 8080!", 0
RESULT:     .DS 20

    .END