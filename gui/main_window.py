#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
MainWindow - Главное окно приложения
"""

import os
import time
import threading
import subprocess
import struct
from datetime import datetime
from PyQt5.QtWidgets import (QMainWindow, QWidget, QMessageBox, QFileDialog)
from PyQt5.QtCore import QTimer, Qt
from PyQt5.QtGui import QColor, QTextCursor

from workers import CaptureWorker, ConvertWorker
from network import TCPConnection
from utils import Logger, NICOptimizer, quick_check_nic
from config import *

class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("UDP Capture & Image Converter v2")
        self.setMinimumSize(MIN_WINDOW_WIDTH, MIN_WINDOW_HEIGHT)
        
        # Переменные состояния
        self.capture_thread = None
        self.convert_thread = None
        self.capture_worker = None
        self.is_capturing = False
        self.start_time = None
        self.timer = QTimer()
        self.timer.timeout.connect(self.update_elapsed_time)
        
        # Переменные для УС
        self.us_connection = None
        self.us_thread = None
        self.is_connected_to_us = False
        self.last_read_params = None

        # Путь к dumpcap (для Windows)
        self.dumpcap_path = None
        
        # Состояние теста каналов
        self.test_ch1_active = False
        self.test_ch2_active = False

        # V4: Реальные IP УС (кэш)
        self.us_real_ips = None
        
        # V4: Config Manager
        from config_manager import ConfigManager
        self.config_manager = ConfigManager()
        self.current_config = None

        # NIC Optimizer
        self.nic_optimizer = None
        self.nic_check_result = None

        # V4: Загрузка конфигурации (конфиг в память)
        self.load_config()

        self.init_ui()

        # Применение конфигурации к UI (после создания виджетов)
        if self.current_config:
            self._apply_config_to_ui()

        self.load_interfaces()
        self.update_status("Ожидание", "gray")

        # Автоматическая проверка NIC при запуске
        QTimer.singleShot(500, self.auto_check_nic)
        
        # V4: Подключение сигналов для обновления меток IP
        self.ip_us_adj1_edit.textChanged.connect(self.update_ip_labels)
        self.ip_us_adj2_edit.textChanged.connect(self.update_ip_labels)
        self.ip_vus_adj1_edit.textChanged.connect(self.update_ip_labels)
        self.ip_vus_adj2_edit.textChanged.connect(self.update_ip_labels)
        self.ip_us1_edit.textChanged.connect(self.update_ip_labels)
        self.ip_us2_edit.textChanged.connect(self.update_ip_labels)
        self.ip_vus1_edit.textChanged.connect(self.update_ip_labels)
        self.ip_vus2_edit.textChanged.connect(self.update_ip_labels)

        # Обновление dropdown при изменении IP полей
        self.ip_us1_edit.textChanged.connect(self.update_ip_selection_labels)
        self.ip_us2_edit.textChanged.connect(self.update_ip_selection_labels)
        self.ip_us_adj1_edit.textChanged.connect(self.update_ip_selection_labels)
        self.ip_us_adj2_edit.textChanged.connect(self.update_ip_selection_labels)

        # Инициализация меток dropdown
        self.update_ip_selection_labels()
        
        # V4: Автосохранение конфигурации
        if AUTO_SAVE_CONFIG and CONFIG_AUTOSAVE_INTERVAL > 0:
            self.config_save_timer = QTimer()
            self.config_save_timer.timeout.connect(self.auto_save_config)
            self.config_save_timer.start(CONFIG_AUTOSAVE_INTERVAL * 1000)
        
    def init_ui(self):
        """Инициализация интерфейса"""
        from .ui_builder import build_ui
        build_ui(self)

    def load_interfaces(self):
        """Загрузка сетевых интерфейсов (кросс-платформенная версия)"""
        try:
            import platform
            interfaces = []

            if platform.system() == 'Windows':
                # Windows: используем dumpcap -D для получения списка интерфейсов
                # Попробуем несколько возможных путей к dumpcap
                dumpcap_paths = [
                    'dumpcap',  # В PATH
                    'c:\\Wireshark\\dumpcap.exe',
                    'C:\\Program Files\\Wireshark\\dumpcap.exe',
                    'C:\\Program Files (x86)\\Wireshark\\dumpcap.exe',
                ]

                result = None
                dumpcap_found = False

                for dumpcap_path in dumpcap_paths:
                    try:
                        result = subprocess.run(
                            [dumpcap_path, '-D'],
                            capture_output=True,
                            text=True,
                            encoding='cp866',  # Кодировка Windows консоли
                            errors='replace',   # Заменяем нераспознанные символы
                            timeout=5
                        )
                        if result.returncode == 0:
                            dumpcap_found = True
                            self.dumpcap_path = dumpcap_path  # Сохраняем рабочий путь
                            self.add_log(f"✓ dumpcap найден: {dumpcap_path}", "success")
                            break
                    except (FileNotFoundError, subprocess.TimeoutExpired):
                        continue

                if not dumpcap_found:
                    self.add_log("❌ ОШИБКА: dumpcap не найден!", "error")
                    self.add_log("", "info")
                    self.add_log("Установите Wireshark:", "info")
                    self.add_log("https://www.wireshark.org/download.html", "info")
                    self.add_log("", "info")
                    self.add_log("Или укажите путь к dumpcap вручную:", "info")
                    self.add_log("Введите номер интерфейса в поле 'Интерфейс'", "info")
                    QMessageBox.critical(
                        self,
                        "Ошибка",
                        "dumpcap не найден!\n\n"
                        "Установите Wireshark с:\n"
                        "https://www.wireshark.org/download.html\n\n"
                        "После установки перезапустите программу.\n\n"
                        "Или введите номер интерфейса вручную (например: 10)"
                    )
                    # Разрешаем ручной ввод
                    self.iface_combo.setEditable(True)
                    return

                for line in result.stdout.split('\n'):
                    if line.strip():
                        # Формат: "1. \Device\NPF_{GUID} (Ethernet)"
                        # Извлекаем номер и имя интерфейса
                        parts = line.split('.')
                        if len(parts) >= 2:
                            # Извлекаем номер интерфейса
                            iface_num = parts[0].strip()
                            # Извлекаем имя в скобках
                            if '(' in line and ')' in line:
                                name_start = line.rfind('(')
                                name_end = line.rfind(')')
                                iface_name = line[name_start+1:name_end]
                                # Формат: "10 (Ethernet)"
                                interfaces.append(f"{iface_num} ({iface_name})")
                            else:
                                interfaces.append(iface_num)
            else:
                # Linux: используем ip link show
                result = subprocess.run(['ip', 'link', 'show'], capture_output=True, text=True)
                for line in result.stdout.split('\n'):
                    if ':' in line and not line.startswith(' '):
                        parts = line.split(':')
                        if len(parts) >= 2:
                            iface = parts[1].strip()
                            if iface not in ['lo']:
                                interfaces.append(iface)

            self.iface_combo.clear()
            self.iface_combo.addItems(interfaces)

            # Попытка найти интерфейс с IP 194.1.1.x (только для Linux)
            if platform.system() != 'Windows':
                try:
                    result = subprocess.run(['ip', 'addr', 'show'], capture_output=True, text=True)
                    for line in result.stdout.split('\n'):
                        if '194.1.1' in line:
                            for iface in interfaces:
                                if iface in result.stdout:
                                    idx = self.iface_combo.findText(iface)
                                    if idx >= 0:
                                        self.iface_combo.setCurrentIndex(idx)
                                        break
                except:
                    pass  # Игнорируем ошибки автоопределения

            self.add_log("✓ Интерфейсы обновлены", "success")
        except Exception as e:
            self.add_log(f"⚠ Ошибка загрузки интерфейсов: {str(e)}", "warning")
    
    def browse_folder(self):
        """Выбор папки"""
        folder = QFileDialog.getExistingDirectory(self, "Выберите папку для сохранения")
        if folder:
            self.folder_edit.setText(folder)
    
    def start_capture(self):
        """Начало UDP захвата (использует IP из полей ввода)"""
        # Проверка root прав (только для Linux)
        import platform
        if platform.system() != 'Windows' and os.geteuid() != 0:
            QMessageBox.warning(
                self,
                "Требуются права root",
                "Для захвата пакетов требуются права суперпользователя.\n\n"
                "Запустите программу с sudo:\n"
                "sudo python3 udp_capture_gui.py"
            )
            return
        
        # Параметры
        interface = self.iface_combo.currentText()

        # Для Windows извлекаем только номер интерфейса из "10 (Ethernet)"
        import platform
        if platform.system() == 'Windows' and '(' in interface:
            interface = interface.split('(')[0].strip()

        # IP источников UDP: настраиваемые + постоянные
        ip1 = self.ip_us_adj1_edit.text().strip()
        ip2 = self.ip_us_adj2_edit.text().strip()
        ip3 = self.ip_us1_edit.text().strip()
        ip4 = self.ip_us2_edit.text().strip()
        
        # Валидация интерфейса
        if not interface:
            QMessageBox.warning(self, "Ошибка", "Выберите сетевой интерфейс")
            return
        
        # Валидация IP адресов (нужен хотя бы один)
        all_ips = [ip for ip in [ip1, ip2, ip3, ip4] if ip]
        if not all_ips:
            QMessageBox.warning(
                self,
                "Ошибка",
                "Заполните хотя бы одно поле IP УС:\n"
                "• IP УС (настр.) 1/2\n"
                "• IP УС (пост.) 1/2\n\n"
                "Эти IP определяют с каких адресов УС будет выдавать UDP пакеты."
            )
            return
        
        # Убираем дубликаты
        seen = set()
        all_ips = [x for x in all_ips if not (x in seen or seen.add(x))]

        # Валидация формата IP (если включена)
        if ENABLE_IP_VALIDATION:
            invalid_ips = []
            for ip in all_ips:
                is_valid, error = self.validate_ip_address(ip)
                if not is_valid:
                    invalid_ips.append(f"{ip}: {error}")
            
            if invalid_ips:
                QMessageBox.warning(
                    self,
                    "Неверный формат IP",
                    "Некоторые IP адреса невалидны:\n\n" + "\n".join(invalid_ips)
                )
                return
        
        # Создание папки (преобразуем в абсолютный путь)
        output_dir = os.path.abspath(self.folder_edit.text())
        os.makedirs(output_dir, exist_ok=True)

        # Копирование скриптов
        # Определяем путь к скриптам в зависимости от режима запуска
        import sys
        if getattr(sys, 'frozen', False):
            # Запущено как exe (PyInstaller)
            # Скрипты находятся рядом с exe в _internal или в корне
            script_dir = os.path.dirname(sys.executable)
        else:
            # Запущено как Python скрипт
            # Корень проекта - на уровень выше gui/
            script_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

        for script in ['convert_pcap_stream.py', 'read_udp_log.py']:
            src = os.path.join(script_dir, script)
            dst = os.path.join(output_dir, script)
            if os.path.exists(src):
                import shutil
                shutil.copy2(src, dst)
            else:
                # Если скрипт не найден рядом с exe, ищем во временной папке PyInstaller
                if getattr(sys, 'frozen', False):
                    import tempfile
                    temp_script = os.path.join(sys._MEIPASS, script)
                    if os.path.exists(temp_script):
                        import shutil
                        shutil.copy2(temp_script, dst)
        
        # Сброс статистики
        self.reset_stats()
        
        # UI
        self.start_btn.setEnabled(False)
        self.stop_btn.setEnabled(True)
        self.convert_btn.setEnabled(False)
        self.is_capturing = True
        self.start_time = time.time()
        self.timer.start(1000)
        
        self.update_status("Идёт захват", "green")
        self.add_log("═" * 50, "info")
        self.add_log(f"📡 НАЧАЛО UDP ЗАХВАТА", "success")
        self.add_log(f"Интерфейс: {interface}", "info")
        self.add_log("─" * 50, "info")
        self.add_log(f"🎯 IP УС для UDP захвата: {', '.join(all_ips)}", "success")
        self.add_log(f"   (УС выдаёт UDP пакеты с этих адресов)", "info")
        self.add_log("─" * 50, "info")
        self.add_log(f"IP ВУС (настр.): {self.ip_vus_adj1_edit.text()}, {self.ip_vus_adj2_edit.text()}", "info")
        self.add_log(f"IP ВУС (пост.): {self.ip_vus1_edit.text()}, {self.ip_vus2_edit.text()}", "info")
        self.add_log(f"Порты УС: {self.port_us1_spin.value()}, {self.port_us2_spin.value()}", "info")
        self.add_log(f"Маска подсети: {self.subnet_edit.text()}", "info")
        self.add_log(f"Шлюз: {self.gateway_edit.text()}", "info")
        self.add_log("─" * 50, "info")
        self.add_log("💡 TCP подключение не требуется для UDP захвата", "info")
        self.add_log("═" * 50, "info")
        
        # Запуск потока
        # Канал 1: настраиваемый ip1 + постоянный ip3, Канал 2: настраиваемый ip2 + постоянный ip4
        ch1_ips = [x for x in [ip1, ip3] if x]
        ch2_ips = [x for x in [ip2, ip4] if x]
        # Убираем дубликаты внутри канала
        ch1_ips = list(dict.fromkeys(ch1_ips))
        ch2_ips = list(dict.fromkeys(ch2_ips))

        self.capture_worker = CaptureWorker(interface, ch1_ips, ch2_ips, output_dir, dumpcap_path=self.dumpcap_path)
        self.capture_worker.log_signal.connect(self.add_log)
        self.capture_worker.stats_signal.connect(self.update_stats)
        self.capture_worker.finished_signal.connect(self.capture_finished)
        
        self.capture_thread = threading.Thread(target=self.capture_worker.run)
        self.capture_thread.start()
    
    def stop_capture(self):
        """Остановка захвата"""
        if self.capture_worker:
            self.capture_worker.stop()
        
        self.stop_btn.setEnabled(False)
        self.timer.stop()
    
    def capture_finished(self, success, message):
        """Завершение захвата"""
        self.is_capturing = False
        self.start_btn.setEnabled(True)
        self.stop_btn.setEnabled(False)
        self.convert_btn.setEnabled(True)
        
        if success:
            self.update_status("Захват завершён", "blue")
            self.add_log("═" * 50, "info")
            
            # Автоматическая конвертация
            reply = QMessageBox.question(
                self,
                "Конвертация",
                "Захват завершён. Начать конвертацию?",
                QMessageBox.Yes | QMessageBox.No
            )
            
            if reply == QMessageBox.Yes:
                self.start_convert(message)
        else:
            self.update_status("Ошибка", "red")
            QMessageBox.critical(self, "Ошибка захвата", message)
    
    def manual_convert(self):
        """Ручная конвертация"""
        pcap_file, _ = QFileDialog.getOpenFileName(
            self,
            "Выберите PCAP файл",
            self.folder_edit.text(),
            "PCAP Files (*.pcap *.pcapng)"
        )
        
        if pcap_file:
            self.start_convert(pcap_file)
    
    def start_convert(self, pcap_file_or_dir):
        """Запуск конвертации"""
        # Поддержка обоих режимов: директория (новый) или файл (старый)
        if os.path.isdir(pcap_file_or_dir):
            # НОВЫЙ РЕЖИМ: передана директория (от capture_worker с 2 dumpcap)
            output_dir = pcap_file_or_dir
            pcap_file = None
            self.add_log(f"📂 Директория: {output_dir}", "info")
            self.add_log("📡 Режим: 2 PCAP файла", "info")
        else:
            # СТАРЫЙ РЕЖИМ: передан PCAP файл (ручная конвертация)
            pcap_file = os.path.abspath(pcap_file_or_dir)
            output_dir = os.path.dirname(pcap_file)
            self.add_log(f"📂 PCAP файл: {pcap_file}", "info")
            self.add_log(f"📂 Директория вывода: {output_dir}", "info")

        self.start_btn.setEnabled(False)
        self.stop_btn.setEnabled(False)
        self.convert_btn.setEnabled(False)
        self.update_status("Конвертация", "yellow")

        # Показываем статус конвертации
        self.ch1_label.setText("Конвертация...")
        self.ch2_label.setText("Конвертация...")

        # Запуск потока
        if pcap_file:
            # Старый API
            convert_worker = ConvertWorker(pcap_file, output_dir)
        else:
            # Новый API (только output_dir)
            convert_worker = ConvertWorker(output_dir)

        convert_worker.log_signal.connect(self.add_log)
        convert_worker.progress_signal.connect(self.update_convert_progress)
        convert_worker.finished_signal.connect(self.convert_finished)
        convert_worker.packets_count_signal.connect(self.update_packet_counts)

        self.convert_thread = threading.Thread(target=convert_worker.run)
        self.convert_thread.start()
    
    def convert_finished(self, success, message):
        """Завершение конвертации"""
        self.start_btn.setEnabled(True)
        self.convert_btn.setEnabled(True)
        
        if success:
            self.update_status("Готово", "green")
            QMessageBox.information(
                self,
                "Успех",
                f"{message}\n\nФайлы сохранены в:\n{self.folder_edit.text()}/received_images/"
            )
        else:
            self.update_status("Ошибка", "red")
            QMessageBox.critical(self, "Ошибка конвертации", message)
    
    def update_stats(self, stats):
        """Обновление статистики"""
        ch1_packets = stats.get('packets_ch1', 0)
        ch2_packets = stats.get('packets_ch2', 0)
        ch1_size = stats.get('size_ch1', 0)
        ch2_size = stats.get('size_ch2', 0)

        # Обновляем только счетчики (прогресс бары убраны)
        self.ch1_label.setText(f"{ch1_packets:,} пакетов | {ch1_size / 1024 / 1024:.1f} МБ")
        self.ch2_label.setText(f"{ch2_packets:,} пакетов | {ch2_size / 1024 / 1024:.1f} МБ")

        # Скорость
        if 'elapsed' in stats and stats['elapsed'] > 0:
            total_bytes = ch1_size + ch2_size
            speed_mbps = (total_bytes * 8) / (stats['elapsed'] * 1024 * 1024)
            self.speed_label.setText(f"{speed_mbps:.2f} Мбит/с")

        # Проблемные пакеты
        truncated = stats.get('truncated', 0)
        bad_checksum = stats.get('bad_checksum', 0)
        dropped = stats.get('dropped', 0)

        # Всего UDP пакетов
        total_udp = stats.get('total_udp_packets', 0)
        total_udp_bytes = stats.get('total_udp_bytes', 0)

        # Обновляем метки если они существуют
        if hasattr(self, 'problems_label'):
            problems_text = f"обрезано: {truncated} | плохой cksum: {bad_checksum} | потеряно: {dropped}"
            self.problems_label.setText(problems_text)

            # Меняем цвет если есть проблемы
            if truncated > 0 or bad_checksum > 0 or dropped > 0:
                self.problems_label.setStyleSheet("font-size: 10px; color: #FF0000; font-weight: bold;")
            else:
                self.problems_label.setStyleSheet("font-size: 10px; color: #FF6600;")

        # Отображаем всего UDP если виджет существует
        if hasattr(self, 'total_udp_label'):
            self.total_udp_label.setText(
                f"Всего UDP: {total_udp:,} пакетов | {total_udp_bytes / 1024 / 1024:.1f} МБ"
            )
    
    def update_convert_progress(self, percent):
        """Обновление прогресса конвертации"""
        # Показываем процент текстом вместо прогресс бара
        self.ch1_label.setText(f"Конвертация: {percent}%")
        self.ch2_label.setText(f"Конвертация: {percent}%")
    
    def update_elapsed_time(self):
        """Обновление времени"""
        if self.start_time:
            elapsed = int(time.time() - self.start_time)
            hours = elapsed // 3600
            minutes = (elapsed % 3600) // 60
            seconds = elapsed % 60
            self.time_label.setText(f"{hours:02d}:{minutes:02d}:{seconds:02d}")
    
    def reset_stats(self):
        """Сброс статистики"""
        # Сбрасываем счетчики (прогресс бары убраны)
        self.ch1_label.setText("0 пакетов | 0 МБ")
        self.ch2_label.setText("0 пакетов | 0 МБ")
        self.time_label.setText("00:00:00")
        self.speed_label.setText("0 Мбит/с")

        # Сброс проблемных пакетов
        if hasattr(self, 'problems_label'):
            self.problems_label.setText("обрезано: 0 | плохой cksum: 0 | потеряно: 0")
            self.problems_label.setStyleSheet("font-size: 10px; color: #FF6600;")

        # Сброс всего UDP
        if hasattr(self, 'total_udp_label'):
            self.total_udp_label.setText("Всего UDP: 0 пакетов | 0 МБ")
    
    def update_status(self, text, color):
        """Обновление статуса"""
        icons = {
            'gray': '⚪',
            'green': '🟢',
            'red': '🔴',
            'yellow': '🟡',
            'blue': '🔵'
        }
        self.status_label.setText(f"{icons.get(color, '⚪')} {text}")
    
    def add_log(self, message, level="info"):
        """Добавление в лог"""
        timestamp = datetime.now().strftime("%H:%M:%S")
        
        colors = {
            'info': 'black',
            'success': 'green',
            'error': 'red',
            'warning': 'orange'
        }
        
        color = colors.get(level, 'black')
        
        self.log_text.setTextColor(QColor(color))
        self.log_text.append(f"[{timestamp}] {message}")
        self.log_text.moveCursor(QTextCursor.End)
    
    def clear_log(self):
        """Очистка лога"""
        self.log_text.clear()
        self.add_log("Лог очищен", "info")
    
    def export_log(self):
        """Экспорт лога"""
        filename, _ = QFileDialog.getSaveFileName(
            self,
            "Сохранить лог",
            f"log_{datetime.now().strftime('%Y%m%d_%H%M%S')}.txt",
            "Text Files (*.txt)"
        )
        
        if filename:
            with open(filename, 'w', encoding='utf-8') as f:
                f.write(self.log_text.toPlainText())
            self.add_log(f"Лог сохранён: {filename}", "success")
    
    # ========== НОВЫЕ МЕТОДЫ V3 ==========
    
    def get_selected_ips(self):
        """Получить список IP выбранных через checkbox'ы"""
        ip_list = []
        
        # Настраиваемые IP
        if hasattr(self, 'tcp_ip_us_adj1_check') and self.tcp_ip_us_adj1_check.isChecked():
            ip_list.append(self.ip_us_adj1_edit.text().strip())
        
        if hasattr(self, 'tcp_ip_us_adj2_check') and self.tcp_ip_us_adj2_check.isChecked():
            ip_list.append(self.ip_us_adj2_edit.text().strip())
        
        if hasattr(self, 'tcp_ip_vus_adj1_check') and self.tcp_ip_vus_adj1_check.isChecked():
            ip_list.append(self.ip_vus_adj1_edit.text().strip())
        
        if hasattr(self, 'tcp_ip_vus_adj2_check') and self.tcp_ip_vus_adj2_check.isChecked():
            ip_list.append(self.ip_vus_adj2_edit.text().strip())
        
        # Постоянные IP
        if hasattr(self, 'tcp_ip_us_perm1_check') and self.tcp_ip_us_perm1_check.isChecked():
            ip_list.append(self.ip_us1_edit.text().strip())
        
        if hasattr(self, 'tcp_ip_us_perm2_check') and self.tcp_ip_us_perm2_check.isChecked():
            ip_list.append(self.ip_us2_edit.text().strip())
        
        if hasattr(self, 'tcp_ip_vus_perm1_check') and self.tcp_ip_vus_perm1_check.isChecked():
            ip_list.append(self.ip_vus1_edit.text().strip())
        
        if hasattr(self, 'tcp_ip_vus_perm2_check') and self.tcp_ip_vus_perm2_check.isChecked():
            ip_list.append(self.ip_vus2_edit.text().strip())
        
        # Убираем дубликаты, сохраняя порядок
        seen = set()
        ip_list = [x for x in ip_list if x and not (x in seen or seen.add(x))]
        
        return ip_list
    
    def update_ip_labels(self):
        """Обновить метки IP в checkbox'ах при изменении полей"""
        if hasattr(self, 'tcp_ip_us_adj1_label'):
            self.tcp_ip_us_adj1_label.setText(f"IP УС 1: {self.ip_us_adj1_edit.text()}")
            self.tcp_ip_us_adj2_label.setText(f"IP УС 2: {self.ip_us_adj2_edit.text()}")
            self.tcp_ip_vus_adj1_label.setText(f"IP ВУС 1: {self.ip_vus_adj1_edit.text()}")
            self.tcp_ip_vus_adj2_label.setText(f"IP ВУС 2: {self.ip_vus_adj2_edit.text()}")
            
            self.tcp_ip_us_perm1_label.setText(f"IP УС 1: {self.ip_us1_edit.text()}")
            self.tcp_ip_us_perm2_label.setText(f"IP УС 2: {self.ip_us2_edit.text()}")
            self.tcp_ip_vus_perm1_label.setText(f"IP ВУС 1: {self.ip_vus1_edit.text()}")
            self.tcp_ip_vus_perm2_label.setText(f"IP ВУС 2: {self.ip_vus2_edit.text()}")
    
    def check_ip_mismatch(self):
        """Проверка соответствия выбранных IP и реальных IP УС"""
        if not hasattr(self, 'us_real_ips') or not self.us_real_ips:
            return
        
        real_ip_list = [
            self.us_real_ips.get('ip_us_1', ''),
            self.us_real_ips.get('ip_us_2', '')
        ]
        
        selected_ips = self.get_selected_ips()
        
        # Проверяем есть ли хоть один совпадающий IP
        match_found = False
        for real_ip in real_ip_list:
            if real_ip and real_ip in selected_ips:
                match_found = True
                break
        
        if not match_found and selected_ips and hasattr(self, 'us_ip_warning_label'):
            warning_text = "⚠️ Выбранные IP не совпадают с реальными IP УС"
            self.us_ip_warning_label.setText(warning_text)
            self.add_log(warning_text, "warning")
        elif hasattr(self, 'us_ip_warning_label'):
            self.us_ip_warning_label.setText("")
    
    # ========== КОНЕЦ НОВЫХ МЕТОДОВ V3 ==========

    # ========== МЕТОДЫ ДЛЯ РАБОТЫ С УС ==========
    
    def toggle_us_connection(self):
        """Подключение/отключение от УС"""
        if self.is_connected_to_us:
            # Отключаемся
            self.disconnect_from_us()
        else:
            # Подключаемся
            self.connect_to_us()
    
    def connect_to_us(self):
        """Подключение к УС для управления (через dropdown выбор IP)"""
        # Получаем список выбранных IP из dropdown
        ip_list = self.get_selected_ips_from_dropdown()
        
        if not ip_list:
            self.add_log("❌ Не выбрано ни одного IP для подключения", "error")
            QMessageBox.warning(
                self,
                "Ошибка",
                "Выберите хотя бы один IP адрес из списка 'Выбор IP' для подключения к УС.\n\n"
                "Dropdown 'Выбор IP' используется для TCP подключения (управление УС).\n"
                "Можно выбрать любой из 4-х IP: постоянные или переменные."
            )
            return
        
        # Валидация IP адресов (если включена)
        if ENABLE_IP_VALIDATION:
            invalid_ips = []
            for ip in ip_list:
                is_valid, error = self.validate_ip_address(ip)
                if not is_valid:
                    invalid_ips.append(f"{ip}: {error}")
            
            if invalid_ips:
                self.add_log("❌ Невалидные IP адреса:", "error")
                for invalid in invalid_ips:
                    self.add_log(f"  - {invalid}", "error")
                QMessageBox.warning(
                    self,
                    "Ошибка валидации",
                    "Некоторые IP адреса невалидны:\n\n" + "\n".join(invalid_ips)
                )
                return
        
        # Порт TCP
        port = self.tcp_port_spin.value()
        
        self.add_log("═" * 50, "info")
        self.add_log(f"🔌 ПОДКЛЮЧЕНИЕ К УС ДЛЯ УПРАВЛЕНИЯ", "info")
        self.logger.log_connection(f"Начало подключения к УС (порт {port})", "connecting")
        self.logger.log_ip_info("Список IP для перебора", ", ".join(ip_list), f"всего {len(ip_list)}")
        self.add_log(f"💡 Будет выполнен перебор до первого успешного подключения", "info")
        
        # Создаём worker
        self.us_connection = TCPConnection(ip_list, port)
        self.us_connection.log_signal.connect(self.add_log)
        self.us_connection.status_signal.connect(self.update_us_status)
        self.us_connection.connected_signal.connect(self.on_us_connected)
        
        # Создаём поток
        self.us_thread = threading.Thread(target=self.us_connection.connect_to_us)
        self.us_thread.start()
        
        # Блокируем кнопку на время подключения
        self.connect_us_btn.setEnabled(False)
        self.connect_us_btn.setText("⏳ Подключение...")
    
    def on_us_connected(self, success, ip):
        """Обработка результата подключения (с авто-чтением IP)"""
        self.connect_us_btn.setEnabled(True)
        
        if success:
            self.is_connected_to_us = True
            self.connect_us_btn.setText("🔌 Отключиться")
            self.connect_us_btn.setStyleSheet("background-color: #CC0000; color: white; font-weight: bold; padding: 6px; font-size: 11px;")
            
            # Активируем кнопки
            self.send_to_us_btn.setEnabled(True)
            self.save_eeprom_btn.setEnabled(True)
            self.read_from_us_btn.setEnabled(True)
            self.update_fields_btn.setEnabled(True)
            self.clear_eeprom_btn.setEnabled(True)
            self.test_ch1_btn.setEnabled(True)
            self.test_ch2_btn.setEnabled(True)
            
            self.add_log(f"✅ TCP соединение установлено с {ip}", "success")
            self.add_log(f"💡 Теперь можно отправлять команды, читать/записывать EEPROM", "info")
            self.add_log("═" * 50, "info")
            
            # Автоматическое чтение IP УС после подключения
            if AUTO_READ_US_IPS:
                self.logger.log_config("Автоматическое чтение параметров УС...", "info")
                QTimer.singleShot(500, self.read_from_us)  # Задержка 0.5сек
        else:
            self.is_connected_to_us = False
            self.connect_us_btn.setText("🔌 Подключиться")
            self.connect_us_btn.setStyleSheet("background-color: #0078D4; color: white; font-weight: bold; padding: 6px; font-size: 11px;")
            self.add_log("❌ Не удалось подключиться ни к одному IP из списка", "error")
            self.add_log("💡 Проверьте: доступность УС, правильность IP, сеть", "warning")
            self.add_log("═" * 50, "info")
    
    def disconnect_from_us(self):
        """Отключение от УС"""
        # Автовыключение теста при отключении
        if self.test_ch1_active and self.us_connection:
            self.us_connection.send_command(bytes([0xA3, 0x02]))
            self.test_ch1_active = False
        if self.test_ch2_active and self.us_connection:
            self.us_connection.send_command(bytes([0xA3, 0x04]))
            self.test_ch2_active = False

        if self.us_connection:
            self.us_connection.disconnect()

        self.is_connected_to_us = False
        self.connect_us_btn.setText("🔌 Подключиться")
        self.connect_us_btn.setStyleSheet("background-color: #0078D4; color: white; font-weight: bold; padding: 6px; font-size: 11px;")

        # Деактивируем кнопки
        self.send_to_us_btn.setEnabled(False)
        self.save_eeprom_btn.setEnabled(False)
        self.read_from_us_btn.setEnabled(False)
        self.update_fields_btn.setEnabled(False)
        self.clear_eeprom_btn.setEnabled(False)
        self.test_ch1_btn.setEnabled(False)
        self.test_ch2_btn.setEnabled(False)

        # Сброс визуального состояния кнопок теста
        self.test_ch1_btn.setStyleSheet("background-color: #4CAF50; color: white; font-weight: bold; padding: 4px; font-size: 9px;")
        self.test_ch2_btn.setStyleSheet("background-color: #4CAF50; color: white; font-weight: bold; padding: 4px; font-size: 9px;")
    
    def update_us_status(self, text, color):
        """Обновление статуса подключения"""
        self.us_status_label.setText(text)
        self.us_status_label.setStyleSheet(f"color: {color}; font-weight: bold; font-size: 11px;")
    
    def send_commands_to_us(self):
        """Отправка выбранных команд в УС"""
        if not self.is_connected_to_us or not self.us_connection:
            self.add_log("❌ Нет подключения к УС", "error")
            return
        
        self.add_log("=" * 50, "info")
        self.add_log("📤 Начало отправки команд в УС...", "info")
        
        # Собираем данные из полей
        commands_to_send = []
        
        # IP ВУС канал 1 (команда A1 05)
        if self.cmd_vus1_check.isChecked():
            ip_str = self.ip_vus_adj1_edit.text().strip()
            ip_bytes = self.ip_to_bytes(ip_str)
            if ip_bytes:
                cmd = bytes([0xA1, 0x05]) + ip_bytes
                commands_to_send.append(("IP ВУС канал 1", cmd, ip_str))
        
        # IP ВУС канал 2 (команда A1 06)
        if self.cmd_vus2_check.isChecked():
            ip_str = self.ip_vus_adj2_edit.text().strip()
            ip_bytes = self.ip_to_bytes(ip_str)
            if ip_bytes:
                cmd = bytes([0xA1, 0x06]) + ip_bytes
                commands_to_send.append(("IP ВУС канал 2", cmd, ip_str))
        
        # Порт UDP канал 1 (команда A1 07)
        if self.cmd_port1_check.isChecked():
            port = self.port_us1_spin.value()
            port_bytes = struct.pack('>H', port)  # big-endian
            cmd = bytes([0xA1, 0x07]) + port_bytes
            commands_to_send.append(("Порт UDP канал 1", cmd, str(port)))
        
        # Порт UDP канал 2 (команда A1 08)
        if self.cmd_port2_check.isChecked():
            port = self.port_us2_spin.value()
            port_bytes = struct.pack('>H', port)  # big-endian
            cmd = bytes([0xA1, 0x08]) + port_bytes
            commands_to_send.append(("Порт UDP канал 2", cmd, str(port)))
        
        # Маска подсети (команда A1 03)
        if self.cmd_mask_check.isChecked():
            mask_str = self.subnet_edit.text().strip()
            mask_bytes = self.ip_to_bytes(mask_str)
            if mask_bytes:
                cmd = bytes([0xA1, 0x03]) + mask_bytes
                commands_to_send.append(("Маска подсети", cmd, mask_str))
        
        # Шлюз (команда A1 04)
        if self.cmd_gateway_check.isChecked():
            gw_str = self.gateway_edit.text().strip()
            gw_bytes = self.ip_to_bytes(gw_str)
            if gw_bytes:
                cmd = bytes([0xA1, 0x04]) + gw_bytes
                commands_to_send.append(("Шлюз", cmd, gw_str))
        
        # IP УС переменный 1 (команда A1 01)
        if self.cmd_ip_us1_check.isChecked():
            ip_str = self.ip_us_adj1_edit.text().strip()
            ip_bytes = self.ip_to_bytes(ip_str)
            if ip_bytes:
                cmd = bytes([0xA1, 0x01]) + ip_bytes
                commands_to_send.append(("IP УС переменный 1", cmd, ip_str))
        
        # IP УС переменный 2 (команда A1 02)
        if self.cmd_ip_us2_check.isChecked():
            ip_str = self.ip_us_adj2_edit.text().strip()
            ip_bytes = self.ip_to_bytes(ip_str)
            if ip_bytes:
                cmd = bytes([0xA1, 0x02]) + ip_bytes
                commands_to_send.append(("IP УС переменный 2", cmd, ip_str))
        
        if not commands_to_send:
            self.add_log("⚠️ Не выбрано ни одной команды", "warning")
            self.add_log("=" * 50, "info")
            return
        
        # Отправляем все команды
        self.add_log(f"📋 Отправка {len(commands_to_send)} команд...", "info")
        success_count = 0
        
        for name, cmd, value in commands_to_send:
            hex_cmd = ' '.join([f'{b:02X}' for b in cmd])
            self.add_log(f"📤 {name}: {value} → [{hex_cmd}]", "info")
            
            if self.us_connection.send_command(cmd):
                success_count += 1
                time.sleep(0.1)  # Небольшая задержка между командами
            else:
                self.add_log(f"❌ Ошибка отправки: {name}", "error")
        
        self.add_log(f"✓ Отправлено {success_count}/{len(commands_to_send)} команд", "success")
        self.add_log("=" * 50, "info")
    
    def ip_to_bytes(self, ip_str):
        """Конвертация IP строки в 4 байта"""
        try:
            parts = ip_str.split('.')
            if len(parts) != 4:
                self.add_log(f"❌ Неверный формат IP: {ip_str}", "error")
                return None
            bytes_list = [int(p) for p in parts]
            if any(b < 0 or b > 255 for b in bytes_list):
                self.add_log(f"❌ Неверные октеты IP: {ip_str}", "error")
                return None
            return bytes(bytes_list)
        except ValueError:
            self.add_log(f"❌ Ошибка парсинга IP: {ip_str}", "error")
            return None
    
    def save_to_eeprom(self):
        """Сохранение в EEPROM (команда A1 09)"""
        if not self.is_connected_to_us or not self.us_connection:
            self.add_log("❌ Нет подключения к УС", "error")
            return
        
        self.add_log("💾 Сохранение в EEPROM...", "info")
        
        # Команда A1 09
        command = bytes([0xA1, 0x09])
        if self.us_connection.send_command(command):
            self.add_log("✓ Команда сохранения отправлена", "success")
        else:
            self.add_log("❌ Ошибка отправки команды", "error")
    
    def read_from_us(self):
        """Чтение параметров из УС (команда A6 01)"""
        if not self.is_connected_to_us or not self.us_connection:
            self.add_log("❌ Нет подключения к УС", "error")
            return
        
        self.add_log("📥 Чтение параметров из УС...", "info")
        
        # Команда A6 01
        command = bytes([0xA6, 0x01])
        if self.us_connection.send_command(command):
            # Получаем ответ (размер побольше для заголовков)
            data = self.us_connection.receive_data(size=1500)
            if data and len(data) >= 28:
                self.parse_us_parameters(data)
            else:
                self.add_log("❌ Не получен корректный ответ от УС", "error")
        else:
            self.add_log("❌ Ошибка отправки команды", "error")
    
    def parse_us_parameters(self, data):
        """Парсинг параметров из ответа УС (28 байт payload)"""
        try:
            # Ответ приходит как чистый TCP payload (без заголовков Ethernet/IP/TCP)
            # так как socket.recv() даёт только данные приложения
            
            if len(data) < 28:
                self.add_log(f"❌ Недостаточно данных: {len(data)} байт (нужно 28)", "error")
                return
            
            # Парсим первые 28 байт
            payload = data[:28]
            
            # IP адреса (4 байта каждый, big-endian)
            ip_us_1 = '.'.join([str(b) for b in payload[0:4]])
            ip_us_2 = '.'.join([str(b) for b in payload[4:8]])
            ip_vus_1 = '.'.join([str(b) for b in payload[8:12]])
            ip_vus_2 = '.'.join([str(b) for b in payload[12:16]])
            ip_gateway = '.'.join([str(b) for b in payload[16:20]])
            
            # Порты UDP (2 байта каждый, big-endian)
            port_udp_1 = struct.unpack('>H', payload[20:22])[0]
            port_udp_2 = struct.unpack('>H', payload[22:24])[0]
            
            # Выводим в лог
            self.add_log("=" * 50, "info")
            self.add_log("📊 ПАРАМЕТРЫ ИЗ УС:", "success")
            self.add_log(f"  IP УС канал 1:    {ip_us_1}", "info")
            self.add_log(f"  IP УС канал 2:    {ip_us_2}", "info")
            self.add_log(f"  IP ВУС канал 1:   {ip_vus_1}", "info")
            self.add_log(f"  IP ВУС канал 2:   {ip_vus_2}", "info")
            self.add_log(f"  IP шлюз:          {ip_gateway}", "info")
            self.add_log(f"  Порт UDP 1:       {port_udp_1}", "info")
            self.add_log(f"  Порт UDP 2:       {port_udp_2}", "info")
            self.add_log("=" * 50, "info")
            
            # Сохраняем для update_fields_from_us
            self.last_read_params = {
                'ip_us_1': ip_us_1,
                'ip_us_2': ip_us_2,
                'ip_vus_1': ip_vus_1,
                'ip_vus_2': ip_vus_2,
                'ip_gateway': ip_gateway,
                'port_udp_1': port_udp_1,
                'port_udp_2': port_udp_2
            }
            
            # V3: Сохраняем отдельно реальные IP УС
            self.us_real_ips = {
                'ip_us_1': ip_us_1,
                'ip_us_2': ip_us_2
            }
            
            # V3: Отображаем в GUI
            if hasattr(self, 'us_real_ips_label'):
                self.us_real_ips_label.setText(
                    f"📊 Реальные IP УС: {ip_us_1}, {ip_us_2}"
                )
            
            
        except Exception as e:
            self.add_log(f"❌ Ошибка парсинга: {e}", "error")
            # Выведем hex для отладки
            hex_str = ' '.join([f'{b:02X}' for b in data[:50]])
            self.add_log(f"📊 Данные (hex): {hex_str}", "info")
    
    def update_fields_from_us(self):
        """Обновление полей GUI из УС (V4: + обновление display и dropdown)"""
        if not self.is_connected_to_us or not self.us_connection:
            self.add_log("❌ Нет подключения к УС", "error")
            return
        
        self.add_log("🔄 Обновление полей из УС...", "info")
        self.read_from_us()
        
        # Если прочитали - заполняем поля
        if hasattr(self, 'last_read_params') and self.last_read_params:
            params = self.last_read_params
            
            # Настраиваемые параметры
            self.ip_us_adj1_edit.setText(params['ip_us_1'])
            self.ip_us_adj2_edit.setText(params['ip_us_2'])
            self.ip_vus_adj1_edit.setText(params['ip_vus_1'])
            self.ip_vus_adj2_edit.setText(params['ip_vus_2'])
            self.port_us1_spin.setValue(params['port_udp_1'])
            self.port_us2_spin.setValue(params['port_udp_2'])
            self.gateway_edit.setText(params['ip_gateway'])
            
            # V4: Обновить display реальных IP
            self.us_real_ips = params
            self.update_real_ips_display()
            
            # V4: Обновить dropdown если включен auto-mode
            if self.auto_use_real_ips_check.isChecked():
                self.auto_update_dropdown_with_real_ips()
            
            self.add_log("✓ Поля обновлены из УС", "success")
    
    def clear_eeprom(self):
        """Очистка EEPROM УС (команда A1 0A)"""
        if not self.is_connected_to_us or not self.us_connection:
            self.add_log("❌ Нет подключения к УС", "error")
            return
        
        # Диалог подтверждения
        reply = QMessageBox.question(
            self,
            'Подтверждение',
            '⚠️ ВНИМАНИЕ!\n\nОчистить EEPROM УС?\nВсе сохранённые настройки будут удалены!',
            QMessageBox.Yes | QMessageBox.No,
            QMessageBox.No
        )
        
        if reply == QMessageBox.Yes:
            self.add_log("🗑️ Очистка EEPROM...", "warning")
            
            # Команда A1 0A
            command = bytes([0xA1, 0x0A])
            if self.us_connection.send_command(command):
                self.add_log("✓ Команда очистки отправлена", "success")
            else:
                self.add_log("❌ Ошибка отправки команды", "error")
        else:
            self.add_log("ℹ️ Очистка EEPROM отменена", "info")
    
    def toggle_test_ch1(self):
        """Включение/выключение теста канала 1"""
        if not self.is_connected_to_us or not self.us_connection:
            self.add_log("Нет подключения к УС", "error")
            return

        if self.test_ch1_active:
            # Выключаем тест: команда A3 02
            cmd = bytes([0xA3, 0x02])
            if self.us_connection.send_command(cmd):
                self.test_ch1_active = False
                self.test_ch1_btn.setStyleSheet("background-color: #4CAF50; color: white; font-weight: bold; padding: 4px; font-size: 9px;")
                self.add_log("Тест канала 1 ВЫКЛЮЧЕН", "info")
            else:
                self.add_log("Ошибка отправки команды выключения теста канала 1", "error")
        else:
            # Включаем тест: команда A3 01, clock=0x01 (12MHz)
            cmd = bytes([0xA3, 0x01, 0x01])
            if self.us_connection.send_command(cmd):
                self.test_ch1_active = True
                self.test_ch1_btn.setStyleSheet("background-color: #CC0000; color: white; font-weight: bold; padding: 4px; font-size: 9px;")
                self.add_log("Тест канала 1 ВКЛЮЧЕН (12 MHz)", "success")
            else:
                self.add_log("Ошибка отправки команды включения теста канала 1", "error")

    def toggle_test_ch2(self):
        """Включение/выключение теста канала 2"""
        if not self.is_connected_to_us or not self.us_connection:
            self.add_log("Нет подключения к УС", "error")
            return

        if self.test_ch2_active:
            # Выключаем тест: команда A3 04
            cmd = bytes([0xA3, 0x04])
            if self.us_connection.send_command(cmd):
                self.test_ch2_active = False
                self.test_ch2_btn.setStyleSheet("background-color: #4CAF50; color: white; font-weight: bold; padding: 4px; font-size: 9px;")
                self.add_log("Тест канала 2 ВЫКЛЮЧЕН", "info")
            else:
                self.add_log("Ошибка отправки команды выключения теста канала 2", "error")
        else:
            # Включаем тест: команда A3 03, clock=0x01 (12MHz)
            cmd = bytes([0xA3, 0x03, 0x01])
            if self.us_connection.send_command(cmd):
                self.test_ch2_active = True
                self.test_ch2_btn.setStyleSheet("background-color: #CC0000; color: white; font-weight: bold; padding: 4px; font-size: 9px;")
                self.add_log("Тест канала 2 ВКЛЮЧЕН (12 MHz)", "success")
            else:
                self.add_log("Ошибка отправки команды включения теста канала 2", "error")

    # ========== КОНЕЦ МЕТОДОВ ДЛЯ УС ==========
    
    def update_packet_counts(self, ch1_count, ch2_count):
        """Обновление счётчиков пакетов реальными значениями"""
        # Обновляем текст в прогресс-барах
        if hasattr(self, 'ch1_progress_label'):
            size_mb = ch1_count * 1024 / (1024 * 1024)
            self.ch1_progress_label.setText(f"{ch1_count:,} пакетов | {size_mb:.1f} МБ")
        
        if hasattr(self, 'ch2_progress_label'):
            size_mb = ch2_count * 1024 / (1024 * 1024)
            self.ch2_progress_label.setText(f"{ch2_count:,} пакетов | {size_mb:.1f} МБ")
        
        self.add_log(f"✓ Обновлены счётчики: Канал 1 = {ch1_count:,}, Канал 2 = {ch2_count:,}", "success")
    
    def show_help(self):
        """Справка"""
        help_text = """
<h2>Справка по использованию</h2>

<h3>1. Настройка</h3>
<ul>
<li>Выберите сетевой интерфейс из списка</li>
<li>Укажите IP адреса источников (Altera FPGA)</li>
<li>Проверьте порты UDP (по умолчанию 30001, 30002)</li>
<li>Выберите папку для сохранения результатов</li>
</ul>

<h3>2. Захват</h3>
<ul>
<li>Нажмите "НАЧАТЬ ЗАХВАТ"</li>
<li>Отправьте данные с устройства</li>
<li>Следите за статистикой в реальном времени</li>
<li>Нажмите "ОСТАНОВИТЬ" когда закончите</li>
</ul>

<h3>3. Конвертация</h3>
<ul>
<li>После захвата запустится автоматическая конвертация</li>
<li>Или используйте "КОНВЕРТИРОВАТЬ" для ручной обработки</li>
<li>Результат: BMP изображения в папке received_images/</li>
</ul>

<h3>Требования:</h3>
<ul>
<li>Программа должна запускаться с правами root (sudo)</li>
<li>Установлены: tcpdump, python3, scapy</li>
</ul>
        """
        
        msg = QMessageBox(self)
        msg.setWindowTitle("Справка")
        msg.setTextFormat(Qt.RichText)
        msg.setText(help_text)
        msg.exec_()
    
    def show_about(self):
        """О программе"""
        about_text = """
<h2>UDP Capture & Image Converter</h2>
<p><b>Версия:</b> 2.0</p>
<p><b>Описание:</b> Приложение для захвата UDP пакетов и конвертации в BMP изображения</p>

<h3>Возможности:</h3>
<ul>
<li>Захват UDP пакетов с помощью tcpdump</li>
<li>Автоматическая дефрагментация IP пакетов</li>
<li>Конвертация PCAP в бинарные файлы</li>
<li>Создание BMP изображений (32000 пикселей ширина)</li>
<li>Статистика в реальном времени</li>
<li>Dropdown выбор IP для TCP подключения</li>
<li>Автоматическое использование реальных IP УС</li>
<li>Автосохранение конфигурации</li>
</ul>

<p><b>Автор:</b> UDP Capture Tool Team</p>
<p><b>Год:</b> 2024-2025</p>
        """
        
        msg = QMessageBox(self)
        msg.setWindowTitle("О программе")
        msg.setTextFormat(Qt.RichText)
        msg.setText(about_text)
        msg.exec_()
    
    # ========================================================================
    # V4: НОВЫЕ МЕТОДЫ ДЛЯ DROPDOWN IP И КОНФИГУРАЦИИ
    # ========================================================================
    
    def _get_ip_for_dropdown_index(self, index):
        """Получить IP из поля ввода по индексу dropdown"""
        fields = [
            self.ip_us1_edit,      # 0: IP УС 1 Пост.
            self.ip_us2_edit,      # 1: IP УС 2 Пост.
            self.ip_us_adj1_edit,  # 2: IP УС 1 Перем.
            self.ip_us_adj2_edit,  # 3: IP УС 2 Перем.
        ]
        if 0 <= index < len(fields):
            return fields[index].text().strip()
        return ""

    def update_ip_selection_labels(self):
        """Обновить метки в dropdown при изменении полей IP"""
        if not hasattr(self, 'ip_selection_list'):
            return
        labels = ["IP УС 1 Пост.", "IP УС 2 Пост.", "IP УС 1 Перем.", "IP УС 2 Перем."]
        for i in range(self.ip_selection_list.count()):
            item = self.ip_selection_list.item(i)
            if i < len(labels):
                ip = self._get_ip_for_dropdown_index(i)
                item.setText(f"{labels[i]} ({ip})" if ip else labels[i])

    def get_selected_ips_from_dropdown(self):
        """
        Получить выбранные IP из dropdown списка

        Returns:
            list: Список выбранных IP адресов
        """
        selected_ips = []
        for i in range(self.ip_selection_list.count()):
            item = self.ip_selection_list.item(i)
            if item.checkState() == Qt.Checked:
                ip = self._get_ip_for_dropdown_index(i)
                if ip:
                    selected_ips.append(ip)

        # Убираем дубликаты, сохраняя порядок
        seen = set()
        selected_ips = [x for x in selected_ips if not (x in seen or seen.add(x))]
        return selected_ips
    
    def validate_ip_address(self, ip):
        """
        Валидация IP адреса
        
        Args:
            ip: Строка с IP адресом
            
        Returns:
            tuple: (is_valid, error_message)
        """
        from network import TCPConnection
        return TCPConnection.validate_ip(ip)
    
    def update_real_ips_display(self):
        """Обновить отображение реальных IP УС в UI"""
        if self.us_real_ips:
            self.real_ip_us1_label.setText(f"IP УС 1: {self.us_real_ips.get('ip_us_1', '---')}")
            self.real_ip_us2_label.setText(f"IP УС 2: {self.us_real_ips.get('ip_us_2', '---')}")
            self.real_ip_vus1_label.setText(f"IP ВУС 1: {self.us_real_ips.get('ip_vus_1', '---')}")
            self.real_ip_vus2_label.setText(f"IP ВУС 2: {self.us_real_ips.get('ip_vus_2', '---')}")
            self.real_gateway_label.setText(f"Шлюз: {self.us_real_ips.get('ip_gateway', '---')}")
            
            # Подсветка несоответствия (если включено)
            if HIGHLIGHT_IP_MISMATCH:
                self._highlight_ip_mismatch()
        else:
            self.real_ip_us1_label.setText("IP УС 1: ---")
            self.real_ip_us2_label.setText("IP УС 2: ---")
            self.real_ip_vus1_label.setText("IP ВУС 1: ---")
            self.real_ip_vus2_label.setText("IP ВУС 2: ---")
            self.real_gateway_label.setText("Шлюз: ---")
    
    def _highlight_ip_mismatch(self):
        """Подсветить несоответствие реальных и выбранных IP"""
        if not self.us_real_ips:
            return
        
        selected_ips = self.get_selected_ips_from_dropdown()
        real_us_ips = [self.us_real_ips.get('ip_us_1', ''), self.us_real_ips.get('ip_us_2', '')]
        
        # Проверка совпадения
        mismatch = False
        for real_ip in real_us_ips:
            if real_ip and real_ip not in selected_ips:
                mismatch = True
                break
        
        if mismatch:
            style = "font-size: 8px; color: #FF6600; font-weight: bold;"
        else:
            style = "font-size: 8px; color: #0066CC;"
        
        self.real_ip_us1_label.setStyleSheet(style)
        self.real_ip_us2_label.setStyleSheet(style)
    
    def auto_update_dropdown_with_real_ips(self):
        """Обновить метки dropdown после чтения реальных IP УС"""
        self.update_ip_selection_labels()
    
    def load_config(self):
        """Загрузить конфигурацию из файла"""
        success, result = self.config_manager.load_config()
        
        if success:
            self.current_config = result
            self._apply_config_to_ui()
            if hasattr(self, 'logger'):
                self.logger.log_config(f"Конфигурация загружена из {self.config_manager.config_file}", "success")
        else:
            # Ошибка загрузки - использовать дефолт
            self.current_config = self.config_manager.get_default_config()
            if hasattr(self, 'logger'):
                self.logger.log_config(f"Ошибка загрузки: {result}. Используется конфигурация по умолчанию", "warning")
    
    def _apply_config_to_ui(self):
        """Применить загруженную конфигурацию к UI элементам"""
        if not self.current_config:
            return
        
        try:
            # Применить настройки после инициализации UI
            if hasattr(self, 'ip_selection_list'):
                # Установить выбранные пункты dropdown по индексам
                selected_indices = self.current_config['network'].get('selected_ip_indices', [0, 1, 2, 3])
                for i in range(self.ip_selection_list.count()):
                    item = self.ip_selection_list.item(i)
                    item.setCheckState(Qt.Checked if i in selected_indices else Qt.Unchecked)
                
                # Установить TCP порт
                tcp_port = self.current_config['network'].get('tcp_port', DEFAULT_TCP_PORT)
                self.tcp_port_spin.setValue(tcp_port)
                
                # Установить флаги авто-использования
                auto_use = self.current_config['network'].get('auto_use_real_ips', AUTO_USE_REAL_IPS)
                self.auto_use_real_ips_check.setChecked(auto_use)
            
            # Применить настраиваемые параметры УС
            adj = self.current_config['us_adjustable']
            if hasattr(self, 'ip_us_adj1_edit'):
                self.ip_us_adj1_edit.setText(adj.get('ip_us_1', DEFAULT_IP_US_ADJ1))
                self.ip_us_adj2_edit.setText(adj.get('ip_us_2', DEFAULT_IP_US_ADJ2))
                self.ip_vus_adj1_edit.setText(adj.get('ip_vus_1', DEFAULT_IP_VUS_ADJ1))
                self.ip_vus_adj2_edit.setText(adj.get('ip_vus_2', DEFAULT_IP_VUS_ADJ2))
                self.port_us1_spin.setValue(adj.get('port_udp_1', DEFAULT_PORT_US1))
                self.port_us2_spin.setValue(adj.get('port_udp_2', DEFAULT_PORT_US2))
            
            # Применить постоянные параметры УС
            perm = self.current_config['us_permanent']
            if hasattr(self, 'ip_us1_edit'):
                self.ip_us1_edit.setText(perm.get('ip_us_1', DEFAULT_IP_US_PERM1))
                self.ip_us2_edit.setText(perm.get('ip_us_2', DEFAULT_IP_US_PERM2))
                self.ip_vus1_edit.setText(perm.get('ip_vus_1', DEFAULT_IP_VUS_PERM1))
                self.ip_vus2_edit.setText(perm.get('ip_vus_2', DEFAULT_IP_VUS_PERM2))
                self.subnet_edit.setText(perm.get('subnet_mask', DEFAULT_SUBNET_MASK))
                self.gateway_edit.setText(perm.get('gateway', DEFAULT_GATEWAY))
            
            # Применить настройки захвата
            capture = self.current_config['capture']
            if hasattr(self, 'folder_edit'):
                self.folder_edit.setText(capture.get('output_dir', DEFAULT_OUTPUT_DIR))
            
            # Применить кэш реальных IP УС
            real_ips = self.current_config.get('real_us_ips', {})
            if real_ips.get('last_read'):
                self.us_real_ips = real_ips
                self.update_real_ips_display()
                
        except Exception as e:
            if hasattr(self, 'logger'):
                self.logger.log_config(f"Ошибка применения конфигурации: {e}", "error")
    
    def save_config(self):
        """Сохранить текущую конфигурацию"""
        if not self.current_config:
            self.current_config = self.config_manager.get_default_config()
        
        # Обновить конфигурацию из UI
        self._update_config_from_ui()
        
        # Сохранить
        success, message = self.config_manager.save_config(self.current_config)
        
        if success:
            self.logger.log_config(message, "success")
        else:
            self.logger.log_config(message, "error")
        
        return success
    
    def _update_config_from_ui(self):
        """Обновить конфигурацию из текущих значений UI"""
        if not self.current_config:
            return
        
        try:
            # Сетевые настройки
            self.current_config['network']['selected_ip_indices'] = [
                i for i in range(self.ip_selection_list.count())
                if self.ip_selection_list.item(i).checkState() == Qt.Checked
            ]
            self.current_config['network']['tcp_port'] = self.tcp_port_spin.value()
            self.current_config['network']['auto_use_real_ips'] = self.auto_use_real_ips_check.isChecked()
            
            # Настраиваемые параметры УС
            self.current_config['us_adjustable'] = {
                'ip_us_1': self.ip_us_adj1_edit.text(),
                'ip_us_2': self.ip_us_adj2_edit.text(),
                'ip_vus_1': self.ip_vus_adj1_edit.text(),
                'ip_vus_2': self.ip_vus_adj2_edit.text(),
                'port_udp_1': self.port_us1_spin.value(),
                'port_udp_2': self.port_us2_spin.value(),
            }
            
            # Постоянные параметры УС
            self.current_config['us_permanent'] = {
                'ip_us_1': self.ip_us1_edit.text(),
                'ip_us_2': self.ip_us2_edit.text(),
                'ip_vus_1': self.ip_vus1_edit.text(),
                'ip_vus_2': self.ip_vus2_edit.text(),
                'subnet_mask': self.subnet_edit.text(),
                'gateway': self.gateway_edit.text(),
            }
            
            # Настройки захвата
            self.current_config['capture']['output_dir'] = self.folder_edit.text()
            
            # Реальные IP УС (если есть)
            if self.us_real_ips:
                self.current_config['real_us_ips'] = self.us_real_ips
                
        except Exception as e:
            self.logger.log_config(f"Ошибка обновления конфигурации: {e}", "error")
    
    def auto_save_config(self):
        """Автосохранение конфигурации (вызывается таймером)"""
        if not self.current_config:
            return

        self._update_config_from_ui()
        self.config_manager.auto_save_if_needed(self.current_config)

    # ============================================================
    # NIC ДИАГНОСТИКА И ОПТИМИЗАЦИЯ
    # ============================================================

    def auto_check_nic(self):
        """Автоматическая проверка NIC при запуске (без вывода в лог)"""
        # Пропускаем на Windows
        import platform
        if platform.system() == 'Windows':
            self.nic_status_label.setText("NIC: ℹ️ Диагностика недоступна в Windows")
            self.nic_status_label.setStyleSheet("color: gray; font-size: 10px;")
            return

        interface = self.iface_combo.currentText()
        if not interface:
            return

        try:
            self.nic_check_result = quick_check_nic(interface)

            if self.nic_check_result['status'] == 'ok':
                self.nic_status_label.setText("NIC: ✅ Оптимально настроен")
                self.nic_status_label.setStyleSheet("color: green; font-size: 10px;")
            elif self.nic_check_result['status'] == 'warning':
                self.nic_status_label.setText(f"NIC: ⚠️ Требуется оптимизация ({len(self.nic_check_result['issues'])} проблем)")
                self.nic_status_label.setStyleSheet("color: orange; font-size: 10px; font-weight: bold;")
            elif self.nic_check_result['status'] == 'info':
                self.nic_status_label.setText(f"NIC: ℹ️ Можно улучшить ({len(self.nic_check_result['issues'])} рекомендаций)")
                self.nic_status_label.setStyleSheet("color: blue; font-size: 10px;")

        except Exception as e:
            self.nic_status_label.setText(f"NIC: ❌ Ошибка проверки")
            self.nic_status_label.setStyleSheet("color: red; font-size: 10px;")

    def diagnose_nic(self):
        """Диагностика NIC с выводом подробной информации"""
        # Недоступно на Windows
        import platform
        if platform.system() == 'Windows':
            QMessageBox.information(
                self,
                "Недоступно",
                "Функция диагностики NIC доступна только в Linux.\n\n"
                "В Windows dumpcap автоматически использует оптимальные настройки."
            )
            return

        interface = self.iface_combo.currentText()
        if not interface:
            QMessageBox.warning(self, "Ошибка", "Выберите сетевой интерфейс")
            return

        try:
            self.add_log(f"🔍 Диагностика NIC: {interface}...", "info")

            self.nic_optimizer = NICOptimizer(interface)
            diagnostics = self.nic_optimizer.diagnose()

            # Вывод резюме в лог
            summary = self.nic_optimizer.get_summary_text()
            self.add_log("\n" + summary, "info")

            # Обновление статус-лейбла
            self.nic_check_result = {
                'status': diagnostics['status'],
                'needs_optimization': len(self.nic_optimizer.recommendations) > 0,
                'issues': self.nic_optimizer.recommendations
            }
            self.auto_check_nic()

            # Предложить оптимизацию если есть рекомендации
            if len(self.nic_optimizer.recommendations) > 0:
                issues_text = "\n".join([f"• {r['issue']}" for r in self.nic_optimizer.recommendations[:3]])
                if len(self.nic_optimizer.recommendations) > 3:
                    issues_text += f"\n... и ещё {len(self.nic_optimizer.recommendations) - 3}"

                reply = QMessageBox.question(
                    self,
                    "Оптимизация NIC",
                    f"Обнаружено {len(self.nic_optimizer.recommendations)} рекомендаций:\n\n{issues_text}\n\n"
                    f"Применить автоматическую оптимизацию?\n(Требуются права root)",
                    QMessageBox.Yes | QMessageBox.No,
                    QMessageBox.Yes
                )

                if reply == QMessageBox.Yes:
                    self.optimize_nic()

        except Exception as e:
            self.add_log(f"❌ Ошибка диагностики: {str(e)}", "error")
            QMessageBox.critical(self, "Ошибка", f"Ошибка диагностики NIC:\n{str(e)}")

    def optimize_nic(self):
        """Оптимизация NIC (применение рекомендаций)"""
        interface = self.iface_combo.currentText()
        if not interface:
            QMessageBox.warning(self, "Ошибка", "Выберите сетевой интерфейс")
            return

        # Проверка root прав (только для Linux)
        import platform
        if platform.system() != 'Windows' and os.geteuid() != 0:
            QMessageBox.warning(
                self,
                "Требуются права root",
                "Для оптимизации NIC требуются права суперпользователя.\n\n"
                "Запустите программу с sudo:\n"
                "sudo python3 udp_capture_gui.py"
            )
            return

        # NIC оптимизация недоступна в Windows
        if platform.system() == 'Windows':
            QMessageBox.information(
                self,
                "Недоступно",
                "Функция оптимизации NIC доступна только в Linux.\n\n"
                "В Windows dumpcap автоматически использует оптимальные настройки."
            )
            return

        try:
            self.add_log(f"⚡ Оптимизация NIC: {interface}...", "info")

            # Если диагностика не проводилась, сначала провести её
            if not self.nic_optimizer:
                self.nic_optimizer = NICOptimizer(interface)
                self.nic_optimizer.diagnose()

            # Применить оптимизации
            result = self.nic_optimizer.optimize()

            if result['success']:
                # Вывод успешных действий
                for msg in result['messages']:
                    self.add_log(msg, "success")

                # Повторная диагностика
                new_diag = self.nic_optimizer.diagnose()

                if new_diag['status'] == 'optimal':
                    self.add_log("✅ NIC оптимально настроен!", "success")
                    QMessageBox.information(
                        self,
                        "Успех",
                        "NIC успешно оптимизирован!\n\n"
                        "Рекомендуется перезапустить захват для применения всех настроек."
                    )
                else:
                    self.add_log(f"ℹ️ Оптимизация завершена. Статус: {new_diag['message']}", "info")

                # Обновить статус
                self.auto_check_nic()

            else:
                # Вывод успешных действий
                for msg in result['messages']:
                    self.add_log(msg, "warning")

                # Вывод ошибок
                for err in result['errors']:
                    self.add_log(err, "error")

                QMessageBox.warning(
                    self,
                    "Частичный успех",
                    f"Оптимизация выполнена частично.\n\n"
                    f"Успешно: {len(result['messages'])}\n"
                    f"Ошибок: {len(result['errors'])}\n\n"
                    f"Смотрите детали в логе."
                )

        except Exception as e:
            self.add_log(f"❌ Ошибка оптимизации: {str(e)}", "error")
            QMessageBox.critical(self, "Ошибка", f"Ошибка оптимизации NIC:\n{str(e)}")


