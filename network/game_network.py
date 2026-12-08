"""
game_network.py — сетевая игра с отображением полей.
"""

import sys
import os
import socket

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from protocol import send_message, receive_message, MSG_SHOT, MSG_RESULT, MSG_GAME_OVER
from core.board import Board, EMPTY, SHIP, MISS, HIT
from network.connection import (
    create_server, accept_client, create_client,
    handshake_host, handshake_client, close_connection, PORT
)

LETTERS = "АБВГДЕЖЗИК"


def parse_shot(raw):
    """Разбирает ввод вида 'А5', 'б3', 'к9' и возвращает (x, y)."""
    raw = raw.strip().upper().replace(" ", "")
    if len(raw) != 2:
        return None
    letter, digit = raw[0], raw[1]
    if letter not in LETTERS:
        return None
    if not digit.isdigit():
        return None
    x = LETTERS.index(letter)
    y = int(digit)
    if not (0 <= y <= 9):
        return None
    return x, y


def mark_around_sunk(board, ship_cells):
    """Помечает пустые клетки вокруг потопленного корабля как MISS."""
    for cx, cy in ship_cells:
        for dy in (-1, 0, 1):
            for dx in (-1, 0, 1):
                nx, ny = cx + dx, cy + dy
                if 0 <= nx < board.size and 0 <= ny < board.size:
                    if board.grid[ny][nx] == EMPTY:
                        board.grid[ny][nx] = MISS


def print_board(board, title, show_ships):
    """Выводит поле с ASCII-символами."""
    print()
    print("=" * 45, title, "=" * 45)
    print("     " + "  ".join(LETTERS))
    for y in range(board.size):
        row = str(y).rjust(2) + "  "
        for x in range(board.size):
            cell = board.grid[y][x]
            if cell == EMPTY:
                row += " . "
            elif cell == SHIP:
                if show_ships:
                    row += " S "
                else:
                    row += " . "
            elif cell == MISS:
                row += " O "
            elif cell == HIT:
                row += " X "
            else:
                row += " ? "
        print(row)
    print("=" * 100)


def print_both_boards(my_board, enemy_board, my_name, enemy_name):
    """Показывает оба поля."""
    print_board(my_board, "Ваше поле (" + my_name + ")", True)
    print_board(enemy_board, "Поле противника (" + enemy_name + ")", False)


def run_as_host(sock, host_name, client_name):
    """Хост делает ходы и ждёт ходы от клиента."""
    board_host = Board()
    board_host.place_fleet_randomly()
    board_client = Board()
    board_client.place_fleet_randomly()

    print_both_boards(board_host, board_client, host_name, client_name)
    print()
    print("Игра начинается! Вы ходите первым.")
    print()

    while True:
        try:
            raw = input(host_name + ", ваш выстрел (например, А5): ")
            coords = parse_shot(raw)
            if coords is None:
                print("Неверный формат. Введите букву столбца (А-К) и цифру строки (0-9), например: А5")
                continue
            x, y = coords
        except (ValueError, EOFError):
            print("Ошибка ввода")
            continue

        send_message(sock, {"action": MSG_SHOT, "x": x, "y": y})

        msg = receive_message(sock)
        if msg is None:
            print("Клиент отключился!")
            break

        if msg["action"] == MSG_RESULT:
            outcome = msg["outcome"]
            if outcome == "miss":
                board_client.grid[y][x] = MISS
                print("Вы: " + LETTERS[x] + str(y) + " - мимо.")
            elif outcome == "hit":
                board_client.grid[y][x] = HIT
                print("Вы: " + LETTERS[x] + str(y) + " - попадание! Ходите снова.")
            else:
                board_client.grid[y][x] = HIT
                ship_cells = msg.get("cells", [])
                for cx, cy in ship_cells:
                    board_client.grid[cy][cx] = HIT
                mark_around_sunk(board_client, ship_cells)
                print("Вы: " + LETTERS[x] + str(y) + " - убил!")

            print_both_boards(board_host, board_client, host_name, client_name)

            if msg.get("game_over"):
                print("Вы победили!")
                break

            if outcome != "miss":
                continue

        print("Ход противника...")
        msg = receive_message(sock)
        if msg is None:
            print("Клиент отключился!")
            break

        if msg["action"] == MSG_SHOT:
            cx, cy = msg["x"], msg["y"]
            result = board_host.receive_shot(cx, cy)
            send_message(sock, {"action": MSG_RESULT, "x": cx, "y": cy, **result})

            outcome = result["outcome"]
            if outcome == "miss":
                print("Клиент: " + LETTERS[cx] + str(cy) + " - мимо. Ваш ход!")
            elif outcome == "hit":
                print("Клиент: " + LETTERS[cx] + str(cy) + " - попал! Он ходит снова.")
            else:
                print("Клиент: " + LETTERS[cx] + str(cy) + " - убил ваш корабль!")

            print_both_boards(board_host, board_client, host_name, client_name)

            if result["game_over"]:
                print("Клиент победил!")
                break

            if outcome != "miss":
                while True:
                    msg = receive_message(sock)
                    if msg is None:
                        print("Клиент отключился!")
                        return
                    if msg["action"] == MSG_SHOT:
                        cx, cy = msg["x"], msg["y"]
                        result = board_host.receive_shot(cx, cy)
                        send_message(sock, {"action": MSG_RESULT, "x": cx, "y": cy, **result})
                        outcome = result["outcome"]
                        if outcome == "miss":
                            print("Клиент: " + LETTERS[cx] + str(cy) + " - мимо. Ваш ход!")
                            print_both_boards(board_host, board_client, host_name, client_name)
                            break
                        elif outcome == "hit":
                            print("Клиент: " + LETTERS[cx] + str(cy) + " - попал!")
                            print_both_boards(board_host, board_client, host_name, client_name)
                        else:
                            print("Клиент: " + LETTERS[cx] + str(cy) + " - убил!")
                            print_both_boards(board_host, board_client, host_name, client_name)
                            if result["game_over"]:
                                print("Клиент победил!")
                                return


