#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
ConvertWorker - Поток для конвертации PCAP → BIN → BMP
v2: Поддержка множества PCAP файлов (chunk-режим)
"""

import os
import re
import glob
import struct
import subprocess
from PyQt5.QtCore import QObject, pyqtSignal


class ConvertWorker(QObject):
    """Поток для конвертации"""
    log_signal = pyqtSignal(str, str)
    progress_signal = pyqtSignal(int)
    finished_signal = pyqtSignal(bool, str)
    packets_count_signal = pyqtSignal(int, int)  # ch1_count, ch2_count
    
    def __init__(self, pcap_file_or_dir, output_dir=None):
        super().__init__()
        # Поддержка старого API (pcap_file, output_dir) и нового (output_dir)
        if output_dir is None:
            # Новый API: pcap_file_or_dir это output_dir
            self.output_dir = pcap_file_or_dir
            self.pcap_file = None
        else:
            # Старый API: pcap_file + output_dir
            self.pcap_file = pcap_file_or_dir
            self.output_dir = output_dir
        
    def run(self):
        """Конвертация PCAP → BIN → BMP"""
        try:
            self.log_signal.emit("🔄 Начата конвертация PCAP...", "info")
            self.progress_signal.emit(10)

            # Определяем команду python
            import sys
            import shutil

            # Если запущено как exe, нужно найти настоящий python
            if getattr(sys, 'frozen', False):
                # Ищем python.exe в системе
                python_cmd = shutil.which('python') or shutil.which('python3') or shutil.which('py')
                if not python_cmd:
                    self.log_signal.emit("❌ Python не найден в системе", "error")
                    self.finished_signal.emit(False, "Python не найден для запуска скриптов конвертации")
                    return
            else:
                # Запущено как Python скрипт
                python_cmd = sys.executable

            # Находим PCAP файлы
            # Новый режим: один capture.pcap (или capture_00001_*.pcap при ротации)
            # Старый режим: capture_ch1*.pcap + capture_ch2*.pcap
            pcap_pattern = os.path.join(self.output_dir, 'capture*.pcap*')
            all_pcap_files = sorted(glob.glob(pcap_pattern))

            self.log_signal.emit(f"📂 Найдено PCAP файлов: {len(all_pcap_files)}", "info")

            # Старый режим: один PCAP файл через аргумент
            if not all_pcap_files and self.pcap_file:
                self.log_signal.emit(f"📡 Режим: 1 PCAP файл ({self.pcap_file})", "info")
                all_pcap_files = [self.pcap_file]

            if not all_pcap_files:
                self.finished_signal.emit(False, "PCAP файлы не найдены")
                return

            # Определяем режим: раздельные каналы (ch1/ch2) или объединённый файл
            ch1_files = [f for f in all_pcap_files if 'capture_ch1' in os.path.basename(f)]
            ch2_files = [f for f in all_pcap_files if 'capture_ch2' in os.path.basename(f)]
            unified_files = [f for f in all_pcap_files if f not in ch1_files and f not in ch2_files]

            # Запуск convert_pcap_stream.py
            convert_script = os.path.join(self.output_dir, 'convert_pcap_stream.py')

            self.log_signal.emit(f"📂 Скрипт: {convert_script}", "info")

            if not os.path.exists(convert_script):
                self.finished_signal.emit(False, f"Скрипт не найден: {convert_script}")
                return

            # Удаляем старые BIN файлы перед обработкой (начинаем с чистого листа)
            ch1_bin = os.path.join(self.output_dir, 'ch1.bin')
            ch2_bin = os.path.join(self.output_dir, 'ch2.bin')
            for bin_file in [ch1_bin, ch2_bin]:
                if os.path.exists(bin_file):
                    try:
                        os.remove(bin_file)
                        self.log_signal.emit(f"🗑️ Удален старый файл: {os.path.basename(bin_file)}", "info")
                    except Exception as e:
                        self.log_signal.emit(f"⚠ Не удалось удалить {bin_file}: {e}", "warning")

            # Конвертируем PCAP файлы и собираем вывод
            all_output = []
            env = os.environ.copy()
            env['PYTHONIOENCODING'] = 'utf-8'

            if unified_files:
                # Новый режим: один файл, скрипт сам разделит по IP
                for i, pcap_file in enumerate(unified_files):
                    self.log_signal.emit(f"📦 [{i+1}/{len(unified_files)}]: {os.path.basename(pcap_file)}", "info")

                    cmd_args = [python_cmd, convert_script, pcap_file]
                    if i > 0:
                        cmd_args.append('--append')

                    result = subprocess.run(
                        cmd_args,
                        cwd=self.output_dir,
                        capture_output=True,
                        text=True,
                        timeout=300,
                        env=env
                    )

                    if result.stdout:
                        all_output.append(result.stdout)
                        for line in result.stdout.split('\n'):
                            if '.bin' in line and '✓' in line:
                                self.log_signal.emit(f"  {line.strip()}", "info")

                    if result.returncode != 0:
                        self.log_signal.emit(f"❌ Ошибка: {result.stderr}", "error")
                        self.finished_signal.emit(False, f"Ошибка конвертации: {result.stderr}")
                        return

                self.log_signal.emit(f"✓ Обработано: {len(unified_files)} PCAP файлов", "success")
            else:
                # Старый режим: раздельные ch1/ch2 файлы
                for i, pcap_file in enumerate(ch1_files):
                    self.log_signal.emit(f"📦 Ch1 [{i+1}/{len(ch1_files)}]: {os.path.basename(pcap_file)}", "info")

                    cmd_args = [python_cmd, convert_script, pcap_file, '--channel=1']
                    if i > 0:
                        cmd_args.append('--append')

                    result = subprocess.run(
                        cmd_args,
                        cwd=self.output_dir,
                        capture_output=True,
                        text=True,
                        timeout=300,
                        env=env
                    )

                    if result.stdout:
                        all_output.append(result.stdout)
                        for line in result.stdout.split('\n'):
                            if 'ch1.bin' in line and '✓' in line:
                                self.log_signal.emit(f"  {line.strip()}", "info")

                    if result.returncode != 0:
                        self.log_signal.emit(f"❌ Ошибка Ch1: {result.stderr}", "error")
                        self.finished_signal.emit(False, f"Ошибка конвертации Ch1: {result.stderr}")
                        return

                for i, pcap_file in enumerate(ch2_files):
                    self.log_signal.emit(f"📦 Ch2 [{i+1}/{len(ch2_files)}]: {os.path.basename(pcap_file)}", "info")

                    cmd_args = [python_cmd, convert_script, pcap_file, '--channel=2']
                    if i > 0:
                        cmd_args.append('--append')

                    result = subprocess.run(
                        cmd_args,
                        cwd=self.output_dir,
                        capture_output=True,
                        text=True,
                        timeout=300,
                        env=env
                    )

                    if result.stdout:
                        all_output.append(result.stdout)
                        for line in result.stdout.split('\n'):
                            if 'ch2.bin' in line and '✓' in line:
                                self.log_signal.emit(f"  {line.strip()}", "info")

                    if result.returncode != 0:
                        self.log_signal.emit(f"❌ Ошибка Ch2: {result.stderr}", "error")
                        self.finished_signal.emit(False, f"Ошибка конвертации Ch2: {result.stderr}")
                        return

                self.log_signal.emit(f"✓ Обработано: Ch1={len(ch1_files)}, Ch2={len(ch2_files)} PCAP файлов", "success")

            self.progress_signal.emit(50)

            # ========== ПАРСИНГ РЕАЛЬНОГО КОЛИЧЕСТВА ПАКЕТОВ ==========
            # Объединяем вывод от всех запусков
            output = '\n'.join(all_output) if all_output else ''
            
            ch1_count = 0
            ch2_count = 0
            ch1_ip_packets = 0
            ch2_ip_packets = 0
            ch1_fragments = 0.0
            ch2_fragments = 0.0
            
            # Парсим детальную статистику v6
            # Ищем блоки "Канал X (IP):"
            channel_blocks = re.finditer(
                r'Канал (\d+) \(([\d.]+)\):\s*'
                r'IP пакетов \(фрагментов\):\s*([\d,]+)\s*'
                r'Строк \(датаграмм\):\s*([\d,]+)\s*'
                r'Фрагментов на строку:\s*([\d.]+)',
                output,
                re.MULTILINE
            )
            
            for match in channel_blocks:
                channel = int(match.group(1))
                ip_packets = int(match.group(3).replace(',', ''))
                datagrams = int(match.group(4).replace(',', ''))
                frags_per_line = float(match.group(5))
                
                if channel == 1:
                    ch1_count = datagrams
                    ch1_ip_packets = ip_packets
                    ch1_fragments = frags_per_line
                elif channel == 2:
                    ch2_count = datagrams
                    ch2_ip_packets = ip_packets
                    ch2_fragments = frags_per_line
            
            # Если не нашли v6 формат, пробуем старый формат v4
            if ch1_count == 0 and ch2_count == 0:
                for match in re.finditer(r'Канал (\d+).*?Всего пакетов:\s*([\d,]+)', output, re.DOTALL):
                    channel = int(match.group(1))
                    count = int(match.group(2).replace(',', ''))
                    if channel == 1:
                        ch1_count = count
                    elif channel == 2:
                        ch2_count = count
            
            # Если не нашли в выводе, считаем из BIN файлов
            ch1_file = os.path.join(self.output_dir, 'ch1.bin')
            ch2_file = os.path.join(self.output_dir, 'ch2.bin')
            
            if ch1_count == 0 and os.path.exists(ch1_file):
                try:
                    with open(ch1_file, 'rb') as f:
                        while True:
                            ip_id = f.read(4)
                            if len(ip_id) < 4:
                                break
                            size = f.read(4)
                            if len(size) < 4:
                                break
                            data_len = struct.unpack('<I', size)[0]
                            f.read(data_len)
                            ch1_count += 1
                except:
                    pass
            
            if ch2_count == 0 and os.path.exists(ch2_file):
                try:
                    with open(ch2_file, 'rb') as f:
                        while True:
                            ip_id = f.read(4)
                            if len(ip_id) < 4:
                                break
                            size = f.read(4)
                            if len(size) < 4:
                                break
                            data_len = struct.unpack('<I', size)[0]
                            f.read(data_len)
                            ch2_count += 1
                except:
                    pass
            
            # Отправляем счётчики в GUI
            if ch1_count > 0 or ch2_count > 0:
                self.packets_count_signal.emit(ch1_count, ch2_count)
            
            self.log_signal.emit(f"✓ Канал 1: {ch1_count:,} строк, {ch1_ip_packets:,} IP пакетов, {ch1_fragments:.1f} фраг/строку", "info")
            self.log_signal.emit(f"✓ Канал 2: {ch2_count:,} строк, {ch2_ip_packets:,} IP пакетов, {ch2_fragments:.1f} фраг/строку", "info")
            
            self.progress_signal.emit(70)
            
            # Проверка наличия BIN файлов
            if not os.path.exists(ch1_file) and not os.path.exists(ch2_file):
                self.finished_signal.emit(False, "Не созданы BIN файлы")
                return
            
            self.log_signal.emit("🖼️ Конвертация в RAW...", "info")

            # Конвертация ch1.bin → RAW (стриминг, без загрузки в память)
            if os.path.exists(ch1_file):
                env = os.environ.copy()
                env['PYTHONIOENCODING'] = 'utf-8'

                result = subprocess.run(
                    [python_cmd, 'read_udp_log.py', 'ch1.bin'],
                    cwd=self.output_dir,
                    capture_output=True,
                    text=True,
                    timeout=3600,  # 1 час для больших файлов
                    env=env
                )
                if result.returncode == 0:
                    self.log_signal.emit("✓ Канал 1 → RAW", "success")
                else:
                    self.log_signal.emit(f"⚠ Ошибка RAW Ch1: {result.stderr}", "warning")

            self.progress_signal.emit(85)

            # Конвертация ch2.bin → RAW
            if os.path.exists(ch2_file):
                env = os.environ.copy()
                env['PYTHONIOENCODING'] = 'utf-8'

                result = subprocess.run(
                    [python_cmd, 'read_udp_log.py', 'ch2.bin'],
                    cwd=self.output_dir,
                    capture_output=True,
                    text=True,
                    timeout=3600,  # 1 час для больших файлов
                    env=env
                )
                if result.returncode == 0:
                    self.log_signal.emit("✓ Канал 2 → RAW", "success")
                else:
                    self.log_signal.emit(f"⚠ Ошибка RAW Ch2: {result.stderr}", "warning")

            self.progress_signal.emit(100)

            # Финальная проверка
            images_dir = os.path.join(self.output_dir, 'received_images')
            if os.path.exists(images_dir):
                raw_files = [f for f in os.listdir(images_dir) if f.endswith('.raw')]
                if raw_files:
                    self.log_signal.emit(f"✓ Создано {len(raw_files)} RAW файлов", "success")
                    self.finished_signal.emit(True, f"Создано {len(raw_files)} изображений")
                else:
                    self.finished_signal.emit(False, "RAW файлы не созданы")
            else:
                self.finished_signal.emit(False, "Папка с изображениями не создана")
                
        except subprocess.TimeoutExpired:
            self.log_signal.emit("❌ Таймаут конвертации", "error")
            self.finished_signal.emit(False, "Превышено время ожидания")
        except Exception as e:
            self.log_signal.emit(f"❌ Ошибка конвертации: {str(e)}", "error")
            self.finished_signal.emit(False, str(e))
