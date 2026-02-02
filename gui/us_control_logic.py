#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
US Control Logic - Логика управления УС через TCP

ПРИМЕЧАНИЕ: Вся логика управления УС находится в gui/main_window.py
Этот файл оставлен для возможного будущего рефакторинга.

Если вы хотите вынести логику УС отдельно:
1. Извлеките методы из main_window.py (строки содержащие "def write_to_us", "def read_from_us" и т.д.)
2. Создайте класс USControlLogic и перенесите методы туда
3. Замените self. на self.window. для доступа к GUI элементам
4. В main_window.py создайте экземпляр: self.us_logic = USControlLogic(self)
5. Делегируйте вызовы: def write_to_us(self): return self.us_logic.write_to_us()
"""

import struct


class USControlLogic:
    """
    Вспомогательный класс для управления УС (Устройство Связи) через TCP
    
    ТЕКУЩИЙ СТАТУС: Не используется (вся логика в MainWindow)
    
    Этот класс может быть использован в будущем для выноса логики УС
    из MainWindow в отдельный модуль.
    """
    
    def __init__(self, main_window):
        """
        Args:
            main_window: Экземпляр MainWindow для доступа к UI элементам
        """
        self.window = main_window
        self.last_read_params = None
        self.us_real_ips = None
    
    def parse_us_response(self, data):
        """
        Парсинг ответа от УС
        
        Формат ответа (28 байт):
        [0-3]:   IP УС канал 1 (4 байта, big-endian)
        [4-7]:   IP УС канал 2
        [8-11]:  IP ВУС канал 1
        [12-15]: IP ВУС канал 2
        [16-19]: IP шлюз
        [20-21]: Порт UDP 1 (2 байта, big-endian)
        [22-23]: Порт UDP 2
        [24-27]: Резерв
        
        Args:
            data: Байты ответа от УС
            
        Returns:
            dict: Словарь с параметрами или None при ошибке
        """
        if len(data) < 28:
            print(f"❌ Недостаточно данных: {len(data)} байт")
            return None
        
        try:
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
            
            # Логирование
            print("=" * 50)
            print("📊 ПАРАМЕТРЫ ИЗ УС:")
            print(f"  IP УС канал 1:    {ip_us_1}")
            print(f"  IP УС канал 2:    {ip_us_2}")
            print(f"  IP ВУС канал 1:   {ip_vus_1}")
            print(f"  IP ВУС канал 2:   {ip_vus_2}")
            print(f"  IP шлюз:          {ip_gateway}")
            print(f"  Порт UDP 1:       {port_udp_1}")
            print(f"  Порт UDP 2:       {port_udp_2}")
            print("=" * 50)
            
            return {
                'ip_us_1': ip_us_1,
                'ip_us_2': ip_us_2,
                'ip_vus_1': ip_vus_1,
                'ip_vus_2': ip_vus_2,
                'ip_gateway': ip_gateway,
                'port_udp_1': port_udp_1,
                'port_udp_2': port_udp_2
            }
            
        except Exception as e:
            print(f"❌ Ошибка парсинга: {e}")
            # Hex dump для отладки
            hex_str = ' '.join([f'{b:02X}' for b in data[:50]])
            print(f"📊 Данные (hex): {hex_str}")
            return None


# =============================================================================
# ПРИМЕЧАНИЕ ДЛЯ РАЗРАБОТЧИКОВ
# =============================================================================
#
# Этот файл НЕ используется в текущей реализации.
# Вся логика управления УС находится в gui/main_window.py
#
# Чтобы использовать этот класс:
# 1. Переместите методы УС из MainWindow сюда
# 2. Замените self. на self.window. для UI элементов
# 3. Создайте экземпляр в MainWindow.__init__():
#    self.us_logic = USControlLogic(self)
# 4. Делегируйте вызовы:
#    def write_to_us(self):
#        return self.us_logic.write_to_us()
#
# =============================================================================
