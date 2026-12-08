"""
game.py — игровой цикл: очередь ходов и определение победителя.

Game не знает, откуда приходят выстрелы: он общается с игроками
через единый интерфейс класса Player. Поэтому одна и та же игра
работает с человеком, ботом и сетевым соперником.
"""

import random

from .board import Board

# Стрелок, попавший в корабль, ходит снова (классическое правило).
# Если преподаватель требует «один выстрел на ход» — поменяйте на False.
SHOOT_AGAIN_ON_HIT = True


class Player:
    """Базовый класс игрока. Наследники обязаны реализовать два метода."""

    name = "Player"

    def get_shot(self) -> tuple[int, int]:
        """Вернуть (x, y) выстрела. Метод блокирующий: пока игрок
        не выбрал клетку, игра ждёт."""
        raise NotImplementedError

    def on_result(self, x: int, y: int, result: dict) -> None:
        """Сообщить игроку результат ЕГО выстрела."""
        raise NotImplementedError

    def on_enemy_shot(self, x: int, y: int, result: dict) -> None:
        """Сообщить игроку выстрел ПРОТИВНИКА по его полю."""
        raise NotImplementedError


class HumanPlayer(Player):
    """Игрок-человек. Откуда берётся ввод — решает интерфейс:
    он передаёт функции read_shot (ввод хода) и draw (перерисовку)."""

    def __init__(self, name: str, read_shot=None, draw=None):
        self.name = name
        # read_shot — функция без аргументов, возвращающая (x, y).
        # draw — функция без аргументов, обновляющая экран.
        self.read_shot = read_shot or self._read_numbers
        self.draw = draw or (lambda: None)
        self._last_result = None

    def _read_numbers(self) -> tuple[int, int]:
        """Резервный ввод двумя числами — работает без интерфейса."""
        while True:
            raw = input(f"{self.name}, ваш выстрел (два числа x и y): ")
            parts = raw.split()
            if len(parts) == 2 and all(p.isdigit() for p in parts):
                x, y = int(parts[0]), int(parts[1])
                if 0 <= x <= 9 and 0 <= y <= 9:
                    return x, y
            print("Введите два числа от 0 до 9, например: 3 5")

    def get_shot(self) -> tuple[int, int]:
        self.draw()  # перед каждым ходом показываем актуальную картину
        return self.read_shot()

    def on_result(self, x: int, y: int, result: dict) -> None:
        outcome = result["outcome"]
        if outcome == "miss":
            print("Мимо!")
        elif outcome == "hit":
            print("Попадание! Ходите снова.")
        else:
            print("Убил! Корабль противника потоплен.")

    def on_enemy_shot(self, x: int, y: int, result: dict) -> None:
        outcome = result["outcome"]
        if outcome == "miss":
            print(f"Противник стрелял в клетку ({x}, {y}) — мимо.")
        elif outcome == "hit":
            print(f"Противник попал в клетку ({x}, {y})!")
        else:
            print(f"Противник потопил ваш корабль! Клетки: {result['cells']}")


