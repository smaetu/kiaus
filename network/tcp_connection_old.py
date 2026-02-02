#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
TCPConnection - Класс для управления TCP подключением к УС
"""

import socket
from PyQt5.QtCore import QObject, pyqtSignal
import config


class TCPConnection(QObject):
    """Управление TCP подключением к УС"""
    
    # Сигналы
    log_signal = pyqtSignal(str, str)  # message, level
    status_signal = pyqtSignal(str, str)  # status_text, color
    connected_signal = pyqtSignal(bool, str)  # success, ip
    data_received_signal = pyqtSignal(bytes)  # received_data
    validation_signal = pyqtSignal(str, bool)  # validation_message, is_valid
    
    def __init__(self, ip_list, port):
        super().__init__()
        self.ip_list = ip_list
        self.port = port
        self.socket = None
        self.connected_ip = None
        self.running = False
        self.connection_attempts = []  # История попыток подключения
    
    @staticmethod
    def validate_ip(ip):
        """
        Валидация IP адреса
        
        Args:
            ip: Строка с IP адресом
            
        Returns:
            tuple: (is_valid, error_message)
        """
        if not ip or not isinstance(ip, str):
            return False, "IP адрес пустой или некорректный тип"
        
        # Проверка формата
        parts = ip.split('.')
        if len(parts) != 4:
            return False, f"IP адрес должен содержать 4 октета (найдено {len(parts)})"
        
        # Проверка каждого октета
        try:
            for i, part in enumerate(parts):
                if not part:
                    return False, f"Октет {i+1} пустой"
                
                num = int(part)
                if num < 0 or num > 255:
                    return False, f"Октет {i+1} вне диапазона 0-255: {num}"
                
                # Проверка на ведущие нули (кроме "0")
                if len(part) > 1 and part[0] == '0':
                    return False, f"Октет {i+1} содержит ведущие нули: {part}"
            
            return True, ""
            
        except ValueError:
            return False, f"IP адрес содержит нечисловые символы"
    
    def validate_ip_list(self):
        """
        Валидация списка IP адресов
        
        Returns:
            tuple: (is_valid, invalid_ips, error_messages)
        """
        if not self.ip_list:
            return False, [], ["Список IP адресов пуст"]
        
        invalid_ips = []
        error_messages = []
        
        for ip in self.ip_list:
            is_valid, error = self.validate_ip(ip)
            if not is_valid:
                invalid_ips.append(ip)
                error_messages.append(f"{ip}: {error}")
                self.validation_signal.emit(f"Некорректный IP: {ip} - {error}", False)
        
        if invalid_ips:
            return False, invalid_ips, error_messages
        
        self.validation_signal.emit(f"Все IP адреса корректны ({len(self.ip_list)} шт)", True)
        return True, [], []
    
    def validate_port(self):
        """
        Валидация порта
        
        Returns:
            tuple: (is_valid, error_message)
        """
        if not isinstance(self.port, int):
            return False, f"Порт должен быть целым числом (получен {type(self.port)})"
        
        if self.port < 1 or self.port > 65535:
            return False, f"Порт вне диапазона 1-65535: {self.port}"
        
        if self.port < 1024:
            return True, f"Предупреждение: порт {self.port} находится в привилегированном диапазоне"
        
        return True, ""
    
    def get_connection_status(self):
        """
        Получение детального статуса подключения
        
        Returns:
            dict: Информация о состоянии подключения
        """
        return {
            'is_connected': self.is_connected(),
            'connected_ip': self.connected_ip,
            'port': self.port,
            'socket_valid': self.socket is not None,
            'total_ips': len(self.ip_list),
            'attempts_count': len(self.connection_attempts),
            'last_attempt': self.connection_attempts[-1] if self.connection_attempts else None
        }
    
    def connect_to_us(self):
        """Подключение к УС с перебором IP адресов"""
        self.running = True
        self.connection_attempts = []
        
        # Валидация перед подключением
        if config.ENABLE_IP_VALIDATION:
            is_valid, invalid_ips, errors = self.validate_ip_list()
            if not is_valid:
                error_msg = "\n".join(errors)
                self.log_signal.emit(f"❌ Валидация IP не пройдена:\n{error_msg}", "error")
                self.status_signal.emit("🔴 Ошибка: невалидные IP", "#FF0000")
                self.connected_signal.emit(False, "")
                return
        
        # Валидация порта
        port_valid, port_msg = self.validate_port()
        if not port_valid:
            self.log_signal.emit(f"❌ Ошибка порта: {port_msg}", "error")
            self.status_signal.emit("🔴 Ошибка: невалидный порт", "#FF0000")
            self.connected_signal.emit(False, "")
            return
        elif port_msg:  # Предупреждение
            self.log_signal.emit(f"⚠️ {port_msg}", "warning")
        
        self.status_signal.emit("🟡 Подключение...", "#FFA500")
        total_ips = len(self.ip_list)
        
        for i, ip in enumerate(self.ip_list):
            if not self.running:
                break
            
            attempt_info = {
                'ip': ip,
                'port': self.port,
                'attempt_number': i + 1,
                'success': False,
                'error': None
            }
            
            self.log_signal.emit(f"🔌 Попытка {i+1}/{total_ips}: подключение к {ip}:{self.port}...", "info")
            
            try:
                # Создаём сокет
                sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
                sock.settimeout(config.TCP_CONNECT_TIMEOUT)
                
                # Пытаемся подключиться
                sock.connect((ip, self.port))
                
                # Успешно!
                self.socket = sock
                self.connected_ip = ip
                attempt_info['success'] = True
                self.connection_attempts.append(attempt_info)
                
                self.log_signal.emit(f"✓ Подключено к {ip}:{self.port}", "success")
                self.status_signal.emit(f"🟢 Подключен к {ip}", "#00AA00")
                self.connected_signal.emit(True, ip)
                return
                
            except socket.timeout:
                attempt_info['error'] = 'timeout'
                self.connection_attempts.append(attempt_info)
                self.log_signal.emit(
                    f"⏱ Таймаут: {ip} не отвечает ({config.TCP_CONNECT_TIMEOUT} сек)", 
                    "warning"
                )
            except socket.gaierror as e:
                attempt_info['error'] = f'dns_error: {str(e)}'
                self.connection_attempts.append(attempt_info)
                self.log_signal.emit(f"❌ Ошибка DNS для {ip}: {e}", "error")
            except ConnectionRefusedError:
                attempt_info['error'] = 'connection_refused'
                self.connection_attempts.append(attempt_info)
                self.log_signal.emit(f"❌ Подключение отклонено: {ip}:{self.port}", "error")
            except socket.error as e:
                attempt_info['error'] = f'socket_error: {str(e)}'
                self.connection_attempts.append(attempt_info)
                self.log_signal.emit(f"❌ Ошибка подключения к {ip}: {e}", "error")
            finally:
                if sock and sock != self.socket:
                    try:
                        sock.close()
                    except:
                        pass
        
        # Все попытки неудачны
        failed_ips = ", ".join([attempt['ip'] for attempt in self.connection_attempts])
        self.log_signal.emit(
            f"❌ Не удалось подключиться ни к одному IP из {total_ips}: [{failed_ips}]", 
            "error"
        )
        self.status_signal.emit("🔴 Ошибка: таймаут", "#FF0000")
        self.connected_signal.emit(False, "")
    
    def send_command(self, command_bytes):
        """Отправка команды в УС"""
        if not self.socket or not self.connected_ip:
            self.log_signal.emit("❌ Нет подключения к УС", "error")
            return False
        
        if not command_bytes or len(command_bytes) == 0:
            self.log_signal.emit("❌ Попытка отправить пустую команду", "error")
            return False
            
        try:
            self.socket.sendall(command_bytes)
            self.log_signal.emit(
                f"📤 Отправлено {len(command_bytes)} байт → {self.connected_ip}:{self.port}", 
                "info"
            )
            return True
        except socket.error as e:
            self.log_signal.emit(f"❌ Ошибка отправки: {e}", "error")
            # Отключаемся при ошибке отправки
            self.disconnect()
            return False
    
    def receive_data(self, size=1500):
        """Приём данных от УС"""
        if not self.socket or not self.connected_ip:
            self.log_signal.emit("❌ Нет подключения к УС", "error")
            return None
            
        try:
            self.socket.settimeout(config.TCP_RECEIVE_TIMEOUT)
            data = self.socket.recv(size)
            if data:
                self.log_signal.emit(
                    f"📥 Получено {len(data)} байт от {self.connected_ip}:{self.port}", 
                    "info"
                )
                self.data_received_signal.emit(data)
                return data
            else:
                self.log_signal.emit("⚠️ Получены пустые данные (соединение закрыто?)", "warning")
                return None
        except socket.timeout:
            self.log_signal.emit(
                f"⏱ Таймаут ожидания ответа ({config.TCP_RECEIVE_TIMEOUT} сек)", 
                "warning"
            )
            return None
        except socket.error as e:
            self.log_signal.emit(f"❌ Ошибка приёма: {e}", "error")
            # Отключаемся при ошибке приёма
            self.disconnect()
            return None
    
    def disconnect(self):
        """Отключение от УС"""
        self.running = False
        if self.socket:
            try:
                self.socket.close()
                self.log_signal.emit(f"🔌 Отключено от {self.connected_ip}:{self.port}", "info")
            except Exception as e:
                self.log_signal.emit(f"⚠️ Ошибка при закрытии сокета: {e}", "warning")
            finally:
                self.socket = None
                self.connected_ip = None
        self.status_signal.emit("⚪ Не подключен", "#808080")
    
    def is_connected(self):
        """Проверка подключения"""
        return self.socket is not None and self.connected_ip is not None