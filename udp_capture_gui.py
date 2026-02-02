#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
UDP Capture & Image Converter - Главное приложение
Графическое приложение для захвата UDP пакетов и конвертации в BMP
"""

import sys
from PyQt5.QtWidgets import QApplication, QMessageBox


def check_dependencies():
    """Проверка зависимостей"""
    try:
        from scapy.all import rdpcap
        return True
    except ImportError:
        QMessageBox.critical(
            None,
            "Ошибка",
            "Не установлена библиотека Scapy.\n\n"
            "Установите: sudo apt install python3-scapy\n"
            "Или: pip install scapy"
        )
        return False


def main():
    """Главная функция"""
    # Проверка зависимостей
    if not check_dependencies():
        sys.exit(1)
    
    # Создание приложения
    app = QApplication(sys.argv)
    
    # Импорт главного окна (отложенный импорт после проверки зависимостей)
    from gui import MainWindow
    
    # Создание и показ окна
    window = MainWindow()
    window.show()
    
    # Запуск event loop
    sys.exit(app.exec_())


if __name__ == '__main__':
    main()
