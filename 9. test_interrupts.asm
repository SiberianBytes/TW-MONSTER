; Тест обработки прерываний
    .ORG 0
    JMP START
    .ORG 0038h  ; Вектор прерывания RST 7
    JMP INTHANDLER

START:
    ; Инициализация стека
    LXI SP, 0FFFFh
    
    ; Разрешение прерываний
    EI
    MVI A, 0C3h  ; Код команды JMP
    STA 0038h
    LXI H, INTHANDLER
    SHLD 0039h   ; Адрес обработчика
    
    ; Основной цикл
    MVI A, 0
MAIN_LOOP:
    INR A
    OUT 01h
    JMP MAIN_LOOP

; Обработчик прерывания
INTHANDLER:
    PUSH PSW
    MVI A, 0FFh
    OUT 02h
    POP PSW
    EI
    RET