; Тест работы со строками
    .ORG 600h

    ; Копирование строки
    LXI H, STR_SRC
    LXI D, STR_DST
    MVI B, STR_LEN
COPY_LOOP:
    MOV A, M
    STAX D
    INX H
    INX D
    DCR B
    JNZ COPY_LOOP

    ; Поиск символа
    LXI H, STR_SRC
    MVI C, '!'
    MVI B, STR_LEN
SEARCH_LOOP:
    CMP M
    JZ FOUND
    INX H
    DCR B
    JNZ SEARCH_LOOP
    JMP NOT_FOUND

FOUND:
    MVI A, 1
    JMP DONE

NOT_FOUND:
    MVI A, 0

DONE:
    HLT

STR_SRC:    .DB "Hello, World!", 0
STR_LEN     EQU $ - STR_SRC
STR_DST:    .DS STR_LEN