#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Программа для чтения UDP лог-файлов и создания RAW изображений
Стриминговая версия - не загружает всё в память
Читает бинарные файлы, созданные C-кодом с логированием
"""

import struct
import os
from datetime import datetime


class UDPLogReaderStream:
    def __init__(self, image_width=33000):
        """
        Инициализация читателя логов (стриминговая версия)

        Args:
            image_width: Ширина изображения в байтах
        """
        self.image_width = image_width
        self.output_dir = None  # Будет установлено при обработке файла

    def set_output_dir(self, bin_file):
        """Устанавливает папку для сохранения рядом с входным файлом"""
        bin_dir = os.path.dirname(os.path.abspath(bin_file))
        self.output_dir = os.path.join(bin_dir, 'received_images')
        if not os.path.exists(self.output_dir):
            os.makedirs(self.output_dir)

    def build_index(self, bin_file):
        """
        Проход 1: Строим индекс записей без загрузки данных в память

        Returns:
            dict: {packet_id: (file_offset, data_length)}
            dict: статистика размеров
        """
        print(f"\n{'='*60}")
        print(f"Индексация файла: {bin_file}")
        print(f"{'='*60}\n")

        if not os.path.exists(bin_file):
            print(f"ОШИБКА: Файл не найден: {bin_file}")
            return None, None

        file_size = os.path.getsize(bin_file)
        print(f"Размер файла: {file_size:,} байт")

        index = {}  # {packet_id: (file_offset, data_length)}
        size_stats = {}  # {size: count}

        try:
            with open(bin_file, 'rb') as f:
                record_count = 0

                while True:
                    header_pos = f.tell()

                    # Читаем заголовок (8 байт)
                    header = f.read(8)
                    if len(header) < 8:
                        break

                    packet_id, data_len = struct.unpack('<II', header)

                    # Проверка на разумность
                    if data_len > 100000:
                        print(f"[!] Подозрительная длина данных: {data_len}, остановка")
                        break

                    # Сохраняем позицию данных (после заголовка)
                    data_offset = header_pos + 8

                    # Если ID уже есть, добавляем к существующей записи
                    if packet_id in index:
                        # Несколько фрагментов с одним ID - берём последний
                        # (или можно объединять, но для простоты берём последний)
                        pass

                    index[packet_id] = (data_offset, data_len)

                    # Статистика размеров
                    size_stats[data_len] = size_stats.get(data_len, 0) + 1

                    # Пропускаем данные
                    f.seek(data_len, 1)

                    record_count += 1

                    # Прогресс
                    if record_count % 100000 == 0:
                        progress = (f.tell() / file_size) * 100
                        print(f"Индексировано: {record_count:,} записей ({progress:.1f}%)")

            print(f"\n[OK] Всего записей: {record_count:,}")
            print(f"[OK] Уникальных ID (строк): {len(index):,}")

            if index:
                ids = sorted(index.keys())
                print(f"[OK] Диапазон ID: {ids[0]} - {ids[-1]}")

            # Показываем статистику размеров
            print(f"\nРаспределение размеров строк:")
            for size, count in sorted(size_stats.items(), key=lambda x: -x[1])[:5]:
                print(f"  {size:,} байт: {count:,} строк")

            return index, size_stats

        except Exception as e:
            print(f"ОШИБКА при индексации: {e}")
            import traceback
            traceback.print_exc()
            return None, None

    def stream_to_raw(self, bin_file, raw_file, index):
        """
        Проход 2: Стриминговая запись RAW файла
        Читает строки по порядку ID и сразу пишет в RAW

        Args:
            bin_file: Путь к входному bin файлу
            raw_file: Путь к выходному raw файлу
            index: Индекс {packet_id: (offset, length)}

        Returns:
            int: Количество записанных строк
        """
        print(f"\n{'='*60}")
        print(f"Запись RAW: {raw_file}")
        print(f"{'='*60}\n")

        sorted_ids = sorted(index.keys())
        total_lines = len(sorted_ids)

        print(f"Строк для записи: {total_lines:,}")
        print(f"Ширина строки: {self.image_width:,} байт")
        print(f"Ожидаемый размер RAW: {total_lines * self.image_width:,} байт")

        written = 0
        incomplete = 0
        oversized = 0

        # Буфер для дополнения коротких строк
        padding = b'\x00' * self.image_width

        try:
            with open(bin_file, 'rb') as fin, open(raw_file, 'wb') as fout:
                for i, packet_id in enumerate(sorted_ids):
                    offset, data_len = index[packet_id]

                    # Читаем данные
                    fin.seek(offset)
                    data = fin.read(data_len)

                    # Нормализуем до image_width
                    if len(data) < self.image_width:
                        # Дополняем нулями
                        data = data + padding[:self.image_width - len(data)]
                        incomplete += 1
                    elif len(data) > self.image_width:
                        # Обрезаем
                        data = data[:self.image_width]
                        oversized += 1

                    # Пишем строку
                    fout.write(data)
                    written += 1

                    # Прогресс
                    if written % 50000 == 0:
                        progress = (written / total_lines) * 100
                        print(f"Записано: {written:,} строк ({progress:.1f}%)")

            print(f"\n[OK] Записано строк: {written:,}")
            if incomplete > 0:
                print(f"[!] Дополнено нулями: {incomplete:,} строк")
            if oversized > 0:
                print(f"[!] Обрезано: {oversized:,} строк")

            raw_size = os.path.getsize(raw_file)
            print(f"[OK] Размер RAW файла: {raw_size:,} байт")
            print(f"[OK] Размеры изображения: {self.image_width} x {written}")

            return written

        except Exception as e:
            print(f"ОШИБКА при записи RAW: {e}")
            import traceback
            traceback.print_exc()
            return 0


def main():
    """Главная функция"""
    import sys

    print("="*60)
    print("UDP Binary Log to RAW Converter (Streaming)")
    print("="*60)

    IMAGE_WIDTH = 33000
    reader = UDPLogReaderStream(image_width=IMAGE_WIDTH)

    # Получение имени файла из аргументов командной строки
    log_file = None

    if len(sys.argv) > 1:
        log_file = sys.argv[1].strip().strip('"')
        print(f"\nОбработка файла: {log_file}")
    else:
        print("\nУкажите путь к бинарному лог-файлу:")
        print("Пример: udp_port30001.bin")
        print()

        try:
            log_file = input("Путь к файлу: ").strip().strip('"')
        except EOFError:
            print("Ошибка: не указан путь к файлу")
            sys.exit(1)

    if not log_file:
        print("\nИспользуется по умолчанию: udp_port30001.bin")
        log_file = "udp_port30001.bin"

    # Проход 1: Индексация
    index, size_stats = reader.build_index(log_file)

    if index is None or len(index) == 0:
        print("\nНет данных для обработки")
        if len(sys.argv) <= 1:
            input("\nНажмите Enter для выхода...")
        sys.exit(1)

    # Проход 2: Стриминговая запись RAW
    reader.set_output_dir(log_file)  # Сохраняем рядом с входным файлом

    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    base_name = os.path.splitext(os.path.basename(log_file))[0]

    raw_filename = f"{base_name}_{timestamp}.raw"
    raw_filepath = os.path.join(reader.output_dir, raw_filename)

    print(f"\n{'='*60}")
    print("ЗАПИСЬ RAW")
    print(f"{'='*60}")

    lines_written = reader.stream_to_raw(log_file, raw_filepath, index)

    if lines_written > 0:
        print(f"\n{'='*60}")
        print("ГОТОВО!")
        print(f"{'='*60}")
        print(f"\n[OK] RAW файл: {raw_filepath}")
        print(f"[OK] Размеры: {IMAGE_WIDTH} x {lines_written}")
        print(f"\nДля открытия в IrfanView:")
        print(f"  File -> Open As -> RAW")
        print(f"  Width: {IMAGE_WIDTH}, Height: {lines_written}")
        print(f"  8 BPP, Grayscale")
    else:
        print("\nОшибка при создании RAW файла")

    # Только в интерактивном режиме
    if len(sys.argv) <= 1:
        input("\nНажмите Enter для выхода...")


if __name__ == "__main__":
    main()