def run_as_client(sock, client_name, host_name):
    """Клиент ждёт ходы от хоста и делает свои ходы."""
    board_client = Board()
    board_client.place_fleet_randomly()
    board_host = Board()
    board_host.place_fleet_randomly()

    print_both_boards(board_client, board_host, client_name, host_name)
    print()
    print("Ожидание ходов хоста...")
    print()

    while True:
        msg = receive_message(sock)
        if msg is None:
            print("Хост отключился!")
            break

        if msg["action"] == MSG_SHOT:
            x, y = msg["x"], msg["y"]
            result = board_client.receive_shot(x, y)
            send_message(sock, {"action": MSG_RESULT, "x": x, "y": y, **result})

            outcome = result["outcome"]
            if outcome == "miss":
                print("Хост: " + LETTERS[x] + str(y) + " - мимо. Ваш ход!")
            elif outcome == "hit":
                print("Хост: " + LETTERS[x] + str(y) + " - попал! Он ходит снова.")
            else:
                print("Хост: " + LETTERS[x] + str(y) + " - убил ваш корабль!")

            print_both_boards(board_client, board_host, client_name, host_name)

            if result["game_over"]:
                print("Хост победил!")
                break

            if outcome != "miss":
                continue

        try:
            raw = input(client_name + ", ваш выстрел (например, А5): ")
            coords = parse_shot(raw)
            if coords is None:
                print("Неверный формат.")
                continue
            x, y = coords
        except (ValueError, EOFError):
            print("Ошибка ввода")
            continue

        send_message(sock, {"action": MSG_SHOT, "x": x, "y": y})

        msg = receive_message(sock)
        if msg is None:
            print("Хост отключился!")
            break

        if msg["action"] == MSG_RESULT:
            outcome = msg["outcome"]
            if outcome == "miss":
                board_host.grid[y][x] = MISS
                print("Вы: " + LETTERS[x] + str(y) + " - мимо.")
            elif outcome == "hit":
                board_host.grid[y][x] = HIT
                print("Вы: " + LETTERS[x] + str(y) + " - попадание! Ходите снова.")
            else:
                board_host.grid[y][x] = HIT
                ship_cells = msg.get("cells", [])
                for cx, cy in ship_cells:
                    board_host.grid[cy][cx] = HIT
                mark_around_sunk(board_host, ship_cells)
                print("Вы: " + LETTERS[x] + str(y) + " - убил!")

            print_both_boards(board_client, board_host, client_name, host_name)

            if msg.get("game_over"):
                print("Вы победили!")
                break

            if outcome != "miss":
                while True:
                    try:
                        raw = input(client_name + ", ваш выстрел (например, А5): ")
                        coords = parse_shot(raw)
                        if coords is None:
                            print("Неверный формат.")
                            continue
                        x, y = coords
                    except (ValueError, EOFError):
                        print("Ошибка ввода")
                        continue

                    send_message(sock, {"action": MSG_SHOT, "x": x, "y": y})
                    msg = receive_message(sock)
                    if msg is None:
                        print("Хост отключился!")
                        return
                    if msg["action"] == MSG_RESULT:
                        outcome = msg["outcome"]
                        if outcome == "miss":
                            board_host.grid[y][x] = MISS
                            print("Вы: " + LETTERS[x] + str(y) + " - мимо.")
                            print_both_boards(board_client, board_host, client_name, host_name)
                            break
                        elif outcome == "hit":
                            board_host.grid[y][x] = HIT
                            print("Вы: " + LETTERS[x] + str(y) + " - попадание!")
                            print_both_boards(board_client, board_host, client_name, host_name)
                        else:
                            board_host.grid[y][x] = HIT
                            ship_cells = msg.get("cells", [])
                            for cx, cy in ship_cells:
                                board_host.grid[cy][cx] = HIT
                            mark_around_sunk(board_host, ship_cells)
                            print("Вы: " + LETTERS[x] + str(y) + " - убил!")
                            print_both_boards(board_client, board_host, client_name, host_name)
                            if msg.get("game_over"):
                                print("Вы победили!")
                                return


def start_host_game(host_name):
    """Точка входа для хоста."""
    server_sock = create_server()
    try:
        client_sock = accept_client(server_sock)
        info = handshake_host(client_sock, host_name)
        run_as_host(client_sock, host_name, info["name"])
    finally:
        close_connection(client_sock)
        close_connection(server_sock)


def start_client_game(server_ip, client_name):
    """Точка входа для клиента."""
    try:
        client_sock = create_client(server_ip)
    except ConnectionRefusedError:
        raise ConnectionError("Не удалось подключиться к " + server_ip + ":" + str(PORT))
    except socket.gaierror:
        raise ConnectionError("Некорректный адрес: " + server_ip)

    try:
        info = handshake_client(client_sock, client_name)
        run_as_client(client_sock, client_name, info["name"])
    finally:
        close_connection(client_sock)
