"""
game_network.py — запуск сетевой игры.

Интегрирует сетевое соединение с игровой логикой (Game) и
сетевым игроком (RemotePlayer).
"""

import sys
import os
import socket

# Добавляем корневую папку проекта в путь, чтобы импорты работали
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from protocol import send_message, receive_message, MSG_FLEET_READY, MSG_GAME_OVER
from core.game import Game, RemotePlayer, HumanPlayer
from core.board import Board
from network.connection import (
    create_server, accept_client, create_client,
    handshake_host, handshake_client, close_connection, PORT
)


def wait_for_fleet_ready(sock: socket.socket, player_name: str) -> None:
    """Ждёт, пока игрок расставит корабли и нажмёт 'Готово'."""
    print(f"[{player_name}] Ожидаю расстановки флота...")
    msg = receive_message(sock)
    if msg is None or msg.get("action") != MSG_FLEET_READY:
        raise ConnectionError("Игрок не отправил fleet_ready")
    print(f"[{player_name}] Флот готов!")


def send_fleet_ready(sock: socket.socket) -> None:
    """Отправляет сообщение о готовности флота."""
    send_message(sock, {"action": MSG_FLEET_READY})


def run_network_game_as_host(sock: socket.socket, host_name: str, client_name: str) -> None:
    """
    Запускает игру для хоста (сервера).
    Хост создаёт своё поле, расставляет корабли, ждёт клиента.
    """
    # Создаём поле хоста
    board_host = Board()
    # TODO: здесь должна быть расстановка кораблей (через GUI или автоматически)
    # Для теста можно использовать board_host.place_fleet_random()
    
    # Создаём поле клиента (для RemotePlayer)
    board_client = Board()
    # TODO: аналогично, расстановка кораблей клиента
    
    # Создаём игроков
    # HumanPlayer — локальный игрок (хост)
    # RemotePlayer — удалённый игрок (клиент)
    human = HumanPlayer(host_name)
    remote = RemotePlayer(client_name, sock, sys.modules['protocol'])
    
    # Запускаем игру
    game = Game(human, remote, board_host, board_client)
    winner = game.run()
    
    print(f"Победитель: {winner.name}")
    send_message(sock, {
        "action": MSG_GAME_OVER,
        "winner": winner.name,
    })


def run_network_game_as_client(sock: socket.socket, client_name: str, host_name: str) -> None:
    """
    Запускает игру для клиента.
    Клиент создаёт своё поле, расставляет корабли, подключается к хосту.
    """
    # Создаём поле клиента
    board_client = Board()
    # TODO: расстановка кораблей
    
    # Создаём поле хоста (для RemotePlayer)
    board_host = Board()
    # TODO: расстановка кораблей хоста
    
    # Создаём игроков
    human = HumanPlayer(client_name)
    remote = RemotePlayer(host_name, sock, sys.modules['protocol'])
    
    # Запускаем игру
    game = Game(human, remote, board_client, board_host)
    winner = game.run()
    
    print(f"Победитель: {winner.name}")


def start_host_game(host_name: str) -> None:
    """Точка входа для хоста: создаёт сервер, ждёт клиента, запускает игру."""
    import socket as socket_module
    
    server_sock = create_server()
    try:
        client_sock = accept_client(server_sock)
        handshake_host(client_sock, host_name)
        
        # Ждём, пока клиент расставит корабли
        wait_for_fleet_ready(client_sock, "Клиент")
        
        # TODO: здесь хост расставляет свои корабли (через GUI)
        # После расстановки отправляем fleet_ready
        send_fleet_ready(client_sock)
        
        # Запускаем игру
        run_network_game_as_host(client_sock, host_name, "Игрок 2")
    finally:
        close_connection(client_sock)
        close_connection(server_sock)


def start_client_game(server_ip: str, client_name: str) -> None:
    """Точка входа для клиента: подключается к серверу, запускает игру."""
    import socket as socket_module
    
    try:
        client_sock = create_client(server_ip)
    except ConnectionRefusedError:
        raise ConnectionError(
            f"Не удалось подключиться к {server_ip}:{PORT}\n"
            "Возможные причины:\n"
            "1. Хост ещё не запустил сервер\n"
            "2. Неверный IP-адрес\n"
            "3. Брандмауэр Windows блокирует порт 5555"
        )
    except socket_module.gaierror:
        raise ConnectionError(
            f"Не удалось разрешить адрес '{server_ip}'\n"
            "Проверьте правильность IP-адреса."
        )
    except Exception as e:
        raise ConnectionError(f"Ошибка подключения: {e}")
    
    try:
        handshake_client(client_sock, client_name)
        
        # Клиент расставляет корабли
        # TODO: здесь клиент расставляет свои корабли (через GUI)
        # После расстановки отправляем fleet_ready
        send_fleet_ready(client_sock)
        
        # Ждём, пока хост расставит корабли
        wait_for_fleet_ready(client_sock, "Хост")
        
        # Запускаем игру
        run_network_game_as_client(client_sock, client_name, "Игрок 1")
    finally:
        close_connection(client_sock)
