# Последние изменения в KIAUS UDP Capture

## Дата: 2025-12-24

### Проблемы, которые были исправлены

#### 1. Неправильная статистика в реальном времени
**Проблема:**
- Вся статистика пакетов отображалась только в Канал 1
- Счетчики Канал 2 всегда показывали 0
- Программа зависала при финализации из-за парсинга больших PCAP файлов

**Решение:**
- Полная переработка `capture_worker.py` (557 → 343 строки)
- Вместо 1 dumpcap с последующим парсингом PCAP теперь используется 2 параллельных dumpcap процесса
- Каждый dumpcap пишет в свой PCAP файл: `capture_ch1.pcap` и `capture_ch2.pcap`
- Статистика берется напрямую из stderr dumpcap в реальном времени
- Удален метод `_parse_pcap_incremental()` который вызывал зависания

**Файл:** `D:\python\kiaus\workers\capture_worker.py`

---

#### 2. Потеря пакетов - захват TCP/ICMP вместо только UDP
**Проблема:**
- Dumpcap захватывал все пакеты (TCP, ICMP, UDP)
- Это увеличивало нагрузку и приводило к потерям целевых UDP пакетов

**Решение:**
- Добавлен UDP фильтр в BPF выражение: `src host {ip} and udp`
- Теперь захватываются только UDP пакеты от целевых IP адресов

**Файл:** `D:\python\kiaus\workers\capture_worker.py` (строки 190, 197, 207, 215)

---

#### 3. Скрипты не найдены при запуске как EXE
**Проблема:**
- При запуске собранного exe файла выдавало ошибку "Скрипт не найден"
- Скрипты `convert_pcap_stream.py` и `read_udp_log.py` не включались в сборку

**Решение:**
- Добавлены скрипты в `udp_capture_gui.spec` как data files:
```python
datas=[
    ('convert_pcap_stream.py', '.'),
    ('read_udp_log.py', '.'),
]
```
- Исправлено определение пути к скриптам в `main_window.py`:
```python
if getattr(sys, 'frozen', False):
    script_dir = os.path.dirname(sys.executable)
else:
    script_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
```

**Файлы:**
- `D:\python\kiaus\udp_capture_gui.spec` (строки 8-11)
- `D:\python\kiaus\gui\main_window.py`

---

#### 4. Запуск второго окна GUI при конвертации из EXE
**Проблема:**
- При запуске конвертации из exe файла открывалось второе окно приложения
- Причина: `sys.executable` в режиме exe указывал на exe файл, а не на python.exe

**Решение:**
- Исправлено определение команды python в `convert_worker.py`:
```python
if getattr(sys, 'frozen', False):
    # Ищем python.exe в системе
    python_cmd = shutil.which('python') or shutil.which('python3') or shutil.which('py')
else:
    # Запущено как Python скрипт
    python_cmd = sys.executable
```

**Файл:** `D:\python\kiaus\workers\convert_worker.py` (строки 44-53)

---

#### 5. Ошибка кодировки при выводе emoji (UnicodeEncodeError cp1251)
**Проблема:**
- Скрипты конвертации используют emoji в выводе
- Windows по умолчанию использует кодировку cp1251
- Получали ошибку: `'charmap' codec can't encode character`

**Решение:**
- Добавлена переменная окружения для subprocess:
```python
env = os.environ.copy()
env['PYTHONIOENCODING'] = 'utf-8'

result = subprocess.run(
    [python_cmd, convert_script, pcap_file],
    env=env,
    ...
)
```

**Файл:** `D:\python\kiaus\workers\convert_worker.py` (строки 110-119, 238-247, 258-267)

---

#### 6. Ошибка NoneType при конвертации 2 PCAP файлов
**Проблема:**
- При обработке 2 PCAP файлов (capture_ch1.pcap + capture_ch2.pcap):
  - Скрипт запускался 2 раза
  - Первый запуск создавал ch1.bin (с данными) + ch2.bin (пустой)
  - Второй запуск ПЕРЕЗАПИСЫВАЛ: ch1.bin (пустой) + ch2.bin (с данными)
  - Парсинг вывода получал None и вылетал с ошибкой

