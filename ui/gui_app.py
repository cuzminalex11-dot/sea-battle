"""
gui_app.py — графический интерфейс на Tkinter.

GUI не запускает Game.run() целиком: цикл mainloop() нельзя блокировать.
Вместо этого партия двигается по одному ходу — ход бота идёт по таймеру
root.after, ход человека — по клику мыши.
"""

import tkinter as tk

from core.board import Board, EMPTY, SHIP, MISS, HIT, FLEET_SIZES, HORIZONTAL, VERTICAL
from core.game import Game, Player, BotPlayer
from ui.console_ui import place_remaining_randomly

CELL = 34          # размер клетки в пикселях
MARGIN_X = 30      # отступ слева — под номера строк
MARGIN_Y = 40      # отступ сверху — под буквы столбцов
GAP = 60           # просвет между двумя полями

LETTERS = "АБВГДЕЖЗИК"

GUI_SYMBOLS = {EMPTY: "·", SHIP: "■", MISS: "◦", HIT: "✕"}
FILL = {EMPTY: "#e8f1fa", SHIP: "#4a6fa5", MISS: "#f6f6f1", HIT: "#e2b183"}


class GuiHumanPlayer(Player):
    """Человек за Tkinter. Выстрел «приносит» сам интерфейс: перед вызовом
    _play_turn он кладёт клетку в pending."""

    def __init__(self, name: str = "Вы"):
        self.name = name
        self.pending = None

    def get_shot(self) -> tuple[int, int]:
        return self.pending

    def on_result(self, x, y, result) -> None:
        pass  # сообщения показывает сам интерфейс

    def on_enemy_shot(self, x, y, result) -> None:
        pass


