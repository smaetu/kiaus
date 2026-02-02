#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Простой тест TCP подключения
"""
import socket
import sys

def test_tcp_connection(host, port):
    """Тест TCP подключения"""
    print(f"Попытка подключения к {host}:{port}...")

    try:
        # Создание сокета
        sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        sock.settimeout(5)

        print(f"Сокет создан успешно!")
        print(f"Подключение...")

        # Попытка подключения
        sock.connect((host, port))

        print(f"✓ УСПЕШНО! Подключено к {host}:{port}")
        print(f"Локальный адрес: {sock.getsockname()}")
        print(f"Удаленный адрес: {sock.getpeername()}")

        sock.close()
        return True

    except PermissionError as e:
        print(f"❌ ОШИБКА ПРАВ ДОСТУПА: {e}")
        print(f"   Это WinError 10013 - Windows блокирует создание сокета")
        return False

    except socket.timeout:
        print(f"❌ ТАЙМАУТ: Устройство не отвечает")
        return False

    except ConnectionRefusedError:
        print(f"❌ ОТКАЗАНО: Порт {port} закрыт на {host}")
        return False

    except OSError as e:
        print(f"❌ ОШИБКА: {e}")
        if "10013" in str(e):
            print(f"   Это WinError 10013 - проблема с правами/firewall")
        return False

    except Exception as e:
        print(f"❌ НЕИЗВЕСТНАЯ ОШИБКА: {type(e).__name__}: {e}")
        return False

if __name__ == "__main__":
    # Параметры подключения
    host = "194.1.1.101"
    port = 30001

    if len(sys.argv) >= 2:
        host = sys.argv[1]
    if len(sys.argv) >= 3:
        port = int(sys.argv[2])

    print("="*60)
    print("TCP Connection Test")
    print("="*60)
    print()

    result = test_tcp_connection(host, port)

    print()
    if result:
        print("ВЫВОД: TCP подключение работает!")
        print("Проблема в GUI приложении, не в Windows")
    else:
        print("ВЫВОД: TCP подключение НЕ работает!")
        print("Проблема в Windows Firewall / Антивирусе")

    input("\nНажмите Enter для выхода...")
