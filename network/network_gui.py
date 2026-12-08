"""
network_gui.py — графический интерфейс для сетевой игры.
"""
import tkinter as tk
from tkinter import messagebox
import threading
import sys
import os

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from protocol import send_message, receive_message, MSG_SHOT, MSG_RESULT, MSG_GAME_OVER, MSG_FLEET_READY
from core.board import Board, EMPTY, SHIP, MISS, HIT, FLEET_SIZES, HORIZONTAL, VERTICAL

LETTERS = "АБВГДЕЖЗИК"
CELL_SIZE = 40
GRID_OFFSET_X = 40
GRID_OFFSET_Y = 60
BOARD_WIDTH = CELL_SIZE * 10


class NetworkGuiApp:
    def __init__(self, root, sock, player_name, is_host):
        self.root = root
        self.sock = sock
        self.player_name = player_name
        self.is_host = is_host

        self.root.title("Морской бой")
        self.root.resizable(False, False)

        self.phase = "placement"
        self.orientation = HORIZONTAL
        self.my_turn = is_host
        self.game_over = False
        self.fleet_ready = False
        self.enemy_fleet_ready = False

        self.my_board = Board()
        self.enemy_board = Board()
        self.current_ship_index = 0

        self._create_widgets()
        self._draw_boards()
        self._update_status()

        print(f"[{player_name}] GUI запущен, is_host={is_host}")
        self.network_thread = threading.Thread(target=self._network_loop, daemon=True)
        self.network_thread.start()

    def _create_widgets(self):
        frame = tk.Frame(self.root)
        frame.pack(padx=10, pady=10)

        tk.Label(frame, text="Ваше поле", font=("Arial", 14, "bold")).grid(row=0, column=0, columnspan=10, pady=(0, 5))
        tk.Label(frame, text="Поле противника", font=("Arial", 14, "bold")).grid(row=0, column=11, columnspan=10, pady=(0, 5))

        self.my_canvas = tk.Canvas(frame, width=GRID_OFFSET_X + BOARD_WIDTH + 10, height=GRID_OFFSET_Y + BOARD_WIDTH + 10, bg="white")
        self.my_canvas.grid(row=1, column=0, columnspan=10)
        self.my_canvas.bind("<Button-1>", self._on_my_board_click)

        self.enemy_canvas = tk.Canvas(frame, width=GRID_OFFSET_X + BOARD_WIDTH + 10, height=GRID_OFFSET_Y + BOARD_WIDTH + 10, bg="white")
        self.enemy_canvas.grid(row=1, column=11, columnspan=10)
        self.enemy_canvas.bind("<Button-1>", self._on_enemy_board_click)

        btn_frame = tk.Frame(self.root)
        btn_frame.pack(pady=5)

        self.orientation_btn = tk.Button(btn_frame, text="Ориентация: горизонтально", command=self._toggle_orientation)
        self.orientation_btn.pack(side=tk.LEFT, padx=5)

        tk.Button(btn_frame, text="Расставить случайно", command=self._place_randomly).pack(side=tk.LEFT, padx=5)
        tk.Button(btn_frame, text="Новая игра", command=self._new_game).pack(side=tk.LEFT, padx=5)

        self.status_var = tk.StringVar()
        status_bar = tk.Label(self.root, textvariable=self.status_var, bd=1, relief=tk.SUNKEN, anchor=tk.W)
        status_bar.pack(side=tk.BOTTOM, fill=tk.X)

    def _draw_boards(self):
        self._draw_single_board(self.my_canvas, self.my_board, True, "Ваше поле")
        self._draw_single_board(self.enemy_canvas, self.enemy_board, False, "Поле противника")

    def _draw_single_board(self, canvas, board, show_ships, title):
        canvas.delete("all")
        canvas.create_text(GRID_OFFSET_X + BOARD_WIDTH // 2, 20, text=title, font=("Arial", 12, "bold"))

        for i, letter in enumerate(LETTERS):
            canvas.create_text(GRID_OFFSET_X + CELL_SIZE * i + CELL_SIZE // 2, GRID_OFFSET_Y - 15, text=letter, font=("Arial", 10, "bold"))

        for i in range(10):
            canvas.create_text(GRID_OFFSET_X - 20, GRID_OFFSET_Y + CELL_SIZE * i + CELL_SIZE // 2, text=str(i), font=("Arial", 10, "bold"))

        for y in range(10):
            for x in range(10):
                cell = board.grid[y][x]
                cell_x = GRID_OFFSET_X + CELL_SIZE * x
                cell_y = GRID_OFFSET_Y + CELL_SIZE * y

                if cell == SHIP and show_ships:
                    fill_color = "lightblue"
                elif cell == MISS:
                    fill_color = "lightgray"
                elif cell == HIT:
                    fill_color = "red"
                else:
                    fill_color = "white"

                canvas.create_rectangle(cell_x, cell_y, cell_x + CELL_SIZE, cell_y + CELL_SIZE, fill=fill_color, outline="black", width=1)

                if cell == EMPTY or (cell == SHIP and not show_ships):
                    canvas.create_text(cell_x + CELL_SIZE // 2, cell_y + CELL_SIZE // 2, text=".", font=("Arial", 14))
                elif cell == SHIP and show_ships:
                    canvas.create_text(cell_x + CELL_SIZE // 2, cell_y + CELL_SIZE // 2, text="S", font=("Arial", 14, "bold"), fill="darkblue")
                elif cell == MISS:
                    canvas.create_text(cell_x + CELL_SIZE // 2, cell_y + CELL_SIZE // 2, text="O", font=("Arial", 14), fill="gray")
                elif cell == HIT:
                    canvas.create_text(cell_x + CELL_SIZE // 2, cell_y + CELL_SIZE // 2, text="X", font=("Arial", 16, "bold"), fill="darkred")

        if self.phase == "placement" and show_ships:
            if self.current_ship_index < len(FLEET_SIZES):
                size = FLEET_SIZES[self.current_ship_index]
                canvas.create_text(GRID_OFFSET_X + BOARD_WIDTH // 2, GRID_OFFSET_Y + BOARD_WIDTH // 2, text=f"Ставим {size}-палубный", font=("Arial", 14, "bold"), fill="gray")

    def _on_my_board_click(self, event):
        if self.phase != "placement":
            return
        x = (event.x - GRID_OFFSET_X) // CELL_SIZE
        y = (event.y - GRID_OFFSET_Y) // CELL_SIZE
        if not (0 <= x < 10 and 0 <= y < 10):
            return
        if self.current_ship_index >= len(FLEET_SIZES):
            return
        size = FLEET_SIZES[self.current_ship_index]
        if self.my_board.place_ship(x, y, size, self.orientation):
            self.current_ship_index += 1
            self._draw_boards()
            self._update_status()
            if self.my_board.is_fleet_complete():
                self.fleet_ready = True
                print(f"[{self.player_name}] Флот готов, отправляю MSG_FLEET_READY")
                send_message(self.sock, {"action": MSG_FLEET_READY})
                self._check_both_ready()
                self._update_status()

    def _on_enemy_board_click(self, event):
        if self.phase != "battle" or not self.my_turn or self.game_over:
            return
        x = (event.x - GRID_OFFSET_X) // CELL_SIZE
        y = (event.y - GRID_OFFSET_Y) // CELL_SIZE
        if not (0 <= x < 10 and 0 <= y < 10):
            return
        if self.enemy_board.grid[y][x] != EMPTY:
            return
        send_message(self.sock, {"action": MSG_SHOT, "x": x, "y": y})
        self.my_turn = False
        self._update_status()

    def _toggle_orientation(self):
        if self.orientation == HORIZONTAL:
            self.orientation = VERTICAL
            self.orientation_btn.config(text="Ориентация: вертикально")
        else:
            self.orientation = HORIZONTAL
            self.orientation_btn.config(text="Ориентация: горизонтально")

    def _place_randomly(self):
        self.my_board = Board()
        self.my_board.place_fleet_randomly()
        self.current_ship_index = len(FLEET_SIZES)
        self.fleet_ready = True
        print(f"[{self.player_name}] Расстановка случайная, отправляю MSG_FLEET_READY")
        send_message(self.sock, {"action": MSG_FLEET_READY})
        self._check_both_ready()
        self._draw_boards()
        self._update_status()

    def _new_game(self):
        self.my_board = Board()
        self.enemy_board = Board()
        self.phase = "placement"
        self.current_ship_index = 0
        self.fleet_ready = False
        self.enemy_fleet_ready = False
        self.my_turn = self.is_host
        self.game_over = False
        self._draw_boards()
        self._update_status()

    def _update_status(self):
        if self.phase == "placement":
            if self.fleet_ready:
                self.status_var.set("Ожидание противника... Ваш флот готов.")
            else:
                size = FLEET_SIZES[self.current_ship_index] if self.current_ship_index < len(FLEET_SIZES) else 0
                self.status_var.set(f"Расстановка: кликайте по СВОЕМУ полю. Ставим {size}-палубный.")
        elif self.phase == "battle":
            if self.game_over:
                self.status_var.set("Игра окончена!")
            elif self.my_turn:
                self.status_var.set("Ваш ход: кликайте по ПОЛЮ ПРОТИВНИКА.")
            else:
                self.status_var.set("Ход противника... Ожидайте.")
        else:
            self.status_var.set("Игра окончена.")

    def _network_loop(self):
        print(f"[{self.player_name}] Сетевой цикл запущен")
        try:
            while True:
                print(f"[{self.player_name}] Жду сообщение...")
                msg = receive_message(self.sock)
                if msg is None:
                    print(f"[{self.player_name}] Соединение закрыто")
                    self.root.after(0, lambda: messagebox.showerror("Ошибка", "Противник отключился!"))
                    break
                
                action = msg.get("action")
                print(f"[{self.player_name}] Получено: '{action}'")
                
                if action == MSG_FLEET_READY:
                    print(f"[{self.player_name}] Противник готов! enemy_fleet_ready=True")
                    self.enemy_fleet_ready = True
                    self.root.after(0, self._check_both_ready)
                elif action == MSG_SHOT:
                    x, y = msg["x"], msg["y"]
                    result = self.my_board.receive_shot(x, y)
                    send_message(self.sock, {"action": MSG_RESULT, "x": x, "y": y, **result})
                    self.root.after(0, self._draw_boards)
                    if result["game_over"]:
                        self.game_over = True
                        self.phase = "game_over"
                        self.root.after(0, lambda: self.status_var.set("Противник победил!"))
                        send_message(self.sock, {"action": MSG_GAME_OVER, "winner": "противник"})
                        break
                    # Если противник промахнулся — теперь наш ход
                    if result["outcome"] == "miss":
                        self.my_turn = True
                        self.root.after(0, self._update_status)
                elif action == MSG_RESULT:
                    x, y = msg["x"], msg["y"]
                    outcome = msg["outcome"]
                    if outcome == "miss":
                        self.enemy_board.grid[y][x] = MISS
                    elif outcome == "hit":
                        self.enemy_board.grid[y][x] = HIT
                    else:
                        self.enemy_board.grid[y][x] = HIT
                        for cx, cy in msg.get("cells", []):
                            self.enemy_board.grid[cy][cx] = HIT
                        self._mark_around_sunk(self.enemy_board, msg.get("cells", []))
                    self.root.after(0, self._draw_boards)
                    if msg.get("game_over"):
                        self.game_over = True
                        self.phase = "game_over"
                        self.root.after(0, lambda: self.status_var.set("Вы победили!"))
                        break
                    if outcome != "miss":
                        self.my_turn = True
                    else:
                        self.my_turn = False
                    self.root.after(0, self._update_status)
                elif action == MSG_GAME_OVER:
                    self.game_over = True
                    self.phase = "game_over"
                    winner = msg.get("winner", "неизвестно")
                    self.root.after(0, lambda w=winner: self.status_var.set(f"Игра окончена. Победитель: {w}"))
                    break

        except Exception as e:
            print(f"[{self.player_name}] Ошибка сети: {e}")
            self.root.after(0, lambda: messagebox.showerror("Ошибка сети", str(e)))

    def _check_both_ready(self):
        print(f"[{self.player_name}] Проверка: fleet_ready={self.fleet_ready}, enemy_fleet_ready={self.enemy_fleet_ready}")
        if self.fleet_ready and self.enemy_fleet_ready:
            print(f"[{self.player_name}] Оба готовы! Переход в battle")
            self.phase = "battle"
            self._update_status()

    def _mark_around_sunk(self, board, ship_cells):
        for cx, cy in ship_cells:
            for dy in (-1, 0, 1):
                for dx in (-1, 0, 1):
                    nx, ny = cx + dx, cy + dy
                    if 0 <= nx < board.size and 0 <= ny < board.size:
                        if board.grid[ny][nx] == EMPTY:
                            board.grid[ny][nx] = MISS


def start_network_gui(sock, player_name, is_host):
    root = tk.Tk()
    app = NetworkGuiApp(root, sock, player_name, is_host)
    root.mainloop()