class BotPlayer(Player):
    """
    Бот «охотник-добиватель» с памятью направления.

    Охота: шахматный порядок, цвет выбирается монеткой один раз за партию.
    Добивание: пока у раненого корабля одна пробоина — пробуем случайного
    из нестрелянных соседей; как только две — направление известно,
    стреляем только по концам линии.
    """

    def __init__(self, name: str = "Bot", rng: random.Random | None = None):
        self.name = name
        self.rng = rng if rng is not None else random
        self.size = 10
        self.shots = [[False] * self.size for _ in range(self.size)]

        # Раненые корабли: список ГРУПП клеток. Каждая группа — один
        # раненый корабль. Обычно группа в списке одна, но если правила
        # «один выстрел на ход», раненых кораблей может быть несколько.
        self.wounded_ships: list[list[tuple[int, int]]] = []

        # План охоты строится один раз на всю партию.
        self._build_hunt_plan()

    def _build_hunt_plan(self) -> None:
        """Порядок охоты на всю партию: сначала один цвет шахматной доски,
        потом второй. Цвет — монеткой, порядок внутри цвета — перемешиванием."""
        even_cells = []   # (x + y) чётное
        odd_cells = []    # (x + y) нечётное
        for y in range(self.size):
            for x in range(self.size):
                if (x + y) % 2 == 0:
                    even_cells.append((x, y))
                else:
                    odd_cells.append((x, y))

        if self.rng.random() < 0.5:
            first, second = even_cells, odd_cells
        else:
            first, second = odd_cells, even_cells

        self.rng.shuffle(first)
        self.rng.shuffle(second)

        # Второй цвет — не страховка, а обязательная часть плана:
        # однопалубники могут целиком лежать на «чужом» цвете.
        self._hunt_plan = first + second

    def get_shot(self) -> tuple[int, int]:
        # 1. Добивание: есть раненые корабли — стреляем в них.
        shot = self._finish_shot()
        if shot is not None:
            return shot

        # 2. Охота по заранее построенному плану.
        while self._hunt_plan:
            x, y = self._hunt_plan.pop()
            if not self.shots[y][x]:
                return x, y

        raise RuntimeError("Боту негде стрелять: все клетки уже обстреляны")

    def _finish_shot(self) -> tuple[int, int] | None:
        """Выбор выстрела для добивания раненых кораблей.
        None — добивать нечего (или нечем)."""
        for group in self.wounded_ships:
            if len(group) == 1:
                # Направление неизвестно: случайный порядок нестрелянных
                # соседей. Уже стрелянные (промахи) отсекаются проверкой.
                x, y = group[0]
                options = [(nx, ny) for nx, ny in self._neighbors(x, y)
                           if not self.shots[ny][nx]]
                if options:
                    self.rng.shuffle(options)
                    return options[0]
            else:
                # Две пробоины — корабль лежит вдоль линии: горизонтально
                # (общая строка) или вертикально (общий столбец).
                # Осталось проверить только два конца линии.
                xs = [c[0] for c in group]
                ys = [c[1] for c in group]
                if min(ys) == max(ys):        # горизонтальный
                    y = ys[0]
                    candidates = [(min(xs) - 1, y), (max(xs) + 1, y)]
                else:                          # вертикальный
                    x = xs[0]
                    candidates = [(x, min(ys) - 1), (x, max(ys) + 1)]
                options = [(cx, cy) for cx, cy in candidates
                           if 0 <= cx < self.size and 0 <= cy < self.size
                           and not self.shots[cy][cx]]
                if options:
                    return self.rng.choice(options)
        return None

    def on_result(self, x: int, y: int, result: dict) -> None:
        self.shots[y][x] = True

        outcome = result["outcome"]
        if outcome == "hit":
            self._add_wound(x, y)
        elif outcome == "sunk":
            # Клетки потопленного корабля могли прийти как списки
            # (по сети JSON отдаёт списки) — приводим к кортежам.
            sunk_cells = {tuple(c) for c in result["cells"]}

            # Убираем клетки потопленного корабля из раненых групп.
            self.wounded_ships = [
                [c for c in group if c not in sunk_cells]
                for group in self.wounded_ships
            ]
            self.wounded_ships = [g for g in self.wounded_ships if g]

            # Ключевой момент: помечаем ВСЁ кольцо вокруг корабля —
            # восемь направлений, ровно как это делает доска. Раньше
            # здесь были только четыре соседа, и диагональные клетки
            # оставались «неизвестными», хотя доска их уже закрыла.
            for cx, cy in result["cells"]:
                self.shots[cy][cx] = True
                for nx, ny in self._ring(cx, cy):
                    self.shots[ny][nx] = True

    def _add_wound(self, x: int, y: int) -> None:
        """Добавляет пробоину: если клетка примыкает к уже раненому
        кораблю — в его группу, иначе заводит новую группу."""
        for group in self.wounded_ships:
            for gx, gy in group:
                if abs(gx - x) + abs(gy - y) == 1:
                    group.append((x, y))
                    return
        self.wounded_ships.append([(x, y)])

    def on_enemy_shot(self, x: int, y: int, result: dict) -> None:
        pass

    def _neighbors(self, x: int, y: int) -> list[tuple[int, int]]:
        """Четыре соседа по сторонам — для добивания."""
        result = []
        for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            nx, ny = x + dx, y + dy
            if 0 <= nx < self.size and 0 <= ny < self.size:
                result.append((nx, ny))
        return result

    def _ring(self, x: int, y: int) -> list[tuple[int, int]]:
        """Полное кольцо из восьми соседей — для пометки воды вокруг
        потопленного корабля. Совпадает с логикой доски."""
        result = []
        for dy in (-1, 0, 1):
            for dx in (-1, 0, 1):
                if dx == 0 and dy == 0:
                    continue
                nx, ny = x + dx, y + dy
                if 0 <= nx < self.size and 0 <= ny < self.size:
                    result.append((nx, ny))
        return result


