"""
Модуль для обработки ошибок и предупреждений ассемблера.
"""
from dataclasses import dataclass
from enum import Enum, auto
from typing import List, Optional, Tuple, Union


class ErrorLevel(Enum):
    """Уровни серьезности сообщений."""
    WARNING = auto()
    ERROR = auto()
    FATAL = auto()


@dataclass
class AssemblyMessage:
    """Базовый класс для сообщений ассемблера (ошибки/предупреждения)."""
    message: str
    level: ErrorLevel
    line_number: Optional[int] = None
    file_name: Optional[str] = None
    line_content: Optional[str] = None
    code_snippet: Optional[str] = None
    
    def __str__(self) -> str:
        """Форматирует сообщение для вывода."""
        level_str = {
            ErrorLevel.WARNING: "предупреждение",
            ErrorLevel.ERROR: "ошибка",
            ErrorLevel.FATAL: "критическая ошибка"
        }.get(self.level, "сообщение")
        
        location = []
        if self.file_name:
            location.append(f"файл {self.file_name!r}")
        if self.line_number is not None:
            location.append(f"строка {self.line_number}")
        
        location_str = ", ".join(location)
        
        result = []
        if location_str:
            result.append(f"{location_str}:")
        
        result.append(f"{level_str.upper()}: {self.message}")
        
        if self.line_content:
            result.append(f"  {self.line_content}")
            if self.code_snippet:
                result.append(f"  {self.code_snippet}")
        
        return "\n".join(result)


class AssemblyError(Exception):
    """Базовый класс для ошибок ассемблера."""
    def __init__(self, message: str, line_number: Optional[int] = None, 
                 file_name: Optional[str] = None, line_content: Optional[str] = None):
        self.message = AssemblyMessage(
            message=message,
            level=ErrorLevel.ERROR,
            line_number=line_number,
            file_name=file_name,
            line_content=line_content
        )
        super().__init__(str(self.message))


class AssemblyWarning:
    """Класс для предупреждений ассемблера."""
    def __init__(self, message: str, line_number: Optional[int] = None, 
                 file_name: Optional[str] = None, line_content: Optional[str] = None):
        self.message = AssemblyMessage(
            message=message,
            level=ErrorLevel.WARNING,
            line_number=line_number,
            file_name=file_name,
            line_content=line_content
        )
    
    def __str__(self) -> str:
        return str(self.message)


class ErrorCollector:
    """Коллектор для сбора ошибок и предупреждений."""
    def __init__(self):
        self.messages: List[AssemblyMessage] = []
        self.error_count = 0
        self.warning_count = 0
    
    def add_error(self, message: str, line_number: Optional[int] = None, 
                 file_name: Optional[str] = None, line_content: Optional[str] = None) -> None:
        """Добавляет ошибку в коллектор."""
        self.messages.append(AssemblyMessage(
            message=message,
            level=ErrorLevel.ERROR,
            line_number=line_number,
            file_name=file_name,
            line_content=line_content
        ))
        self.error_count += 1
    
    def add_warning(self, message: str, line_number: Optional[int] = None, 
                   file_name: Optional[str] = None, line_content: Optional[str] = None) -> None:
        """Добавляет предупреждение в коллектор."""
        self.messages.append(AssemblyMessage(
            message=message,
            level=ErrorLevel.WARNING,
            line_number=line_number,
            file_name=file_name,
            line_content=line_content
        ))
        self.warning_count += 1
    
    def add_message(self, message: AssemblyMessage) -> None:
        """Добавляет произвольное сообщение в коллектор."""
        self.messages.append(message)
        if message.level == ErrorLevel.WARNING:
            self.warning_count += 1
        else:
            self.error_count += 1
    
    def has_errors(self) -> bool:
        """Проверяет, есть ли ошибки в коллекторе."""
        return any(msg.level != ErrorLevel.WARNING for msg in self.messages)
    
    def get_messages(self) -> List[AssemblyMessage]:
        """Возвращает все сообщения."""
        return self.messages
    
    def get_errors(self) -> List[AssemblyMessage]:
        """Возвращает только сообщения об ошибках."""
        return [msg for msg in self.messages if msg.level != ErrorLevel.WARNING]
    
    def get_warnings(self) -> List[AssemblyMessage]:
        """Возвращает только предупреждения."""
        return [msg for msg in self.messages if msg.level == ErrorLevel.WARNING]
    
    def clear(self) -> None:
        """Очищает коллектор."""
        self.messages.clear()
        self.error_count = 0
        self.warning_count = 0
    
    def raise_if_errors(self) -> None:
        """Вызывает исключение, если есть ошибки."""
        if self.has_errors():
            raise AssemblyError(f"Обнаружено {self.error_count} ошибок")
    
    def print_summary(self) -> None:
        """Выводит сводку по ошибкам и предупреждениям."""
        if not self.messages:
            print("Ошибок и предупреждений не обнаружено.")
            return
        
        for msg in self.messages:
            print(msg)
        
        print("\nСводка:")
        if self.error_count > 0:
            print(f"  Ошибок: {self.error_count}")
        if self.warning_count > 0:
            print(f"  Предупреждений: {self.warning_count}")


# Глобальный экземпляр коллектора ошибок
error_collector = ErrorCollector()


def clear_errors() -> None:
    """Очищает глобальный коллектор ошибок."""
    error_collector.clear()


def get_error_count() -> int:
    """Возвращает количество ошибок в глобальном коллекторе."""
    return error_collector.error_count


def get_warning_count() -> int:
    """Возвращает количество предупреждений в глобальном коллекторе."""
    return error_collector.warning_count


def has_errors() -> bool:
    """Проверяет, есть ли ошибки в глобальном коллекторе."""
    return error_collector.has_errors()


def raise_if_errors() -> None:
    """Вызывает исключение, если в глобальном коллекторе есть ошибки."""
    error_collector.raise_if_errors()


def print_errors() -> None:
    """Выводит все ошибки и предупреждения из глобального коллектора."""
    error_collector.print_summary()
