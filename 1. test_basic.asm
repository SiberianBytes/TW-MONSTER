; Тест базовых команд и директив
    .TITLE "Basic Test"
    .ORG 100h

START:
    MVI A, 10h
    MOV B, A
    ADD B
    SUI     05h
    JNZ START
    HLT

    .DB 1, 2, 3, 4
    .DW 1234h, 5678h
    .DS 10, 0FFh
    .END