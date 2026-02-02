#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Конфигурация приложения UDP Capture
"""

# ============ IP АДРЕСА (по умолчанию) ============

# IP УС настраиваемые (по умолчанию)
DEFAULT_IP_US_ADJ1 = "194.1.1.101"
DEFAULT_IP_US_ADJ2 = "194.1.1.102"

# IP ВУС настраиваемые (по умолчанию)
DEFAULT_IP_VUS_ADJ1 = "194.1.1.166"
DEFAULT_IP_VUS_ADJ2 = "194.1.1.166"

# IP УС постоянные (по умолчанию)
DEFAULT_IP_US_PERM1 = "194.1.1.101"
DEFAULT_IP_US_PERM2 = "194.1.1.102"

# IP ВУС постоянные (по умолчанию)
DEFAULT_IP_VUS_PERM1 = "194.1.1.166"
DEFAULT_IP_VUS_PERM2 = "194.1.1.166"

# ============ ПОРТЫ ============

# Порты УС (по умолчанию)
DEFAULT_PORT_US1 = 30001
DEFAULT_PORT_US2 = 30002

# Порт TCP для подключения к УС
DEFAULT_TCP_PORT = 30001

# ============ СЕТЕВЫЕ ПАРАМЕТРЫ ============

# Маска подсети
DEFAULT_SUBNET_MASK = "255.255.255.0"

# Шлюз
DEFAULT_GATEWAY = "194.1.1.1"

# ============ ПАРАМЕТРЫ ЗАХВАТА ============

# Размер буфера tcpdump
TCPDUMP_BUFFER_SIZE = 2000000

# Snaplen (0 = захватывать весь пакет)
TCPDUMP_SNAPLEN = 0

# ============ ПАРАМЕТРЫ ИЗОБРАЖЕНИЙ ============

# Ширина изображения в байтах
IMAGE_WIDTH = 33000

# ============ ПУТИ ============

# Папка для сохранения по умолчанию
DEFAULT_OUTPUT_DIR = "./output"

# Папка для изображений (внутри output_dir)
IMAGES_SUBDIR = "received_images"

# ============ ТАЙМАУТЫ ============

# Таймаут подключения TCP (секунды)
TCP_CONNECT_TIMEOUT = 5

# Таймаут ожидания данных TCP (секунды)
TCP_RECEIVE_TIMEOUT = 3

# Таймаут конвертации (секунды)
CONVERT_TIMEOUT = 300

# ============ UI ПАРАМЕТРЫ ============

# Минимальный размер окна
MIN_WINDOW_WIDTH = 1200
MIN_WINDOW_HEIGHT = 800

# Максимальное значение прогресс-бара
MAX_PROGRESS_VALUE = 10000

# Интервал обновления таймера (миллисекунды)
TIMER_INTERVAL = 1000

# ============ ЦВЕТА СТАТУСОВ ============

STATUS_COLORS = {
    'gray': '⚪',
    'green': '🟢',
    'red': '🔴',
    'yellow': '🟡',
    'blue': '🔵',
    'orange': '🟠'
}

# ============ ЦВЕТА ЛОГОВ ============

LOG_COLORS = {
    'info': 'black',
    'success': 'green',
    'error': 'red',
    'warning': 'orange'
}

# ============ НАСТРОЙКИ ВЫБОРА IP ============

# Режим выбора IP (dropdown или fixed)
IP_SELECTION_MODE = "dropdown"

# Доступные IP адреса для выбора в dropdown
AVAILABLE_IPS = [
    "194.1.1.101",
    "194.1.1.102",
    "194.1.1.103",
    "194.1.1.104",
    "194.1.1.166",
    "194.1.1.167",
    "192.168.1.30",
    "192.168.1.31",
]

# Автоматически использовать реальные IP УС после чтения
AUTO_USE_REAL_IPS = True

# Автоматически читать IP УС после подключения
AUTO_READ_US_IPS = True

# Включить валидацию IP адресов
ENABLE_IP_VALIDATION = True

# Подсвечивать несоответствие реальных и выбранных IP
HIGHLIGHT_IP_MISMATCH = True

# ============ НАСТРОЙКИ КОНФИГУРАЦИИ ============

# Автосохранение конфигурации
AUTO_SAVE_CONFIG = True

# Путь к файлу конфигурации
CONFIG_FILE_PATH = "./udp_capture_config.json"

# Интервал автосохранения (секунды, 0 = отключено)
CONFIG_AUTOSAVE_INTERVAL = 60

# ============ ФОРМАТИРОВАНИЕ ЛОГОВ ============

# Цвет для IP информации в логах
LOG_IP_COLOR = "#0066CC"

# Цвет для важных событий
LOG_HIGHLIGHT_COLOR = "#FF6600"

# Префиксы для специальных сообщений
LOG_PREFIXES = {
    'ip_info': '🌐',
    'validation': '✓',
    'config': '⚙️',
    'connection': '🔌'
}