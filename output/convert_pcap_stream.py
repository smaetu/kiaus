#!/usr/bin/env python3
"""
Конвертация PCAP в BIN - v7 С ПОДДЕРЖКОЙ APPEND
С детальной статистикой IP пакетов и фрагментов
Показывает количество фрагментов, строк и их соотношение

Новые аргументы:
  --append     Дописывать в существующие bin файлы (режим 'ab')
  --channel N  Обрабатывать только указанный канал (1 или 2)
  --start-id N Начальный ID для пакетов (для продолжения нумерации)
"""
from scapy.all import PcapReader, IP, UDP
import struct
import sys
import os
import argparse

# Парсинг аргументов командной строки
parser = argparse.ArgumentParser(description='Конвертация PCAP в BIN')
parser.add_argument('pcap_file', nargs='?', default='capture_fixed.pcap',
                    help='Путь к PCAP файлу')
parser.add_argument('--append', action='store_true',
                    help='Дописывать в существующие bin файлы')
parser.add_argument('--channel', type=int, choices=[1, 2],
                    help='Обрабатывать только указанный канал (1 или 2)')
parser.add_argument('--start-id', type=int, default=0,
                    help='Начальный ID для пакетов')

args = parser.parse_args()

# Обработка пути к PCAP
pcap_file = args.pcap_file

# Нормализуем путь
pcap_file = os.path.normpath(pcap_file)

# Делаем абсолютным
if not os.path.isabs(pcap_file):
    pcap_file = os.path.abspath(pcap_file)

# Получаем директорию для сохранения BIN файлов
output_dir = os.path.dirname(pcap_file)

# Функция для подсчёта записей в bin файле
def count_records_in_bin(bin_path):
    """Считает количество записей в bin файле"""
    if not os.path.exists(bin_path):
        return 0

    count = 0
    try:
        with open(bin_path, 'rb') as f:
            while True:
                # Читаем ID (4 байта) - пропускаем
                id_bytes = f.read(4)
                if len(id_bytes) < 4:
                    break

                # Читаем размер данных (4 байта)
                size_bytes = f.read(4)
                if len(size_bytes) < 4:
                    break
                data_len = struct.unpack('<I', size_bytes)[0]

                # Пропускаем данные
                f.seek(data_len, 1)
                count += 1
    except Exception as e:
        print(f"[!] Ошибка чтения {bin_path}: {e}")

    return count

print("="*60)
print("Конвертация PCAP в BIN (v7 - поддержка append)")
print("="*60)

print(f"\nЧтение: {pcap_file}")
print(f"Директория вывода: {output_dir}")
print(f"Режим: {'APPEND (дописывание)' if args.append else 'ПЕРЕЗАПИСЬ'}")
if args.channel:
    print(f"Канал: только {args.channel}")
print()

# Храним фрагменты: {(src_ip, ip_id, packet_seq): {offset: data}}
# packet_seq - порядковый номер пакета для разделения коллизий IP ID
fragments = {}

# Для определения канала по IP
ip_to_channel_full = {
    "194.1.1.101": 1,
    "194.1.1.102": 2
}

# Если указан конкретный канал, фильтруем
if args.channel:
    ip_to_channel = {ip: ch for ip, ch in ip_to_channel_full.items() if ch == args.channel}
    print(f"[!] Фильтр: обрабатываем только канал {args.channel}")
else:
    ip_to_channel = ip_to_channel_full

# Временное хранилище для определения границ датаграмм
# {(src_ip, ip_id): packet_seq} - последний номер для этого IP ID
current_datagram = {}

processed = 0
skipped_wrong_ip = 0
packet_sequence = 0  # Глобальный счётчик пакетов

print("📦 Обработка...\n")