class RemotePlayer(Player):
    """
    Каркас сетевого игрока — заполняет ваш друг в network/.

    Идея: этот класс — единственное место, где встречаются сеть и игра.
    Game общается с ним так же, как с ботом или человеком, а RemotePlayer
    внутри себя переводит вызовы в сообщения протокола.
    """

    def __init__(self, name: str, sock, protocol_module):
        """
        sock — сетевое соединение (socket.socket),
        protocol_module — модуль protocol.py с send_message/receive_message.
        """
        self.name = name
        self.sock = sock
        self.protocol = protocol_module

    def get_shot(self) -> tuple[int, int]:
        # Ход этого игрока приходит по сети: ждём сообщение shot.
        msg = self.protocol.receive_message(self.sock)
        if msg is None:
            raise ConnectionError("Противник отключился")
        if msg["action"] == self.protocol.MSG_SHOT:
            return msg["x"], msg["y"]
        raise ValueError(f"Неожиданное сообщение: {msg}")

    def on_result(self, x: int, y: int, result: dict) -> None:
        # Результат выстрела ПРОТИВНИКА по нашему полю уходит в сеть.
        self.protocol.send_message(self.sock, {
            "action": self.protocol.MSG_RESULT,
            "x": x,
            "y": y,
            **result,  # outcome, cells, game_over — как договорились в протоколе
        })

    def on_enemy_shot(self, x: int, y: int, result: dict) -> None:
        # Отправляем противнику информацию о нашем выстреле
        self.protocol.send_message(self.sock, {
            "action": self.protocol.MSG_SHOT,
            "x": x,
            "y": y,
        })


class Game:
    """Матч между двумя игроками."""

    def __init__(self, player1: Player, player2: Player,
                 board1: Board, board2: Board):
        # Флот обоих должен быть расставлен заранее.
        if not board1.is_fleet_complete() or not board2.is_fleet_complete():
            raise ValueError("Флот должен быть расставлен до начала игры")

        self.players = [player1, player2]
        self.boards = [board1, board2]  # поле каждого игрока
        self.current = 0        # индекс игрока, чей сейчас ход
        self.finished = False
        self.winner: Player | None = None
        self.shot_count = 0     # статистика — пригодится для отчёта
        self.shots = [0, 0]
        self.last_result = None    # результат последнего выстрела — читает GUI
        self.last_shooter = None   # кто стрелял (индекс игрока)
        self.last_shot = None      # куда стрелял, (x, y)


    def _opponent_index(self) -> int:
        return 1 - self.current

    def run(self) -> Player:
        """Основной цикл. Возвращает победителя."""
        while not self.finished:
            self._play_turn()
        return self.winner

    def _play_turn(self) -> None:
        shooter = self.players[self.current]
        enemy_board = self.boards[self._opponent_index()]

        # 1. Стреляющий игрок называет клетку.
        x, y = shooter.get_shot()
        self.shot_count += 1

        # 2. Поле противника обрабатывает выстрел.
        result = enemy_board.receive_shot(x, y)

        # Запоминаем детали хода для интерфейса (в консоли не мешает).
        self.last_result = result
        self.last_shooter = self.current
        self.last_shot = (x, y)

        # 3. Все узнают, что произошло.
        shooter.on_result(x, y, result)
        self.players[self._opponent_index()].on_enemy_shot(x, y, result)

        # 4. Проверяем конец игры.
        if result["game_over"]:
            self.finished = True
            self.winner = shooter
            return

        # 5. Переход хода: после промаха ходит противник,
        #    после попадания — ходит снова стрелявший.
        if result["outcome"] == "miss" or not SHOOT_AGAIN_ON_HIT:
            self.current = self._opponent_index()

        # 6. Добавляем ход в счётчик
        self.shots[self.current] += 1