class SeaBattleApp:
    def __init__(self, root: tk.Tk):
        self.root = root
        root.title("Морской бой")

        board_w = self.size * CELL
        canvas_w = MARGIN_X + board_w + GAP + board_w + MARGIN_X
        canvas_h = MARGIN_Y + board_w + 20
        self.canvas = tk.Canvas(root, width=canvas_w, height=canvas_h, bg="white")
        self.canvas.pack()
        self.canvas.bind("<Button-1>", self.on_click)

        buttons = tk.Frame(root)
        buttons.pack(fill="x")
        self.ori_button = tk.Button(
            buttons, text="Ориентация: горизонтально",
            command=self.toggle_orientation)
        self.ori_button.pack(side="left", padx=5, pady=5)
        tk.Button(buttons, text="Расставить случайно",
                  command=self.random_placement).pack(side="left", padx=5)
        tk.Button(buttons, text="Новая игра",
                  command=self.new_game).pack(side="left", padx=5)

        self.status = tk.Label(root, text="", anchor="w", justify="left")
        self.status.pack(fill="x")
        self.status_text = ""

        self.new_game()

    @property
    def size(self) -> int:
        return 10

    @property
    def board_w(self) -> int:
        return self.size * CELL

    def origins(self) -> tuple[tuple[int, int], tuple[int, int]]:
        """Левые верхние углы двух полей на холсте."""
        return ((MARGIN_X, MARGIN_Y),
                (MARGIN_X + self.board_w + GAP, MARGIN_Y))

    # --- Жизненный цикл ---

    def new_game(self) -> None:
        self.my_board = Board()
        self.enemy_board = Board()
        self.enemy_board.place_fleet_randomly()
        self.pending = sorted(FLEET_SIZES, reverse=True)
        self.orientation = HORIZONTAL
        self.phase = "placement"     # placement -> battle -> finished
        self.human = GuiHumanPlayer()
        self.bot = BotPlayer("Бот")
        self.game = None
        self.ori_button.config(text="Ориентация: горизонтально")
        self.draw()
        self.set_status("Расстановка: кликайте по СВОЕМУ полю. "
                        "Кнопка сверху меняет ориентацию, "
                        "«Расставить случайно» — доверить борт компьютеру.")

    def start_battle(self) -> None:
        self.phase = "battle"
        self.game = Game(self.human, self.bot, self.my_board, self.enemy_board)
        self.draw()
        if self.game.players[self.game.current] is self.bot:
            self.set_status("Жребий: первым стреляет бот.")
            self.root.after(600, self._bot_step)
        else:
            self.set_status("Бой начался! Ваш ход: клик по полю противника.")

    def random_placement(self) -> None:
        if self.phase != "placement":
            return
        place_remaining_randomly(self.my_board, self.pending)
        self.pending = []
        self.start_battle()

    def toggle_orientation(self) -> None:
        if self.phase != "placement":
            return
        self.orientation = VERTICAL if self.orientation == HORIZONTAL else HORIZONTAL
        word = "вертикально" if self.orientation == VERTICAL else "горизонтально"
        self.ori_button.config(text=f"Ориентация: {word}")

    # --- Обработка кликов ---

    def on_click(self, event) -> None:
        pos = self._cell_at(event.x, event.y)
        if pos is None:
            return
        which, x, y = pos

        if self.phase == "placement":
            if which != "my":
                self.set_status("Сейчас расстановка — кликайте по своему полю.")
                return
            size = self.pending[0]
            if self.my_board.place_ship(x, y, size, self.orientation):
                self.pending.pop(0)
                if not self.pending:
                    self.start_battle()
                else:
                    self.set_status(
                        f"Корабль поставлен. Следующий: {self.pending[0]}-палубный "
                        f"(осталось кораблей: {len(self.pending)}).")
                self.draw()
            else:
                self.set_status("Здесь корабль не помещается: граница или соседний корабль.")

        elif self.phase == "battle":
            if which != "enemy" or self.game.finished:
                return
            if self.game.players[self.game.current] is not self.human:
                return  # ход бота — клики игнорируем
            self.human.pending = (x, y)
            self.game._play_turn()
            self.draw()
            if self.game.finished:
                self.finish()
                return
            if self.game.players[self.game.current] is self.bot:
                self.set_status(self._message_for_last_turn() + " Ход бота...")
                self.root.after(600, self._bot_step)
            else:
                self.set_status(self._message_for_last_turn() + " Ваш ход — снова!")

    # --- Ходы бота по таймеру ---

    def _bot_step(self) -> None:
        if self.game.finished:
            self.finish()
            return
        self.game._play_turn()
        self.draw()
        if self.game.finished:
            self.finish()
            return
        if self.game.players[self.game.current] is self.bot:
            self.set_status(self._message_for_last_turn() + " Бот ходит снова...")
            self.root.after(600, self._bot_step)
        else:
            self.set_status(self._message_for_last_turn() + " Ваш ход.")

    # --- Отрисовка ---

    def draw(self) -> None:
        self.canvas.delete("all")
        (mx, my), (ex, ey) = self.origins()
        self._draw_board(mx, my, self.my_board, hide=False, title="Ваше поле")
        # Туман войны снимается, когда партия закончена.
        hide = not (self.game is not None and self.game.finished)
        self._draw_board(ex, ey, self.enemy_board, hide=hide, title="Поле противника")

        if self.phase == "placement" and self.pending:
            self.canvas.create_text(
                ex + self.board_w // 2, ey + self.board_w // 2,
                text=f"Ставим {self.pending[0]}-палубный",
                font=("Arial", 14, "bold"), fill="#999999")

    def _draw_board(self, ox: int, oy: int, board: Board,
                    hide: bool, title: str) -> None:
        self.canvas.create_text(ox + self.board_w // 2, oy - 25, text=title,
                                font=("Arial", 11, "bold"))
        for i, ch in enumerate(LETTERS):
            self.canvas.create_text(ox + i * CELL + CELL // 2, oy - 8, text=ch)
        for y in range(board.size):
            self.canvas.create_text(ox - 12, oy + y * CELL + CELL // 2, text=str(y))
            for x in range(board.size):
                cell = board.grid[y][x]
                if hide and cell == SHIP:
                    cell = EMPTY
                x1, y1 = ox + x * CELL, oy + y * CELL
                self.canvas.create_rectangle(
                    x1, y1, x1 + CELL, y1 + CELL,
                    fill=FILL[cell], outline="#8a8a8a")
                self.canvas.create_text(
                    x1 + CELL // 2, y1 + CELL // 2, text=GUI_SYMBOLS[cell])

    # --- Вспомогательное ---

    def _cell_at(self, ex: int, ey: int):
        """Клик -> (которое поле, x, y) или None, если клик мимо полей."""
        (mx, my), (ex2, ey2) = self.origins()
        for origin, which in (((mx, my), "my"), ((ex2, ey2), "enemy")):
            ox, oy = origin
            if ox <= ex < ox + self.board_w and oy <= ey < oy + self.board_w:
                return which, (ex - ox) // CELL, (ey - oy) // CELL
        return None

    def _message_for_last_turn(self) -> str:
        x, y = self.game.last_shot
        cell_name = f"{LETTERS[x]}{y}"
        who = "Вы" if self.game.last_shooter == 0 else "Бот"
        outcome = self.game.last_result["outcome"]
        if outcome == "miss":
            return f"{who}: {cell_name} — мимо."
        if outcome == "hit":
            return f"{who}: {cell_name} — попадание!"
        return f"{who}: {cell_name} — убил!"

    def finish(self) -> None:
        if self.game.winner is self.human:
            text = "Победа! Все корабли противника потоплены."
        else:
            text = "Увы, бот выиграл. «Новая игра» — для реванша."
        text += (f" Выстрелов: вы — {self.game.shots[0]}, "
                 f"бот — {self.game.shots[1]}.")
        self.set_status(text)
        self.draw()  # перерисовка со снятым туманом войны

    def set_status(self, text: str) -> None:
        self.status_text = text
        self.status.config(text=text)


if __name__ == "__main__":
    root = tk.Tk()
    SeaBattleApp(root)
    root.mainloop()
