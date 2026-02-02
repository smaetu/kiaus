#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Расширенный тест TCP - проверка разных сценариев
"""
import socket
import sys

def test_connection(host, port, description):
    """Тест одного подключения"""
    print(f"\n{'='*60}")
    print(f"ТЕСТ: {description}")
    print(f"Подключение к {host}:{port}")
    print(f"{'='*60}")

    try:
        sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        sock.settimeout(3)

        print(f"✓ Сокет создан")

        sock.connect((host, port))

        print(f"✓ УСПЕХ! Подключено к {host}:{port}")
        print(f"  Локальный: {sock.getsockname()}")
        print(f"  Удаленный: {sock.getpeername()}")

        sock.close()
        return True

    except PermissionError as e:
        print(f"❌ WinError 10013 - Блокировка доступа!")
        print(f"   {e}")
        return False

    except socket.timeout:
        print(f"⏱ Таймаут - устройство не отвечает")
        return False

    except ConnectionRefusedError:
        print(f"⚠ Отказано - порт закрыт (но подключение НЕ заблокировано!)")
        return False

    except OSError as e:
        if "10013" in str(e):
            print(f"❌ WinError 10013 - Блокировка доступа!")
        else:
            print(f"❌ Ошибка: {e}")
        return False

    except Exception as e:
        print(f"❌ {type(e).__name__}: {e}")
        return False

def main():
    print("="*60)
    print("РАСШИРЕННЫЙ TCP ТЕСТ")
    print("="*60)
    print()
    print("Проверяем что именно блокируется:")
    print("1. Локальное подключение (localhost)")
    print("2. Google DNS (8.8.8.8:53)")
    print("3. Ваше устройство на порту 80")
    print("4. Ваше устройство на порту 30001")
    print()

    results = {}

    # Тест 1: localhost:80 (должен работать или отказать, но НЕ 10013)
    results['localhost'] = test_connection('127.0.0.1', 80,
                                          'Localhost:80 (проверка базовой работы сокетов)')

    # Тест 2: Google DNS (должен работать если интернет есть)
    results['google'] = test_connection('8.8.8.8', 53,
                                       'Google DNS (проверка внешних подключений)')

    # Тест 3: Устройство на стандартном порту
    results['device_80'] = test_connection('194.1.1.101', 80,
                                          'Ваше устройство:80 (проверка IP)')

    # Тест 4: Устройство на целевом порту
    results['device_30001'] = test_connection('194.1.1.101', 30001,
                                             'Ваше устройство:30001 (целевой порт)')

    # Анализ результатов
    print("\n" + "="*60)
    print("АНАЛИЗ РЕЗУЛЬТАТОВ")
    print("="*60)

    if all(v == False for v in results.values()):
        print("\n❌ ВСЕ ТЕСТЫ ПРОВАЛИЛИСЬ!")
        print("   Антивирус ПОЛНОСТЬЮ блокирует Python от сети!")
        print()
        print("РЕШЕНИЕ:")
        print("1. Найдите какой антивирус установлен")
        print("2. Добавьте python.exe в исключения")
        print("3. Или временно ПОЛНОСТЬЮ отключите антивирус")

    elif results['localhost'] and results['google'] and not results['device_30001']:
        print("\n⚠ Блокируется только подключение к 194.1.1.101:30001")
        print("   Возможно:")
        print("   1. Антивирус блокирует этот конкретный IP/порт")
        print("   2. Есть правило блокирующее локальную сеть 194.1.1.x")
        print("   3. VPN активен и блокирует локальную сеть")

    elif results['localhost'] and not results['google']:
        print("\n⚠ Блокируются внешние подключения")
        print("   Антивирус блокирует доступ в интернет для Python")

    else:
        print("\n✓ Некоторые подключения работают!")
        print("\nРезультаты:")
        for name, result in results.items():
            status = "✓ OK" if result else "❌ FAIL"
            print(f"  {name}: {status}")

    print("\n" + "="*60)
    input("\nНажмите Enter для выхода...")

if __name__ == "__main__":
    main()
