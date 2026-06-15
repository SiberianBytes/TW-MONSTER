; Тестирование макросов
    .ORG 400h

    ; Макрос с параметрами
    .MACRO ADD16 DST, SRC
        LHLD SRC
        XCHG
        LHLD DST
        DAD D
        SHLD DST
    .ENDM

    ; Макрос с локальными метками
    .MACRO DELAY COUNT
        MVI B, COUNT
    .LOOP:
        DCR B
        JNZ .LOOP
    .ENDM

    ; Использование макросов
    LXI H, 1000h
    SHLD NUM1
    LXI H, 2000h
    SHLD NUM2
    ADD16 NUM1, NUM2
    DELAY 10
    HLT

NUM1:   .DS 2
NUM2:   .DS 2