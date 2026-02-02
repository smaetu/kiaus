#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Тест TCP с разными опциями сокета
"""
import socket
import sys

def test_with_options(host, port, description, **socket_options):
    """Тест подключения с определёнными опциями сокета"""
    print(f"\n{'='*60}")
    print(f"ТЕСТ: {description}")
    print(f"{'='*60}")

    try:
        # Создание сокета
        sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)

        # Применение опций
        for opt_name, (level, optname, value) in socket_options.items():
            print(f"  Установка опции: {opt_name} = {value}")
            sock.setsockopt(level, optname, value)

        print(f"✓ Сокет создан с опциями")

        # Таймаут
        sock.settimeout(3)

        # Подключение
        print(f"  Подключение к {host}:{port}...")
        sock.connect((host, port))

        print(f"✓ УСПЕХ! Подключено")
        print(f"  Локальный: {sock.getsockname()}")
        print(f"  Удаленный: {sock.getpeername()}")

        sock.close()
        return True

    except PermissionError as e:
        print(f"❌ WinError 10013: {e}")
        return False
    except socket.timeout:
        print(f"⏱ Таймаут")
        return False
    except Exception as e:
        print(f"❌ {type(e).__name__}: {e}")
        return False

def main():
    host = "194.1.1.101"
    port = 30001

    print("="*60)
    print("ТЕСТ РАЗНЫХ ОПЦИЙ СОКЕТА")
    print("="*60)

    tests = [
        ("Без опций (стандартный)", {}),

        ("С SO_REUSEADDR", {
            'reuseaddr': (socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        }),

        ("С SO_KEEPALIVE", {
            'keepalive': (socket.SOL_SOCKET, socket.SO_KEEPALIVE, 1)
        }),

        ("С TCP_NODELAY", {
            'nodelay': (socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
        }),

        ("Все опции вместе", {
            'reuseaddr': (socket.SOL_SOCKET, socket.SO_REUSEADDR, 1),
            'keepalive': (socket.SOL_SOCKET, socket.SO_KEEPALIVE, 1),
            'nodelay': (socket.IPPROTO_TCP, socket.TCP_NODELAY, 1),
        }),
    ]

    results = {}
    for description, options in tests:
        result = test_with_options(host, port, description, **options)
        results[description] = result

    # Итоги
    print("\n" + "="*60)
    print("ИТОГИ")
    print("="*60)

    for desc, result in results.items():
        status = "✓ OK" if result else "❌ FAIL"
        print(f"{status} - {desc}")

    if any(results.values()):
        print("\n✓ Некоторые варианты РАБОТАЮТ!")
        print("Можно использовать рабочий вариант в коде")
    else:
        print("\n❌ ВСЕ варианты провалились")
        print("Проблема в Windows Security")

    input("\nНажмите Enter...")

if __name__ == "__main__":
    main()