with PcapReader(pcap_file) as pcap_reader:
    for pkt in pcap_reader:
        processed += 1
        packet_sequence += 1
        
        if processed % 1000 == 0:
            print(f"\rОбработано: {processed:,}", end='', flush=True)
        
        # Проверка наличия IP
        if IP not in pkt:
            continue
        
        ip_layer = pkt[IP]
        src_ip = ip_layer.src
        ip_id = ip_layer.id
        frag_offset = ip_layer.frag * 8  # offset в байтах
        more_fragments = bool(ip_layer.flags & 1)  # MF флаг
        
        # Проверяем что это наш IP
        if src_ip not in ip_to_channel:
            skipped_wrong_ip += 1
            continue
        
        # Определяем к какой датаграмме относится этот фрагмент
        datagram_key = (src_ip, ip_id)
        
        # Если это первый фрагмент новой датаграммы (offset=0)
        if frag_offset == 0:
            # Создаём новую датаграмму
            if datagram_key not in current_datagram:
                current_datagram[datagram_key] = packet_sequence
            else:
                # IP ID повторился - это НОВАЯ датаграмма!
                # Создаём новый sequence number
                packet_sequence += 1
                current_datagram[datagram_key] = packet_sequence
        
        # Получаем sequence number для этой датаграммы
        if datagram_key in current_datagram:
            seq = current_datagram[datagram_key]
        else:
            # Фрагмент пришёл не по порядку (не первый)
            # Создаём новую датаграмму с текущим sequence
            seq = packet_sequence
            current_datagram[datagram_key] = seq
        
        # Ключ для фрагментов: (src_ip, ip_id, sequence)
        frag_key = (src_ip, ip_id, seq)
        
        # Создаём словарь для этого пакета если его нет
        if frag_key not in fragments:
            fragments[frag_key] = {}
        
        # Получаем payload IP пакета
        ip_payload = bytes(ip_layer.payload)
        
        # Если это первый фрагмент (offset=0), отбрасываем UDP заголовок (8 байт)
        if frag_offset == 0 and len(ip_payload) >= 8:
            # Проверяем что это UDP
            if UDP in pkt:
                udp_data = bytes(pkt[UDP].payload)
                fragments[frag_key][frag_offset] = udp_data
            else:
                # Если нет UDP заголовка, берём всё
                fragments[frag_key][frag_offset] = ip_payload
        else:
            # Не первый фрагмент - берём весь payload
            fragments[frag_key][frag_offset] = ip_payload
        
        # Если это последний фрагмент (MF=0 и offset>0), удаляем из отслеживания
        if not more_fragments and frag_offset > 0:
            if datagram_key in current_datagram:
                del current_datagram[datagram_key]

print(f"\n\n{'='*60}")
print("СБОРКА ФРАГМЕНТОВ")
print(f"{'='*60}")
print(f"[OK] Обработано IP пакетов: {processed:,}")
print(f"[OK] Пропущено (другие IP): {skipped_wrong_ip:,}")
print(f"[OK] Уникальных датаграмм: {len(fragments):,}")

# Собираем фрагменты и разделяем по каналам
packets_ch1 = {}
packets_ch2 = {}

# Используем просто порядковый номер для сохранения
save_id_ch1 = 0
save_id_ch2 = 0

for (src_ip, ip_id, seq), frags in sorted(fragments.items(), key=lambda x: x[0][2]):
    # Собираем все фрагменты по порядку offset
    full_data = bytearray()
    for offset in sorted(frags.keys()):
        full_data.extend(frags[offset])
    
    # Определяем канал
    channel = ip_to_channel[src_ip]
    
    if channel == 1:
        packets_ch1[save_id_ch1] = bytes(full_data)
        save_id_ch1 += 1
    elif channel == 2:
        packets_ch2[save_id_ch2] = bytes(full_data)
        save_id_ch2 += 1

# Подсчёт IP пакетов по источникам
ip_packet_counts = {}
for (src_ip, ip_id, seq), frags in fragments.items():
    if src_ip not in ip_packet_counts:
        ip_packet_counts[src_ip] = 0
    ip_packet_counts[src_ip] += len(frags)

# Статистика по каналам
print(f"\n{'='*60}")
print("СТАТИСТИКА ПО КАНАЛАМ")
print(f"{'='*60}")

