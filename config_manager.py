#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
ConfigManager - Управление конфигурацией приложения
Сохранение и загрузка настроек в JSON формате
"""

import json
import os
from datetime import datetime
import config


class ConfigManager:
    """Управление конфигурацией приложения"""
    
    def __init__(self, config_file=None):
        """
        Args:
            config_file: Путь к файлу конфигурации (по умолчанию из config.py)
        """
        self.config_file = config_file or config.CONFIG_FILE_PATH
        self.last_save_time = None
    
    def get_default_config(self):
        """
        Получить конфигурацию по умолчанию
        
        Returns:
            dict: Словарь с настройками по умолчанию
        """
        return {
            'version': '1.0',
            'last_modified': datetime.now().isoformat(),
            
            # Сетевые настройки
            'network': {
                'selected_ips': config.AVAILABLE_IPS[:2],  # Первые 2 IP по умолчанию
                'tcp_port': config.DEFAULT_TCP_PORT,
                'auto_use_real_ips': config.AUTO_USE_REAL_IPS,
                'auto_read_us_ips': config.AUTO_READ_US_IPS,
            },
            
            # Настраиваемые параметры УС
            'us_adjustable': {
                'ip_us_1': config.DEFAULT_IP_US_ADJ1,
                'ip_us_2': config.DEFAULT_IP_US_ADJ2,
                'ip_vus_1': config.DEFAULT_IP_VUS_ADJ1,
                'ip_vus_2': config.DEFAULT_IP_VUS_ADJ2,
                'port_udp_1': config.DEFAULT_PORT_US1,
                'port_udp_2': config.DEFAULT_PORT_US2,
            },
            
            # Постоянные параметры УС
            'us_permanent': {
                'ip_us_1': config.DEFAULT_IP_US_PERM1,
                'ip_us_2': config.DEFAULT_IP_US_PERM2,
                'ip_vus_1': config.DEFAULT_IP_VUS_PERM1,
                'ip_vus_2': config.DEFAULT_IP_VUS_PERM2,
                'subnet_mask': config.DEFAULT_SUBNET_MASK,
                'gateway': config.DEFAULT_GATEWAY,
            },
            
            # Настройки захвата
            'capture': {
                'interface': '',  # Пустой по умолчанию (выбирается пользователем)
                'output_dir': config.DEFAULT_OUTPUT_DIR,
            },
            
            # Реальные IP УС (кэш последних прочитанных)
            'real_us_ips': {
                'ip_us_1': '',
                'ip_us_2': '',
                'ip_vus_1': '',
                'ip_vus_2': '',
                'gateway': '',
                'port_udp_1': 0,
                'port_udp_2': 0,
                'last_read': None,
            },
            
            # UI настройки
            'ui': {
                'window_width': config.MIN_WINDOW_WIDTH,
                'window_height': config.MIN_WINDOW_HEIGHT,
                'log_autoscroll': True,
            }
        }
    
    def validate_config(self, data):
        """
        Валидация конфигурации
        
        Args:
            data: Словарь с конфигурацией
            
        Returns:
            tuple: (is_valid, error_message)
        """
        if not isinstance(data, dict):
            return False, "Конфигурация должна быть словарём"
        
        # Проверка версии
        if 'version' not in data:
            return False, "Отсутствует версия конфигурации"
        
        # Проверка обязательных секций
        required_sections = ['network', 'us_adjustable', 'us_permanent', 'capture']
        for section in required_sections:
            if section not in data:
                return False, f"Отсутствует секция '{section}'"
        
        # Валидация IP адресов (если включена)
        if config.ENABLE_IP_VALIDATION:
            # Проверка selected_ips
            if 'selected_ips' in data['network']:
                for ip in data['network']['selected_ips']:
                    if not self._validate_ip(ip):
                        return False, f"Некорректный IP адрес: {ip}"
            
            # Проверка IP в us_adjustable
            for key, value in data['us_adjustable'].items():
                if key.startswith('ip_') and not self._validate_ip(value):
                    return False, f"Некорректный IP адрес в us_adjustable.{key}: {value}"
        
        return True, ""
    
    def _validate_ip(self, ip):
        """
        Валидация IP адреса
        
        Args:
            ip: Строка с IP адресом
            
        Returns:
            bool: True если IP корректен
        """
        if not ip or not isinstance(ip, str):
            return False
        
        parts = ip.split('.')
        if len(parts) != 4:
            return False
        
        try:
            for part in parts:
                num = int(part)
                if num < 0 or num > 255:
                    return False
            return True
        except ValueError:
            return False
    
    def save_config(self, data):
        """
        Сохранение конфигурации в файл
        
        Args:
            data: Словарь с конфигурацией
            
        Returns:
            tuple: (success, message)
        """
        try:
            # Валидация
            is_valid, error_msg = self.validate_config(data)
            if not is_valid:
                return False, f"Ошибка валидации: {error_msg}"
            
            # Обновление времени модификации
            data['last_modified'] = datetime.now().isoformat()
            
            # Создание резервной копии если файл существует
            if os.path.exists(self.config_file):
                backup_file = f"{self.config_file}.backup"
                try:
                    with open(self.config_file, 'r', encoding='utf-8') as f:
                        backup_data = f.read()
                    with open(backup_file, 'w', encoding='utf-8') as f:
                        f.write(backup_data)
                except:
                    pass  # Не критично если резервная копия не создалась
            
            # Сохранение
            with open(self.config_file, 'w', encoding='utf-8') as f:
                json.dump(data, f, indent=2, ensure_ascii=False)
            
            self.last_save_time = datetime.now()
            return True, f"Конфигурация сохранена: {self.config_file}"
            
        except Exception as e:
            return False, f"Ошибка сохранения: {str(e)}"
    
    def load_config(self):
        """
        Загрузка конфигурации из файла
        
        Returns:
            tuple: (success, data_or_error_message)
        """
        try:
            if not os.path.exists(self.config_file):
                # Файл не существует - возвращаем конфигурацию по умолчанию
                default_config = self.get_default_config()
                return True, default_config
            
            # Чтение файла
            with open(self.config_file, 'r', encoding='utf-8') as f:
                data = json.load(f)
            
            # Валидация
            is_valid, error_msg = self.validate_config(data)
            if not is_valid:
                # Если конфигурация невалидна, пробуем загрузить резервную копию
                backup_file = f"{self.config_file}.backup"
                if os.path.exists(backup_file):
                    try:
                        with open(backup_file, 'r', encoding='utf-8') as f:
                            data = json.load(f)
                        is_valid, error_msg = self.validate_config(data)
                        if is_valid:
                            return True, data
                    except:
                        pass
                
                # Если и резервная копия плохая - возвращаем дефолт
                return False, f"Невалидная конфигурация: {error_msg}. Используются настройки по умолчанию."
            
            # Миграция старых версий (если нужно)
            data = self._migrate_config(data)
            
            return True, data
            
        except json.JSONDecodeError as e:
            return False, f"Ошибка парсинга JSON: {str(e)}"
        except Exception as e:
            return False, f"Ошибка загрузки: {str(e)}"
    
    def _migrate_config(self, data):
        """
        Миграция конфигурации со старых версий на новые
        
        Args:
            data: Загруженная конфигурация
            
        Returns:
            dict: Обновлённая конфигурация
        """
        current_version = data.get('version', '0.0')
        
        # Пример миграции с версии 0.x на 1.0
        if current_version.startswith('0.'):
            # Добавить новые поля если их нет
            if 'real_us_ips' not in data:
                data['real_us_ips'] = self.get_default_config()['real_us_ips']
            
            if 'network' not in data or 'auto_use_real_ips' not in data['network']:
                if 'network' not in data:
                    data['network'] = {}
                data['network']['auto_use_real_ips'] = config.AUTO_USE_REAL_IPS
                data['network']['auto_read_us_ips'] = config.AUTO_READ_US_IPS
            
            data['version'] = '1.0'
        
        return data
    
    def auto_save_if_needed(self, data, force=False):
        """
        Автосохранение конфигурации если прошёл интервал
        
        Args:
            data: Данные для сохранения
            force: Принудительное сохранение
            
        Returns:
            bool: True если сохранено
        """
        if not config.AUTO_SAVE_CONFIG and not force:
            return False
        
        if config.CONFIG_AUTOSAVE_INTERVAL <= 0 and not force:
            return False
        
        # Проверка интервала
        if self.last_save_time and not force:
            elapsed = (datetime.now() - self.last_save_time).total_seconds()
            if elapsed < config.CONFIG_AUTOSAVE_INTERVAL:
                return False
        
        # Сохранение
        success, message = self.save_config(data)
        return success
    
    def export_config(self, data, filename):
        """
        Экспорт конфигурации в указанный файл
        
        Args:
            data: Данные для экспорта
            filename: Путь к файлу
            
        Returns:
            tuple: (success, message)
        """
        try:
            with open(filename, 'w', encoding='utf-8') as f:
                json.dump(data, f, indent=2, ensure_ascii=False)
            return True, f"Конфигурация экспортирована: {filename}"
        except Exception as e:
            return False, f"Ошибка экспорта: {str(e)}"
    
    def import_config(self, filename):
        """
        Импорт конфигурации из файла
        
        Args:
            filename: Путь к файлу
            
        Returns:
            tuple: (success, data_or_error_message)
        """
        try:
            with open(filename, 'r', encoding='utf-8') as f:
                data = json.load(f)
            
            # Валидация
            is_valid, error_msg = self.validate_config(data)
            if not is_valid:
                return False, f"Невалидная конфигурация: {error_msg}"
            
            return True, data
            
        except Exception as e:
            return False, f"Ошибка импорта: {str(e)}"