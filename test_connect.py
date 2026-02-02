import socket
s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
s.settimeout(5)
try:
    s.connect(("194.1.1.101", 30001))
    print("OK! Подключение успешно")
    s.close()
except Exception as e:
    print(f"Ошибка: {e}")
input("Нажмите Enter...")
