; Тест условной компиляции
    .ORG 500h

DEBUG = 1

    .IF DEBUG
        MVI A, 0FFh
        OUT 01h
    .ENDIF

    MVI A, 10h
    CPI 10h
    JZ EQUAL
    JMP NOTEQUAL

EQUAL:
    MVI B, 1
    JMP END

NOTEQUAL:
    MVI B, 0

END:
    HLT