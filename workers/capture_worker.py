#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
CaptureWorker - Поток для захвата UDP пакетов с помощью 2 dumpcap процессов
НОВАЯ ВЕРСИЯ: запускает 2 отдельных dumpcap для каждого канала
Статистика берется напрямую из stderr dumpcap - БЕЗ парсинга PCAP!
"""

import os
import time
import subprocess
import threading
import re
import platform
from PyQt5.QtCore import QObject, pyqtSignal


class CaptureWorker(QObject):
    """Поток для захвата пакетов (2 dumpcap процесса)"""
    log_signal = pyqtSignal(str, str)  # message, level (info/success/error/warning)
    stats_signal = pyqtSignal(dict)
    finished_signal = pyqtSignal(bool, str)  # success, message

    def __init__(self, interface, ip1, ip2, output_dir, dumpcap_path=None, chunk_size_mb=500):
        super().__init__()
        self.interface = interface
        self.ip1 = ip1
        self.ip2 = ip2
        self.output_dir = output_dir
        self.dumpcap_path = dumpcap_path  # Путь к dumpcap для Windows
        self.chunk_size_mb = chunk_size_mb  # Размер чанка PCAP в MB (по умолчанию 500MB)
        self.running = False

        # ДВА процесса dumpcap (по одному на канал)
        self.process_ch1 = None
        self.process_ch2 = None

        # Счетчики пакетов (из dumpcap stderr)
        self.packets_ch1 = 0
        self.packets_ch2 = 0
        self.dropped_ch1 = 0
        self.dropped_ch2 = 0

        # Статистика сетевой карты (до/после)
        self.nic_stats_before = None
        self.nic_stats_after = None

    def _read_stderr_ch1(self):
        """Читает stderr от dumpcap канала 1 и парсит статистику"""
        if not self.process_ch1:
            return

        try:
            for line in iter(self.process_ch1.stderr.readline, ''):
                if not self.running:
                    break

                line = line.strip()
                if not line:
                    continue

                # Парсим: "Packets: 12345"
                match = re.search(r'Packets[:\s]+(\d+)', line, re.IGNORECASE)
                if match:
                    self.packets_ch1 = int(match.group(1))

                # Парсим: "Packets dropped: 10"
                match_dropped = re.search(r'dropped[:\s]+(\d+)', line, re.IGNORECASE)
                if match_dropped:
                    self.dropped_ch1 = int(match_dropped.group(1))

        except Exception:
            pass  # Игнорируем ошибки чтения

    def _read_stderr_ch2(self):
        """Читает stderr от dumpcap канала 2 и парсит статистику"""
        if not self.process_ch2:
            return

        try:
            for line in iter(self.process_ch2.stderr.readline, ''):
                if not self.running:
                    break

                line = line.strip()
                if not line:
                    continue

                # Парсим: "Packets: 12345"
                match = re.search(r'Packets[:\s]+(\d+)', line, re.IGNORECASE)
                if match:
                    self.packets_ch2 = int(match.group(1))

                # Парсим: "Packets dropped: 10"
                match_dropped = re.search(r'dropped[:\s]+(\d+)', line, re.IGNORECASE)
                if match_dropped:
                    self.dropped_ch2 = int(match_dropped.group(1))

        except Exception:
            pass  # Игнорируем ошибки чтения

    def _get_nic_stats(self, interface):
        """Получает статистику сетевой карты (только Linux)"""
        if platform.system() == 'Windows':
            return None

        try:
            result = subprocess.run(
                ['ip', '-s', '-s', 'link', 'show', interface],
                capture_output=True,
                text=True,
                timeout=2
            )

            if result.returncode != 0:
                return None

            output = result.stdout
            stats = {
                'rx_packets': 0,
                'rx_dropped': 0,
                'rx_errors': 0,
                'rx_overrun': 0
            }

            lines = output.split('\n')
            for i, line in enumerate(lines):
                if 'RX:' in line and 'bytes' in line:
                    if i + 1 < len(lines):
                        values = lines[i + 1].split()
                        if len(values) >= 4:
                            stats['rx_packets'] = int(values[1])
                            stats['rx_errors'] = int(values[2])
                            stats['rx_dropped'] = int(values[3])

                if 'RX errors:' in line:
                    if i + 1 < len(lines):
                        values = lines[i + 1].split()
                        if len(values) >= 5:
                            stats['rx_overrun'] = int(values[4])

            return stats

        except Exception:
            return None

    def run(self):
        """Запуск захвата с 2 dumpcap процессами"""
        self.running = True

        # Файлы для каждого канала
        pcap_ch1 = os.path.join(self.output_dir, 'capture_ch1.pcap')
        pcap_ch2 = os.path.join(self.output_dir, 'capture_ch2.pcap')

        # Удаляем старые файлы (включая ротированные части)
        import glob

        # Базовые файлы
        old_files = ['capture.pcap', 'capture_merged.pcap', 'ch1.bin', 'ch2.bin']
        for old_file in old_files:
            file_path = os.path.join(self.output_dir, old_file)
            if os.path.exists(file_path):
                try:
                    os.remove(file_path)
                    self.log_signal.emit(f"🗑️ Удален старый файл: {old_file}", "info")
                except Exception as e:
                    self.log_signal.emit(f"⚠ Не удалось удалить {old_file}: {e}", "warning")

        # Ротированные PCAP файлы (capture_ch1*.pcap*, capture_ch2*.pcap*)
        for pattern in ['capture_ch1*.pcap*', 'capture_ch2*.pcap*']:
            rotated_files = glob.glob(os.path.join(self.output_dir, pattern))
            for file_path in rotated_files:
                try:
                    os.remove(file_path)
                    self.log_signal.emit(f"🗑️ Удален: {os.path.basename(file_path)}", "info")
                except Exception as e:
                    self.log_signal.emit(f"⚠ Не удалось удалить {file_path}: {e}", "warning")

        self.log_signal.emit("✓ Интерфейс настроен", "success")

        # Статистика NIC ДО захвата
        self.nic_stats_before = self._get_nic_stats(self.interface)
        if self.nic_stats_before:
            self.log_signal.emit(
                f"📊 Статистика NIC (до): RX packets={self.nic_stats_before['rx_packets']:,}",
                "info"
            )

        self.log_signal.emit("▶ Захват запущен с 2 dumpcap процессами...", "info")
        self.log_signal.emit(f"📡 Канал 1: {self.ip1} → capture_ch1.pcap", "info")
        self.log_signal.emit(f"📡 Канал 2: {self.ip2} → capture_ch2.pcap", "info")

        # Определяем команду в зависимости от ОС
        is_windows = platform.system() == 'Windows'

        # Рассчитываем размер чанка для каждой утилиты
        chunk_size_kb = self.chunk_size_mb * 1024  # для dumpcap (в КБ)

        if is_windows:
            self.log_signal.emit("🪟 Платформа: Windows (dumpcap)", "info")
            self.log_signal.emit(f"📦 Ротация PCAP: каждые {self.chunk_size_mb} MB", "info")
            dumpcap_cmd = self.dumpcap_path if self.dumpcap_path else 'dumpcap'

            # Флаг -b filesize:XXXXX для ротации по размеру (в КБ)
            cmd_ch1 = [
                dumpcap_cmd, '-i', self.interface,
                '-B', '100',  # Буфер 100 МБ
                '-b', f'filesize:{chunk_size_kb}',  # Ротация по размеру
                '-w', pcap_ch1,
                '-f', f'src host {self.ip1} and udp'
            ]

            cmd_ch2 = [
                dumpcap_cmd, '-i', self.interface,
                '-B', '100',  # Буфер 100 МБ
                '-b', f'filesize:{chunk_size_kb}',  # Ротация по размеру
                '-w', pcap_ch2,
                '-f', f'src host {self.ip2} and udp'
            ]
        else:
            self.log_signal.emit("🐧 Платформа: Linux (tcpdump)", "info")
            self.log_signal.emit(f"📦 Ротация PCAP: каждые {self.chunk_size_mb} MB", "info")

            # Флаг -C SIZE для ротации по размеру (в МБ)
            cmd_ch1 = [
                'tcpdump', '-i', self.interface,
                '-s', '0',
                '-C', str(self.chunk_size_mb),  # Ротация по размеру (в МБ)
                '-w', pcap_ch1,
                '-B', '2000000',
                f'src host {self.ip1} and udp'
            ]

            cmd_ch2 = [
                'tcpdump', '-i', self.interface,
                '-s', '0',
                '-C', str(self.chunk_size_mb),  # Ротация по размеру (в МБ)
                '-w', pcap_ch2,
                '-B', '2000000',
                f'src host {self.ip2} and udp'
            ]

        try:
            # Запускаем ОБА процесса
            self.process_ch1 = subprocess.Popen(
                cmd_ch1,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True
            )

            self.process_ch2 = subprocess.Popen(
                cmd_ch2,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True
            )

            self.log_signal.emit("✓ Оба процесса dumpcap запущены", "success")

            # Запускаем потоки для чтения stderr
            stderr_thread_ch1 = threading.Thread(target=self._read_stderr_ch1, daemon=True)
            stderr_thread_ch2 = threading.Thread(target=self._read_stderr_ch2, daemon=True)

            stderr_thread_ch1.start()
            stderr_thread_ch2.start()

            # Мониторинг статистики
            start_time = time.time()
            last_log_time = 0

            while self.running:
                time.sleep(1)  # Обновление каждую секунду

                current_time = time.time()
                elapsed = current_time - start_time

                # Получаем размеры файлов (суммируем все части при ротации)
                import glob

                ch1_files = glob.glob(os.path.join(self.output_dir, 'capture_ch1*.pcap*'))
                ch2_files = glob.glob(os.path.join(self.output_dir, 'capture_ch2*.pcap*'))

                size_ch1 = sum(os.path.getsize(f) for f in ch1_files if os.path.exists(f))
                size_ch2 = sum(os.path.getsize(f) for f in ch2_files if os.path.exists(f))

                # Отправляем статистику
                stats = {
                    'packets_ch1': self.packets_ch1,
                    'packets_ch2': self.packets_ch2,
                    'size_ch1': size_ch1,
                    'size_ch2': size_ch2,
                    'elapsed': elapsed,
                    'dropped': self.dropped_ch1 + self.dropped_ch2,
                    'estimated': False  # РЕАЛЬНЫЕ данные из dumpcap!
                }
                self.stats_signal.emit(stats)

                # Логируем каждые 10 секунд
                if current_time - last_log_time >= 10:
                    total_packets = self.packets_ch1 + self.packets_ch2
                    total_size = size_ch1 + size_ch2
                    self.log_signal.emit(
                        f"📦 Ch1={self.packets_ch1:,}, Ch2={self.packets_ch2:,} | Всего: {total_packets:,} ({total_size:,} байт)",
                        "info"
                    )
                    last_log_time = current_time

            # Остановка ОБОИХ процессов
            self.log_signal.emit("⏹ Остановка захвата...", "warning")

            if self.process_ch1:
                self.process_ch1.terminate()
                try:
                    self.process_ch1.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    self.process_ch1.kill()

            if self.process_ch2:
                self.process_ch2.terminate()
                try:
                    self.process_ch2.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    self.process_ch2.kill()

            # Даем время потокам завершиться
            time.sleep(0.5)

            # Получаем финальные размеры файлов
            import glob

            ch1_files = glob.glob(os.path.join(self.output_dir, 'capture_ch1*.pcap*'))
            ch2_files = glob.glob(os.path.join(self.output_dir, 'capture_ch2*.pcap*'))

            size_ch1 = sum(os.path.getsize(f) for f in ch1_files if os.path.exists(f))
            size_ch2 = sum(os.path.getsize(f) for f in ch2_files if os.path.exists(f))

            self.log_signal.emit(f"📊 PCAP файлов: Ch1={len(ch1_files)}, Ch2={len(ch2_files)}", "info")

            # Статистика NIC ПОСЛЕ захвата
            self.nic_stats_after = self._get_nic_stats(self.interface)

            # Логируем итоги
            self.log_signal.emit("═" * 50, "info")
            self.log_signal.emit("📊 ФИНАЛЬНАЯ СТАТИСТИКА", "success")
            self.log_signal.emit(f"  ├─ Канал 1: {self.packets_ch1:,} пакетов ({size_ch1:,} байт)", "success")
            self.log_signal.emit(f"  ├─ Канал 2: {self.packets_ch2:,} пакетов ({size_ch2:,} байт)", "success")
            self.log_signal.emit(f"  └─ Всего: {self.packets_ch1 + self.packets_ch2:,} пакетов", "success")

            if self.dropped_ch1 > 0 or self.dropped_ch2 > 0:
                self.log_signal.emit(
                    f"⚠ Потеряно: Ch1={self.dropped_ch1}, Ch2={self.dropped_ch2}",
                    "warning"
                )

            # Статистика NIC
            if self.nic_stats_before and self.nic_stats_after:
                rx_diff = self.nic_stats_after['rx_packets'] - self.nic_stats_before['rx_packets']
                dropped_diff = self.nic_stats_after['rx_dropped'] - self.nic_stats_before['rx_dropped']

                self.log_signal.emit("─" * 50, "info")
                self.log_signal.emit(f"📡 NIC ({self.interface}): получено {rx_diff:,} пакетов", "info")
                if dropped_diff > 0:
                    self.log_signal.emit(f"⚠ NIC потеряно: {dropped_diff:,} пакетов", "warning")
                else:
                    self.log_signal.emit("✓ NIC потерь: 0 пакетов", "success")

            self.log_signal.emit("═" * 50, "info")

            # Проверка результата - ищем любые PCAP файлы для обоих каналов
            import glob

            ch1_files = glob.glob(os.path.join(self.output_dir, 'capture_ch1*.pcap*'))
            ch2_files = glob.glob(os.path.join(self.output_dir, 'capture_ch2*.pcap*'))

            if ch1_files and ch2_files:
                self.log_signal.emit(f"📦 Создано PCAP файлов: Ch1={len(ch1_files)}, Ch2={len(ch2_files)}", "success")
                # Возвращаем путь к папке (для convert)
                self.finished_signal.emit(True, self.output_dir)
            else:
                self.finished_signal.emit(False, "Не созданы файлы захвата")

        except Exception as e:
            self.log_signal.emit(f"❌ Ошибка захвата: {str(e)}", "error")
            self.finished_signal.emit(False, str(e))

    def stop(self):
        """Остановка захвата"""
        self.running = False
