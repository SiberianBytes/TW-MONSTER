; Эталонная программа для тестирования ассемблеров i8080
; Содержит все возможные команды процессора Intel 8080
; Используются константы 10 и 1000 для избежания путаницы с шестнадцатеричными числами

.ORG 03E8H
.EQU BYTE 20
.EQU WORD 2020

START:
        ; Команды передачи данных
        MOV     A,A         ; 7F - Регистр в регистр
        MOV     A,B         ; 78
        MOV     A,C         ; 79
        MOV     A,D         ; 7A
        MOV     A,E         ; 7B
        MOV     A,H         ; 7C
        MOV     A,L         ; 7D
        MOV     A,M         ; 7E - Из памяти
        MOV     B,A         ; 47
        MOV     B,B         ; 40
        MOV     B,C         ; 41
        MOV     B,D         ; 42
        MOV     B,E         ; 43
        MOV     B,H         ; 44
        MOV     B,L         ; 45
        MOV     B,M         ; 46
        MOV     C,A         ; 4F
        MOV     C,B         ; 48
        MOV     C,C         ; 49
        MOV     C,D         ; 4A
        MOV     C,E         ; 4B
        MOV     C,H         ; 4C
        MOV     C,L         ; 4D
        MOV     C,M         ; 4E
        MOV     D,A         ; 57
        MOV     D,B         ; 50
        MOV     D,C         ; 51
        MOV     D,D         ; 52
        MOV     D,E         ; 53
        MOV     D,H         ; 54
        MOV     D,L         ; 55
        MOV     D,M         ; 56
        MOV     E,A         ; 5F
        MOV     E,B         ; 58
        MOV     E,C         ; 59
        MOV     E,D         ; 5A
        MOV     E,E         ; 5B
        MOV     E,H         ; 5C
        MOV     E,L         ; 5D
        MOV     E,M         ; 5E
        MOV     H,A         ; 67
        MOV     H,B         ; 60
        MOV     H,C         ; 61
        MOV     H,D         ; 62
        MOV     H,E         ; 63
        MOV     H,H         ; 64
        MOV     H,L         ; 65
        MOV     H,M         ; 66
        MOV     L,A         ; 6F
        MOV     L,B         ; 68
        MOV     L,C         ; 69
        MOV     L,D         ; 6A
        MOV     L,E         ; 6B
        MOV     L,H         ; 6C
        MOV     L,L         ; 6D
        MOV     L,M         ; 6E
        MOV     M,A         ; 77 - В память
        MOV     M,B         ; 70
        MOV     M,C         ; 71
        MOV     M,D         ; 72
        MOV     M,E         ; 73
        MOV     M,H         ; 74
        MOV     M,L         ; 75

        ; Команды загрузки с константами
        MVI     A,10        ; 3E 0A
        MVI     B,10        ; 06 0A
        MVI     C,10        ; 0E 0A
        MVI     D,10        ; 16 0A
        MVI     E,10        ; 1E 0A
        MVI     H,10        ; 26 0A
        MVI     L,10        ; 2E 0A
        MVI     M,BYTE        ; 36 0A

        ; Команды загрузки пар регистров
        LXI     B,1000      ; 01 E8 03
        LXI     D,1000      ; 11 E8 03
        LXI     H,1000      ; 21 E8 03
        LXI     SP,1000     ; 31 E8 03

        ; Команды загрузки из памяти
        LDA     1000        ; 3A E8 03
        LHLD    1000        ; 2A E8 03
        LDAX    B           ; 0A
        LDAX    D           ; 1A

        ; Команды сохранения в память
        STA     1000        ; 32 E8 03
        SHLD    1000        ; 22 E8 03
        STAX    B           ; 02
        STAX    D           ; 12

        ; Команды обмена
        XCHG                ; EB
        XTHL                ; E3
        SPHL                ; F9

        ; Команды ввода-вывода
        IN      10          ; DB 0A
        OUT     10          ; D3 0A

        ; Команды арифметических операций
        ADD     A           ; 87
        ADD     B           ; 80
        ADD     C           ; 81
        ADD     D           ; 82
        ADD     E           ; 83
        ADD     H           ; 84
        ADD     L           ; 85
        ADD     M           ; 86
        ADI     10          ; C6 0A

        ADC     A           ; 8F
        ADC     B           ; 88
        ADC     C           ; 89
        ADC     D           ; 8A
        ADC     E           ; 8B
        ADC     H           ; 8C
        ADC     L           ; 8D
        ADC     M           ; 8E
        ACI     10          ; CE 0A

        SUB     A           ; 97
        SUB     B           ; 90
        SUB     C           ; 91
        SUB     D           ; 92
        SUB     E           ; 93
        SUB     H           ; 94
        SUB     L           ; 95
        SUB     M           ; 96
        SUI     10          ; D6 0A

        SBB     A           ; 9F
        SBB     B           ; 98
        SBB     C           ; 99
        SBB     D           ; 9A
        SBB     E           ; 9B
        SBB     H           ; 9C
        SBB     L           ; 9D
        SBB     M           ; 9E
        SBI     10          ; DE 0A

        ; Команды логических операций
        ANA     A           ; A7
        ANA     B           ; A0
        ANA     C           ; A1
        ANA     D           ; A2
        ANA     E           ; A3
        ANA     H           ; A4
        ANA     L           ; A5
        ANA     M           ; A6
        ANI     10          ; E6 0A

        ORA     A           ; B7
        ORA     B           ; B0
        ORA     C           ; B1
        ORA     D           ; B2
        ORA     E           ; B3
        ORA     H           ; B4
        ORA     L           ; B5
        ORA     M           ; B6
        ORI     10          ; F6 0A

        XRA     A           ; AF
        XRA     B           ; A8
        XRA     C           ; A9
        XRA     D           ; AA
        XRA     E           ; AB
        XRA     H           ; AC
        XRA     L           ; AD
        XRA     M           ; AE
        XRI     10          ; EE 0A

        CMP     A           ; BF
        CMP     B           ; B8
        CMP     C           ; B9
        CMP     D           ; BA
        CMP     E           ; BB
        CMP     H           ; BC
        CMP     L           ; BD
        CMP     M           ; BE
        CPI     10          ; FE 0A

        ; Команды инкремента и декремента
        INR     A           ; 3C
        INR     B           ; 04
        INR     C           ; 0C
        INR     D           ; 14
        INR     E           ; 1C
        INR     H           ; 24
        INR     L           ; 2C
        INR     M           ; 34

        DCR     A           ; 3D
        DCR     B           ; 05
        DCR     C           ; 0D
        DCR     D           ; 15
        DCR     E           ; 1D
        DCR     H           ; 25
        DCR     L           ; 2D
        DCR     M           ; 35

        ; Команды инкремента пар регистров
        INX     B           ; 03
        INX     D           ; 13
        INX     H           ; 23
        INX     SP          ; 33

        ; Команды декремента пар регистров
        DCX     B           ; 0B
        DCX     D           ; 1B
        DCX     H           ; 2B
        DCX     SP          ; 3B

        ; Команды сложения пар регистров
        DAD     B           ; 09
        DAD     D           ; 19
        DAD     H           ; 29
        DAD     SP          ; 39

        ; Команды управления стеком
        PUSH    B           ; C5
        PUSH    D           ; D5
        PUSH    H           ; E5
        PUSH    PSW         ; F5

        POP     B           ; C1
        POP     D           ; D1
        POP     H           ; E1
        POP     PSW         ; F1

        ; Команды управления флагами
        CMC                 ; 3F
        STC                 ; 37

        ; Команды поворота и сдвига
        RLC                 ; 07
        RRC                 ; 0F
        RAL                 ; 17
        RAR                 ; 1F

        ; Команды условных переходов
        JZ      START       ; CA E8 03
        JNZ     START       ; C2 E8 03
        JC      START       ; DA E8 03
        JNC     START       ; D2 E8 03
        JP      START       ; F2 E8 03
        JM      START       ; FA E8 03
        JPE     START       ; EA E8 03
        JPO     START       ; E2 E8 03

        ; Команды условных вызовов
        CZ      START       ; CC E8 03
        CNZ     START       ; C4 E8 03
        CC      START       ; DC E8 03
        CNC     START       ; D4 E8 03
        CP      START       ; F4 E8 03
        CM      START       ; FC E8 03
        CPE     START       ; EC E8 03
        CPO     START       ; E4 E8 03

        ; Команды условных возвратов
        RZ                  ; C8
        RNZ                 ; C0
        RC                  ; D8
        RNC                 ; D0
        RP                  ; F0
        RM                  ; F8
        RPE                 ; E8
        RPO                 ; E0

        ; Команды безусловных переходов
        JMP     START       ; C3 E8 03
        CALL    WORD       ; CD E8 03
        RET                 ; C9

        ; Команды специальных переходов
        RST     0           ; C7
        RST     1           ; CF
        RST     2           ; D7
        RST     3           ; DF
        RST     4           ; E7
        RST     5           ; EF
        RST     6           ; F7
        RST     7           ; FF

        ; Команды управления процессором
        NOP                 ; 00
        HLT                 ; 76
        EI                  ; FB
        DI                  ; F3 

	.DB	10
	.DW	03E8H