for ch_num, packets, ch_name, ip_addr in [(1, packets_ch1, "Канал 1", "194.1.1.101"),
                                            (2, packets_ch2, "Канал 2", "194.1.1.102")]:
    print(f"\n{ch_name} ({ip_addr}):")
    
    # Количество IP пакетов
    ip_pkt_count = ip_packet_counts.get(ip_addr, 0)
    datagram_count = len(packets)
    
    print(f"  IP пакетов (фрагментов): {ip_pkt_count:,}")
    print(f"  Строк (датаграмм): {datagram_count:,}")
    
    if datagram_count > 0 and ip_pkt_count > 0:
        frags_per_datagram = ip_pkt_count / datagram_count
        print(f"  Фрагментов на строку: {frags_per_datagram:.1f}")
    
    if packets:
        print(f"  [OK] Все пакеты собраны!")
        
        # Анализ размеров
        sizes = {}
        for data in packets.values():
            s = len(data)
            sizes[s] = sizes.get(s, 0) + 1
        
        print(f"\n  📏 Размеры данных:")
        for size, count in sorted(sizes.items(), key=lambda x: -x[1])[:5]:
            print(f"     {size:,} байт: {count} пакетов")

# Итоговая статистика
total_ip_packets = sum(ip_packet_counts.values())
total_datagrams = len(packets_ch1) + len(packets_ch2)

print(f"\n{'='*60}")
print("ИТОГОВАЯ СТАТИСТИКА")
print(f"{'='*60}")
print(f"Всего IP пакетов обработано: {processed:,}")
print(f"Всего IP пакетов с данными: {total_ip_packets:,}")
print(f"Всего строк (датаграмм): {total_datagrams:,}")
if total_datagrams > 0:
    print(f"Среднее фрагментов на строку: {total_ip_packets / total_datagrams:.1f}")

# Сохранение
print(f"\n{'='*60}")
print("СОХРАНЕНИЕ В BIN")
print(f"{'='*60}\n")

# Определяем режим открытия файла и начальные ID
file_mode = 'ab' if args.append else 'wb'

ch1_path = os.path.join(output_dir, 'ch1.bin')
ch2_path = os.path.join(output_dir, 'ch2.bin')

# Получаем начальные ID для каждого канала
if args.append:
    start_id_ch1 = count_records_in_bin(ch1_path)
    start_id_ch2 = count_records_in_bin(ch2_path)
    print(f"[+] Режим дописывания: ch1 с ID {start_id_ch1}, ch2 с ID {start_id_ch2}")
else:
    start_id_ch1 = args.start_id
    start_id_ch2 = args.start_id

# Сохраняем канал 1
if packets_ch1:
    print(f"Сохранение: {ch1_path} (режим: {'append' if args.append else 'write'})")
    with open(ch1_path, file_mode) as f:
        for i, save_id in enumerate(sorted(packets_ch1.keys())):
            data = packets_ch1[save_id]
            actual_id = start_id_ch1 + i
            f.write(struct.pack('<I', actual_id))
            f.write(struct.pack('<I', len(data)))
            f.write(data)

    file_size = len(packets_ch1) * 8  # Заголовки
    file_size += sum(len(d) for d in packets_ch1.values())  # Данные
    print(f"[OK] ch1.bin: {len(packets_ch1):,} пакетов, {file_size:,} байт (ID {start_id_ch1}-{start_id_ch1 + len(packets_ch1) - 1})")
elif not args.channel or args.channel == 1:
    print("[!] ch1.bin: нет данных")

# Сохраняем канал 2
if packets_ch2:
    print(f"Сохранение: {ch2_path} (режим: {'append' if args.append else 'write'})")
    with open(ch2_path, file_mode) as f:
        for i, save_id in enumerate(sorted(packets_ch2.keys())):
            data = packets_ch2[save_id]
            actual_id = start_id_ch2 + i
            f.write(struct.pack('<I', actual_id))
            f.write(struct.pack('<I', len(data)))
            f.write(data)

    file_size = len(packets_ch2) * 8  # Заголовки
    file_size += sum(len(d) for d in packets_ch2.values())  # Данные
    print(f"[OK] ch2.bin: {len(packets_ch2):,} пакетов, {file_size:,} байт (ID {start_id_ch2}-{start_id_ch2 + len(packets_ch2) - 1})")
elif not args.channel or args.channel == 2:
    print("[!] ch2.bin: нет данных")

print(f"\n{'='*60}")
print("[OK] ГОТОВО!")
print(f"{'='*60}")
