#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
CaptureWorker - Поток для захвата UDP пакетов с помощью ОДНОГО процесса dumpcap
Один процесс = 0% потерь (проверено: 302,923/302,923 пакетов)
Разделение на каналы по IP делается на этапе конвертации.
"""

import os
import time
import subprocess
import threading
import re
import platform
from PyQt5.QtCore import QObject, pyqtSignal


class CaptureWorker(QObject):
    """Поток для захвата пакетов (1 dumpcap процесс)"""
    log_signal = pyqtSignal(str, str)  # message, level (info/success/error/warning)
    stats_signal = pyqtSignal(dict)
    finished_signal = pyqtSignal(bool, str)  # success, message

    def __init__(self, interface, ch1_ips, ch2_ips, output_dir, dumpcap_path=None, chunk_size_mb=500):
        super().__init__()
        self.interface = interface
        self.ch1_ips = ch1_ips  # Список IP для канала 1
        self.ch2_ips = ch2_ips  # Список IP для канала 2
        # Объединяем все IP в один список (без дубликатов)
        seen = set()
        self.all_ips = []
        for ip in ch1_ips + ch2_ips:
            if ip not in seen:
                seen.add(ip)
                self.all_ips.append(ip)
        self.output_dir = output_dir
        self.dumpcap_path = dumpcap_path
        self.chunk_size_mb = chunk_size_mb
        self.running = False

        # Один процесс dumpcap
        self.process = None

        # Счётчики пакетов (из dumpcap stderr)
        self.total_packets = 0
        self.total_dropped = 0

        # Статистика сетевой карты (до/после)
        self.nic_stats_before = None
        self.nic_stats_after = None

    def _read_stderr(self):
        """Читает stderr от dumpcap и парсит статистику.
        Не прерывается при self.running=False — дочитывает до EOF,
        чтобы получить финальную статистику после terminate().
        """
        if not self.process:
            return

        try:
            for line in iter(self.process.stderr.readline, ''):
                line = line.strip()
                if not line:
                    continue

                # Логируем первые сообщения от dumpcap для отладки
                if self.total_packets == 0:
                    self.log_signal.emit(f"[dumpcap] {line}", "info")

                # Парсим: "Packets: 12345"
                match = re.search(r'Packets[:\s]+(\d+)', line, re.IGNORECASE)
                if match:
                    self.total_packets = int(match.group(1))

                # Парсим: "Packets dropped: 10"
                match_dropped = re.search(r'dropped[:\s]+(\d+)', line, re.IGNORECASE)
                if match_dropped:
                    self.total_dropped = int(match_dropped.group(1))

        except Exception as e:
            self.log_signal.emit(f"[stderr error] {e}", "warning")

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
        """Запуск захвата с 1 dumpcap процессом"""
        self.running = True

        # Один файл захвата
        pcap_file = os.path.join(self.output_dir, 'capture.pcap')

        # Удаляем старые файлы (включая ротированные части)
        import glob

        old_files = ['capture.pcap', 'capture_merged.pcap', 'ch1.bin', 'ch2.bin',
                     'capture_ch1.pcap', 'capture_ch2.pcap']
        for old_file in old_files:
            file_path = os.path.join(self.output_dir, old_file)
            if os.path.exists(file_path):
                try:
                    os.remove(file_path)
                    self.log_signal.emit(f"🗑️ Удален старый файл: {old_file}", "info")
                except Exception as e:
                    self.log_signal.emit(f"⚠ Не удалось удалить {old_file}: {e}", "warning")

        # Ротированные PCAP файлы
        for pattern in ['capture*.pcap*', 'capture_ch1*.pcap*', 'capture_ch2*.pcap*']:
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

        self.log_signal.emit("▶ Захват запущен (1 процесс dumpcap)...", "info")
        self.log_signal.emit(f"📡 IP источников: {', '.join(self.all_ips)}", "info")
        self.log_signal.emit(f"   Канал 1: {', '.join(self.ch1_ips)}", "info")
        self.log_signal.emit(f"   Канал 2: {', '.join(self.ch2_ips)}", "info")

        # Определяем команду в зависимости от ОС
        is_windows = platform.system() == 'Windows'

        # Рассчитываем размер чанка
        chunk_size_kb = self.chunk_size_mb * 1024  # для dumpcap (в КБ)

        # Построение фильтра: "src host IP1 and udp or src host IP2 and udp"
        # Без скобок — совместимость с Windows dumpcap
        # BPF приоритет: and > or, поэтому парсится как (src host X and udp) or (src host Y and udp)
        capture_filter = ' or '.join(f'src host {ip} and udp' for ip in self.all_ips)

        self.log_signal.emit(f"🔍 Фильтр: {capture_filter}", "info")

        if is_windows:
            self.log_signal.emit("🪟 Платформа: Windows (dumpcap)", "info")
            self.log_signal.emit(f"📦 Ротация PCAP: каждые {self.chunk_size_mb} MB", "info")
            dumpcap_cmd = self.dumpcap_path if self.dumpcap_path else 'dumpcap'

            cmd = [
                dumpcap_cmd, '-i', self.interface,
                '-B', '512',              # Буфер 512 МБ (было 100)
                '-b', f'filesize:{chunk_size_kb}',
                '-w', pcap_file,
                '-P',                     # pcap формат (легче чем pcapng)
                '-f', capture_filter
            ]
        else:
            self.log_signal.emit("🐧 Платформа: Linux (tcpdump)", "info")
            self.log_signal.emit(f"📦 Ротация PCAP: каждые {self.chunk_size_mb} MB", "info")

            cmd = [
                'tcpdump', '-i', self.interface,
                '-s', '0',
                '-C', str(self.chunk_size_mb),
                '-w', pcap_file,
                '-B', '2000000',
                capture_filter
            ]

        try:
            # Запускаем ОДИН процесс
            self.process = subprocess.Popen(
                cmd,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True
            )

            self.log_signal.emit("✓ Процесс dumpcap запущен", "success")

            # Поток для чтения stderr
            stderr_thread = threading.Thread(target=self._read_stderr, daemon=True)
            stderr_thread.start()

            # Мониторинг статистики
            start_time = time.time()
            last_log_time = 0

            while self.running:
                time.sleep(1)

                current_time = time.time()
                elapsed = current_time - start_time

                # Получаем размеры файлов (суммируем все части при ротации)
                import glob

                pcap_files = glob.glob(os.path.join(self.output_dir, 'capture*.pcap*'))
                total_size = sum(os.path.getsize(f) for f in pcap_files if os.path.exists(f))

                # Отправляем статистику (совместимость с GUI: packets_ch1 = total, ch2 = 0)
                stats = {
                    'packets_ch1': self.total_packets,
                    'packets_ch2': 0,
                    'size_ch1': total_size,
                    'size_ch2': 0,
                    'elapsed': elapsed,
                    'dropped': self.total_dropped,
                    'estimated': False
                }
                self.stats_signal.emit(stats)

                # Логируем каждые 10 секунд
                if current_time - last_log_time >= 10:
                    self.log_signal.emit(
                        f"📦 Пакетов: {self.total_packets:,} ({total_size:,} байт)",
                        "info"
                    )
                    last_log_time = current_time

            # Остановка процесса
            self.log_signal.emit("⏹ Остановка захвата...", "warning")

            if self.process:
                self.process.terminate()
                try:
                    self.process.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    self.process.kill()

            # Ждём завершения stderr потока (дочитает финальную статистику)
            stderr_thread.join(timeout=3)

            # Получаем финальные размеры файлов
            import glob

            pcap_files = glob.glob(os.path.join(self.output_dir, 'capture*.pcap*'))
            total_size = sum(os.path.getsize(f) for f in pcap_files if os.path.exists(f))

            self.log_signal.emit(f"📊 PCAP файлов: {len(pcap_files)}", "info")

            # Статистика NIC ПОСЛЕ захвата
            self.nic_stats_after = self._get_nic_stats(self.interface)

            # Логируем итоги
            self.log_signal.emit("═" * 50, "info")
            self.log_signal.emit("📊 ФИНАЛЬНАЯ СТАТИСТИКА", "success")
            self.log_signal.emit(f"  ├─ Пакетов: {self.total_packets:,} ({total_size:,} байт)", "success")
            self.log_signal.emit(f"  └─ Потеряно: {self.total_dropped:,}", "success" if self.total_dropped == 0 else "warning")

            if self.total_dropped > 0:
                self.log_signal.emit(
                    f"⚠ Потеряно пакетов: {self.total_dropped}",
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

            # Проверка результата
            if pcap_files:
                self.log_signal.emit(f"📦 Создано PCAP файлов: {len(pcap_files)}", "success")
                self.finished_signal.emit(True, self.output_dir)
            else:
                self.finished_signal.emit(False, "Не созданы файлы захвата")

        except Exception as e:
            self.log_signal.emit(f"❌ Ошибка захвата: {str(e)}", "error")
            self.finished_signal.emit(False, str(e))

    def stop(self):
        """Остановка захвата"""
        self.running = False
