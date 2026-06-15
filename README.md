# i8080 Studio

Комплект инструментов для разработки программ под процессор **Intel 8080**:

| Компонент | Файл | Назначение |
|-----------|------|------------|
| Ассемблер | `assembler.py` | Исходный код `.asm` → машинный код `.bin` |
| Дизассемблер | `disassembler.py` | Машинный код → листинг мнемоник |
| Симулятор | `cpu.py` | Эмуляция процессора в памяти |
| GUI | `gui.py` | Единый графический интерфейс для всех инструментов |

## Быстрый старт

**Требования:** Python 3.7+, tkinter (для GUI, обычно входит в Python).

```bash
# Ассемблирование
python assembler.py program.asm -o program.bin

# Дизассемблирование
python disassembler.py program.bin --origin 100h -O listing.txt

# Графический интерфейс
python run_gui.py

# Прогон всех тестов
python run_all_tests.py
```

## Документация

| Документ | Содержание |
|----------|------------|
| [docs/ASSEMBLER.md](docs/ASSEMBLER.md) | Руководство по ассемблеру: синтаксис, директивы, макросы |
| [docs/DISASSEMBLER.md](docs/DISASSEMBLER.md) | Руководство по дизассемблеру |
| [docs/SIMULATOR.md](docs/SIMULATOR.md) | Руководство по симулятору и GUI |
| [docs/TUTORIAL.md](docs/TUTORIAL.md) | **Учебник по программированию i8080** |

## Структура проекта

```
TestWind=MONSTER=/
├── assembler.py          # Двухпроходный ассемблер
├── disassembler.py       # Дизассемблер
├── cpu.py                # Эмулятор i8080
├── gui.py                # GUI «i8080 Studio»
├── run_gui.py            # Запуск GUI
├── run_all_tests.py      # Тесты всех .asm файлов
├── opcodes.py            # Таблица опкодов
├── preprocessor.py       # Макросы, .include, .if
├── directives.py         # Директивы .ORG, .DB, .EQU …
├── symbol_table.py       # Метки, константы, выражения
├── utils.py              # Парсинг аргументов
├── docs/                 # Документация
│   ├── ASSEMBLER.md
│   ├── DISASSEMBLER.md
│   ├── SIMULATOR.md
│   └── TUTORIAL.md
└── *.asm                 # Тестовые и эталонные программы
```

## Эталонные тесты

| Файл | Что проверяет |
|------|---------------|
| `i8080_instruction_test.asm` | Все команды i8080 (311 байт, сверка с комментариями) |
| `i8080_instruction_directives.asm` | Команды + директивы |
| `1. test_basic.asm` … `10. test_complex.asm` | Базовые сценарии, макросы, условная компиляция |

## Установка как пакета (опционально)

```bash
pip install -e .
python assembler.py input.asm -o output.bin
```

## Лицензия

Проект распространяется для образовательных и исследовательских целей.
