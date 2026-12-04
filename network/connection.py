"""
connection.py — создание TCP-соединения между двумя игроками.

Сервер (хост) слушает порт 5555 и ждёт подключения.
Клиент подключается к IP-адресу сервера (из Radmin VPN).
После соединения происходит рукопожатие (hello/welcome).
"""

import socket
from protocol import send_message, receive_message, MSG_HELLO, MSG_WELCOME, MSG_ERROR

# Порт для сетевой игры (можно менять, но должен совпадать у обоих игроков)
PORT = 5555
# Буфер для listen() — сколько подключений ждать в очереди
BACKLOG = 1


def create_server() -> socket.socket:
    """Создаёт серверный сокет и начинает слушать подключения."""
    server_sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    # Разрешаем переиспользовать порт (если сервер перезапускается)
    server_sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    # Слушаем на всех интерфейсах (0.0.0.0), чтобы Radmin VPN мог подключиться
    server_sock.bind(('0.0.0.0', PORT))
    server_sock.listen(BACKLOG)
    print(f"[Сервер] Ожидаю подключения на порту {PORT}...")
    return server_sock


def accept_client(server_sock: socket.socket) -> socket.socket:
    """Ждёт подключения клиента и возвращает сокет соединения."""
    client_sock, addr = server_sock.accept()
    print(f"[Сервер] Клиент подключился: {addr}")
    return client_sock


def create_client(server_ip: str) -> socket.socket:
    """Создаёт клиентский сокет и подключается к серверу."""
    client_sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    print(f"[Клиент] Подключение к {server_ip}:{PORT}...")
    client_sock.connect((server_ip, PORT))
    print(f"[Клиент] Подключено!")
    return client_sock


def handshake_host(client_sock: socket.socket, host_name: str) -> dict:
    """
    Рукопожатие для хоста (сервера).
    1. Получает hello от клиента (с именем игрока).
    2. Отправляет welcome (с именем хоста и флагом who_goes_first).
    """
    # Ждём приветствие от клиента
    msg = receive_message(client_sock)
    if msg is None or msg.get("action") != MSG_HELLO:
        raise ConnectionError("Клиент не отправил приветствие")
    
    client_name = msg.get("name", "Игрок 2")
    print(f"[Сервер] Клиент представился: {client_name}")
    
    # Отправляем welcome (хост ходит первым)
    welcome = {
        "action": MSG_WELCOME,
        "your_turn_first": True,  # хост ходит первым
        "name": host_name,
    }
    send_message(client_sock, welcome)
    
    return {"name": client_name, "host_name": host_name}


def handshake_client(client_sock: socket.socket, client_name: str) -> dict:
    """
    Рукопожатие для клиента.
    1. Отправляет hello (с именем игрока).
    2. Получает welcome от хоста.
    """
    # Отправляем приветствие
    hello = {
        "action": MSG_HELLO,
        "name": client_name,
    }
    send_message(client_sock, hello)
    print(f"[Клиент] Отправлено приветствие: {client_name}")
    
    # Ждём welcome от хоста
    msg = receive_message(client_sock)
    if msg is None or msg.get("action") != MSG_WELCOME:
        raise ConnectionError("Сервер не отправил welcome")
    
    host_name = msg.get("name", "Игрок 1")
    who_goes_first = msg.get("your_turn_first", True)
    print(f"[Клиент] Хост: {host_name}, ходишь первым: {who_goes_first}")
    
    return {"name": host_name, "client_name": client_name, "who_goes_first": who_goes_first}


def close_connection(sock: socket.socket) -> None:
    """Корректно закрывает соединение."""
    try:
        sock.close()
    except Exception:
        pass