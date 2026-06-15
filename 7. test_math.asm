; Тест математических вычислений
    .ORG 700h

    ; Вычисление факториала
    MVI C, 5
    CALL FACT
    MOV B, A
    HLT

; Подпрограмма вычисления факториала
; Вход: C - число
; Выход: A = факториал
FACT:
    MVI A, 1
    MOV B, C
    DCR B
FACT_LOOP:
    INR B
    DCR B
    JZ FACT_DONE
    MOV D, A
FACT_MUL:
    ADD D
    DCR B
    JNZ FACT_MUL
    DCR C
    JMP FACT_LOOP
FACT_DONE:
    RET