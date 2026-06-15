; Тест ввода-вывода
    .ORG 800h

    ; Инициализация
    MVI A, 0FFh
    OUT 03h     ; Установка всех линий порта C на выход

    ; Бегущий огонь
LOOP:
    MVI A, 01h
    MVI B, 8
SHIFT_LOOP:
    OUT 01h
    RLC
    CALL DELAY
    DCR B
    JNZ SHIFT_LOOP
    JMP LOOP

; Подпрограмма задержки
DELAY:
    PUSH B
    MVI B, 0FFh
DELAY_LOOP:
    DCR B
    JNZ DELAY_LOOP
    POP B
    RET