"""
menu.py — графическое меню для выбора режима игры.

Кнопки:
- "Создать игру" — запускает сервер
- "Присоединиться" — запрашивает IP и подключается как клиент
- "Играть против бота" — запускает локальную игру с ботом
- "Выход"
"""

import tkinter as tk
from tkinter import simpledialog, messagebox
import sys
import os
import re
import threading

# Добавляем корневую папку проекта в путь
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from network.game_network import start_host_game, start_client_game


def validate_ip(ip: str) -> bool:
    """Проверяет, что строка — валидный IPv4-адрес."""
    pattern = r'^(\d{1,3})\.(\d{1,3})\.(\d{1,3})\.(\d{1,3})$'
    match = re.match(pattern, ip)
    if not match:
        return False
    for group in match.groups():
        if int(group) > 255:
            return False
    return True


def show_menu() -> None:
    """Показывает главное меню игры."""
    root = tk.Tk()
    root.title("Морской бой — Главное меню")
    root.geometry("400x320")
    root.resizable(False, False)
    
    # Заголовок
    title = tk.Label(root, text="=== Морской бой ===", font=("Arial", 16, "bold"))
    title.pack(pady=20)
    
    # Кнопка "Создать игру"
    btn_host = tk.Button(
        root, 
        text="1. Создать игру (хост)", 
        font=("Arial", 12),
        width=28,
        command=lambda: on_host_click(root)
    )
    btn_host.pack(pady=8)
    
    # Кнопка "Присоединиться"
    btn_client = tk.Button(
        root,
        text="2. Присоединиться к игре",
        font=("Arial", 12),
        width=28,
        command=lambda: on_client_click(root)
    )
    btn_client.pack(pady=8)
    
    # Кнопка "Играть против бота"
    btn_bot = tk.Button(
        root,
        text="3. Играть против бота",
        font=("Arial", 12),
        width=28,
        command=lambda: on_bot_click(root)
    )
    btn_bot.pack(pady=8)
    
    # Кнопка "Выход"
    btn_exit = tk.Button(
        root,
        text="0. Выход",
        font=("Arial", 12),
        width=28,
        command=root.destroy
    )
    btn_exit.pack(pady=8)
    
    root.mainloop()


def on_host_click(root: tk.Tk) -> None:
    """Обработчик кнопки 'Создать игру'."""
    # Запрашиваем имя игрока
    name = simpledialog.askstring("Имя игрока", "Введите ваше имя:", parent=root)
    
    # Если пользователь нажал крестик или Cancel — просто выходим, не запускаем сервер
    if not name or not name.strip():
        return
    
    name = name.strip()
    
    # Закрываем главное меню
    root.withdraw()  # Скрываем, но не уничтожаем (на случай ошибки)
    
    # Показываем окно ожидания
    wait_window = tk.Toplevel(root)
    wait_window.title("Ожидание подключения")
    wait_window.geometry("400x200")
    wait_window.transient(root)
    wait_window.protocol("WM_DELETE_WINDOW", lambda: None)  # Запрещаем закрыть крестиком
    
    label = tk.Label(
        wait_window,
        text=f"Сервер запущен.\nВаш IP для подключения:\n(узнайте в Radmin VPN)\n\nОжидаю подключения противника...",
        font=("Arial", 11),
        justify="center"
    )
    label.pack(expand=True, padx=20, pady=20)
    
    # Запускаем сервер в отдельном потоке
    def run_host():
        try:
            start_host_game(name)
        except Exception as e:
            root.after(0, lambda: messagebox.showerror("Ошибка сервера", str(e)))
            root.after(0, wait_window.destroy)
            root.after(0, root.deiconify)
    
    thread = threading.Thread(target=run_host, daemon=True)
    thread.start()
    
    wait_window.mainloop()


def on_client_click(root: tk.Tk) -> None:
    """Обработчик кнопки 'Присоединиться к игре'."""
    # Запрашиваем IP сервера
    server_ip = simpledialog.askstring(
        "IP сервера",
        "Введите IP-адрес хоста (из Radmin VPN):",
        parent=root
    )
    
    # Если пользователь нажал крестик или Cancel — тихо выходим
    if not server_ip or not server_ip.strip():
        return
    
    server_ip = server_ip.strip()
    
    # Валидация IP-адреса
    if not validate_ip(server_ip):
        messagebox.showerror(
            "Неверный IP-адрес",
            f"Адрес '{server_ip}' не является корректным IPv4-адресом.\n\n"
            "Пример правильного адреса: 10.26.17.45\n\n"
            "Узнайте IP хоста в окне Radmin VPN."
        )
        return  # Меню остаётся открытым
    
    # Запрашиваем имя игрока
    name = simpledialog.askstring("Имя игрока", "Введите ваше имя:", parent=root)
    
    # Если пользователь нажал крестик или Cancel — тихо выходим
    if not name or not name.strip():
        return
    
    name = name.strip()
    
    # Закрываем главное меню
    root.withdraw()
    
    # Запускаем клиент в отдельном потоке
    def run_client():
        try:
            start_client_game(server_ip, name)
        except Exception as e:
            root.after(0, lambda: messagebox.showerror("Ошибка подключения", str(e)))
            root.after(0, root.deiconify)
    
    thread = threading.Thread(target=run_client, daemon=True)
    thread.start()


def on_bot_click(root: tk.Tk) -> None:
    """Обработчик кнопки 'Играть против бота'."""
    # Закрываем меню
    root.destroy()
    
    # Создаём новое окно Tkinter и запускаем игру напрямую
    try:
        from ui.gui_app import SeaBattleApp
        game_root = tk.Tk()
        SeaBattleApp(game_root)
        game_root.mainloop()
    except Exception as e:
        err_root = tk.Tk()
        err_root.withdraw()
        messagebox.showerror("Ошибка запуска игры", str(e))
        err_root.destroy()

if __name__ == "__main__":
    show_menu()