**Решение:**
- Добавлено объединение PCAP файлов перед конвертацией с помощью Scapy:
```python
from scapy.all import rdpcap, wrpcap

packets1 = rdpcap(pcap_ch1)
packets2 = rdpcap(pcap_ch2)
all_packets = packets1 + packets2
wrpcap(merged_pcap, all_packets)

# Теперь конвертируем ОДИН объединенный файл
pcap_files = [merged_pcap]
```
- Скрипт convert_pcap_stream.py теперь запускается только 1 раз
- Оба bin файла (ch1.bin и ch2.bin) создаются корректно с данными

**Файл:** `D:\python\kiaus\workers\convert_worker.py` (строки 59-85)

---

## Архитектура захвата (новая версия)

### Режим захвата - 2 параллельных процесса:

```
┌─────────────────┐         ┌─────────────────┐
│  dumpcap #1     │         │  dumpcap #2     │
│  filter:        │         │  filter:        │
│  IP1 + UDP      │         │  IP2 + UDP      │
└────────┬────────┘         └────────┬────────┘
         │                           │
         ▼                           ▼
   capture_ch1.pcap            capture_ch2.pcap
         │                           │
         └───────────┬───────────────┘
                     ▼
              Scapy merge
                     ▼
           capture_merged.pcap
                     ▼
         convert_pcap_stream.py
                     ▼
           ch1.bin + ch2.bin
                     ▼
            read_udp_log.py
                     ▼
         received_images/*.bmp
```

### Источники статистики:

1. **Во время захвата (реальное время):**
   - Канал 1: парсинг stderr от dumpcap #1 → `Packets: N`
   - Канал 2: парсинг stderr от dumpcap #2 → `Packets: M`
   - **БЕЗ** парсинга PCAP файлов → нет зависаний

2. **После конвертации:**
   - Парсинг вывода convert_pcap_stream.py
   - Формат v6: детальная статистика с фрагментацией
   - Fallback на подсчет записей в bin файлах

---

## Текущее состояние (build от 24.12.2025)

### Рабочие функции:
✅ Захват с 2 dumpcap процессами
✅ Статистика по каналам в реальном времени
✅ Фильтрация только UDP пакетов
✅ Сборка в exe с включенными скриптами
✅ Корректное определение python.exe в режиме exe
✅ UTF-8 кодировка для emoji в выводе
✅ Объединение PCAP перед конвертацией
✅ Создание ch1.bin и ch2.bin без перезаписи
✅ Генерация BMP изображений

### Известные особенности:
- В Windows используется dumpcap (из Wireshark/Npcap)
- В Linux используется tcpdump
- Потери пакетов минимальны (~0.3%) при правильной настройке буферов
- Для работы требуется установленный Python в системе (для запуска скриптов конвертации из exe)

---

## Файлы, которые были изменены

1. **D:\python\kiaus\workers\capture_worker.py** - полная переработка
   - Удален парсинг PCAP
   - Добавлено 2 dumpcap процесса
   - Добавлены потоки для чтения stderr
   - Добавлен UDP фильтр

2. **D:\python\kiaus\workers\convert_worker.py** - критические исправления
   - Исправлено определение python.exe для exe режима
   - Добавлена UTF-8 кодировка для subprocess
   - Добавлено объединение PCAP файлов через Scapy
   - Исправлен сбор вывода от скриптов

3. **D:\python\kiaus\gui\main_window.py** - исправление путей
   - Исправлено определение script_dir для exe режима
   - Исправлен output_dir (абсолютный путь)

4. **D:\python\kiaus\udp_capture_gui.spec** - конфигурация сборки
   - Добавлены data files (convert_pcap_stream.py, read_udp_log.py)

---

## Команда для пересборки

```bash
cd /d/python/kiaus
pyinstaller udp_capture_gui.spec --clean
```

Результат: `D:\python\kiaus\dist\udp_capture_gui.exe`
