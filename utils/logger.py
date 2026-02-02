#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Logger - Класс для логирования в QTextEdit
"""

from datetime import datetime
from PyQt5.QtGui import QColor, QTextCursor
import config


class Logger:
    """Управление логированием в QTextEdit"""
    
    def __init__(self, text_widget):
        """
        Args:
            text_widget: QTextEdit виджет для вывода логов
        """
        self.text_widget = text_widget
        self.colors = config.LOG_COLORS
        self.prefixes = config.LOG_PREFIXES
    
    def add_log(self, message, level="info"):
        """
        Добавление сообщения в лог
        
        Args:
            message: Текст сообщения
            level: Уровень (info/success/error/warning)
        """
        timestamp = datetime.now().strftime("%H:%M:%S")
        color = self.colors.get(level, 'black')
        
        self.text_widget.setTextColor(QColor(color))
        self.text_widget.append(f"[{timestamp}] {message}")
        self.text_widget.moveCursor(QTextCursor.End)
    
    def log_with_highlight(self, message, level="info"):
        """
        Добавление важного сообщения с подсветкой
        
        Args:
            message: Текст сообщения
            level: Уровень логирования
        """
        timestamp = datetime.now().strftime("%H:%M:%S")
        color = config.LOG_HIGHLIGHT_COLOR
        
        self.text_widget.setTextColor(QColor(color))
        self.text_widget.append(f"[{timestamp}] ⚡ {message}")
        self.text_widget.moveCursor(QTextCursor.End)
    
    def log_ip_info(self, label, ip_address, additional_info=""):
        """
        Специальное форматирование для IP информации
        
        Args:
            label: Метка (например, "IP УС канал 1")
            ip_address: IP адрес
            additional_info: Дополнительная информация
        """
        timestamp = datetime.now().strftime("%H:%M:%S")
        prefix = self.prefixes.get('ip_info', '🌐')
        color = config.LOG_IP_COLOR
        
        self.text_widget.setTextColor(QColor(color))
        if additional_info:
            self.text_widget.append(f"[{timestamp}] {prefix} {label}: {ip_address} ({additional_info})")
        else:
            self.text_widget.append(f"[{timestamp}] {prefix} {label}: {ip_address}")
        self.text_widget.moveCursor(QTextCursor.End)
    
    def log_validation(self, message, is_valid=True):
        """
        Логирование результата валидации
        
        Args:
            message: Сообщение о валидации
            is_valid: True если валидация успешна
        """
        timestamp = datetime.now().strftime("%H:%M:%S")
        prefix = self.prefixes.get('validation', '✓')
        
        if is_valid:
            color = self.colors['success']
            symbol = "✓"
        else:
            color = self.colors['error']
            symbol = "✗"
        
        self.text_widget.setTextColor(QColor(color))
        self.text_widget.append(f"[{timestamp}] {symbol} {message}")
        self.text_widget.moveCursor(QTextCursor.End)
    
    def log_connection(self, message, status="info"):
        """
        Логирование событий подключения
        
        Args:
            message: Сообщение о подключении
            status: Статус (connecting/connected/disconnected/error)
        """
        timestamp = datetime.now().strftime("%H:%M:%S")
        prefix = self.prefixes.get('connection', '🔌')
        
        status_colors = {
            'connecting': '#FFA500',  # Orange
            'connected': self.colors['success'],
            'disconnected': self.colors['warning'],
            'error': self.colors['error']
        }
        
        color = status_colors.get(status, self.colors['info'])
        
        self.text_widget.setTextColor(QColor(color))
        self.text_widget.append(f"[{timestamp}] {prefix} {message}")
        self.text_widget.moveCursor(QTextCursor.End)
    
    def log_config(self, message, level="info"):
        """
        Логирование событий конфигурации
        
        Args:
            message: Сообщение о конфигурации
            level: Уровень логирования
        """
        timestamp = datetime.now().strftime("%H:%M:%S")
        prefix = self.prefixes.get('config', '⚙️')
        color = self.colors.get(level, 'black')
        
        self.text_widget.setTextColor(QColor(color))
        self.text_widget.append(f"[{timestamp}] {prefix} {message}")
        self.text_widget.moveCursor(QTextCursor.End)
    
    def log_separator(self, char="=", length=50):
        """
        Добавление разделителя в лог
        
        Args:
            char: Символ разделителя
            length: Длина разделителя
        """
        self.text_widget.setTextColor(QColor('#808080'))
        self.text_widget.append(char * length)
        self.text_widget.moveCursor(QTextCursor.End)
    
    def log_section_header(self, header_text):
        """
        Добавление заголовка секции
        
        Args:
            header_text: Текст заголовка
        """
        timestamp = datetime.now().strftime("%H:%M:%S")
        self.log_separator()
        self.text_widget.setTextColor(QColor(config.LOG_HIGHLIGHT_COLOR))
        self.text_widget.append(f"[{timestamp}] ═══ {header_text} ═══")
        self.text_widget.moveCursor(QTextCursor.End)
    
    def clear(self):
        """Очистка лога"""
        self.text_widget.clear()
        self.add_log("Лог очищен", "info")
    
    def export(self, filename):
        """
        Экспорт лога в файл
        
        Args:
            filename: Путь к файлу для сохранения
            
        Returns:
            bool: Успешность операции
        """
        try:
            with open(filename, 'w', encoding='utf-8') as f:
                f.write(self.text_widget.toPlainText())
            self.add_log(f"Лог сохранён: {filename}", "success")
            return True
        except Exception as e:
            self.add_log(f"Ошибка сохранения лога: {e}", "error")
            return False
    
    def get_text(self):
        """Получить весь текст лога"""
        return self.text_widget.toPlainText()