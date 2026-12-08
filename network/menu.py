"""
menu.py — графическое меню для выбора режима игры.
"""
import tkinter as tk
from tkinter import simpledialog, messagebox
import sys
import os
import re
import threading

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from network.connection import (
    create_server, accept_client, create_client,
    handshake_host, handshake_client, close_connection, PORT
)


def validate_ip(ip):
    pattern = r'^(\d{1,3})\.(\d{1,3})\.(\d{1,3})\.(\d{1,3})$'
    match = re.match(pattern, ip)
    if not match:
        return False
    for group in match.groups():
        if int(group) > 255:
            return False
    return True


def show_menu():
    root = tk.Tk()
    root.title("Морской бой — Главное меню")
    root.geometry("400x320")
    root.resizable(False, False)

    tk.Label(root, text="=== Морской бой ===", font=("Arial", 16, "bold")).pack(pady=20)
    tk.Button(root, text="1. Создать игру (хост)", font=("Arial", 12), width=28,
              command=lambda: on_host_click(root)).pack(pady=8)
    tk.Button(root, text="2. Присоединиться к игре", font=("Arial", 12), width=28,
              command=lambda: on_client_click(root)).pack(pady=8)
    tk.Button(root, text="3. Играть против бота", font=("Arial", 12), width=28,
              command=lambda: on_bot_click(root)).pack(pady=8)
    tk.Button(root, text="0. Выход", font=("Arial", 12), width=28,
              command=root.destroy).pack(pady=8)

    root.mainloop()


def on_host_click(root):
    name = simpledialog.askstring("Имя игрока", "Введите ваше имя:", parent=root)
    if not name or not name.strip():
        return
    name = name.strip()

    root.withdraw()

    wait_window = tk.Tk()
    wait_window.title("Ожидание подключения")
    wait_window.geometry("450x250")
    wait_window.resizable(False, False)

    label = tk.Label(wait_window,
                     text="Сервер запущен.\n\nВаш IP для подключения:\n(узнайте в Radmin VPN)\n\nОжидаю подключения противника...",
                     font=("Arial", 12), justify="center")
    label.pack(expand=True, padx=20, pady=20)

    box = {}
    ready = threading.Event()

    def run_host():
        try:
            server_sock = create_server()
            client_sock = accept_client(server_sock)
            handshake_host(client_sock, name)
            box["sock"] = client_sock
        except Exception as err:
            box["error"] = str(err)
        finally:
            ready.set()

    threading.Thread(target=run_host, daemon=True).start()

    def poll():
        if not ready.is_set():
            wait_window.after(100, poll)
            return
        wait_window.destroy()
        if "error" in box:
            messagebox.showerror("Ошибка сервера", box["error"])
            root.deiconify()
        else:
            connected_window = tk.Tk()
            connected_window.title("Подключение установлено")
            connected_window.geometry("450x200")
            connected_window.resizable(False, False)

            text = "Противник подключился!\n\nИмя: " + name + "\n\nЗапуск игры..."
            tk.Label(connected_window, text=text, font=("Arial", 14), justify="center").pack(expand=True, padx=20, pady=20)

            def start_game():
                connected_window.destroy()
                root.destroy()
                from network.network_gui import start_network_gui
                start_network_gui(box["sock"], name, True)

            connected_window.after(2000, start_game)
            connected_window.mainloop()

    wait_window.after(100, poll)
    wait_window.mainloop()


def on_client_click(root):
    server_ip = simpledialog.askstring("IP сервера", "Введите IP-адрес хоста (из Radmin VPN):", parent=root)
    if not server_ip or not server_ip.strip():
        return
    server_ip = server_ip.strip()
    if not validate_ip(server_ip):
        messagebox.showerror("Неверный IP", "Адрес некорректный.")
        return

    name = simpledialog.askstring("Имя игрока", "Введите ваше имя:", parent=root)
    if not name or not name.strip():
        return
    name = name.strip()

    root.withdraw()

    wait_window = tk.Tk()
    wait_window.title("Подключение к серверу")
    wait_window.geometry("450x200")
    wait_window.resizable(False, False)

    text = "Подключение к " + server_ip + "...\n\nОжидаю ответа сервера..."
    tk.Label(wait_window, text=text, font=("Arial", 12), justify="center").pack(expand=True, padx=20, pady=20)

    box = {}
    ready = threading.Event()

    def run_client():
        try:
            client_sock = create_client(server_ip)
            handshake_client(client_sock, name)
            box["sock"] = client_sock
        except Exception as err:
            box["error"] = str(err)
        finally:
            ready.set()

    threading.Thread(target=run_client, daemon=True).start()

    def poll():
        if not ready.is_set():
            wait_window.after(100, poll)
            return
        wait_window.destroy()
        if "error" in box:
            messagebox.showerror("Ошибка подключения", box["error"])
            root.deiconify()
        else:
            connected_window = tk.Tk()
            connected_window.title("Подключение установлено")
            connected_window.geometry("450x200")
            connected_window.resizable(False, False)

            text = "Подключено к серверу!\n\nИмя: " + name + "\n\nЗапуск игры..."
            tk.Label(connected_window, text=text, font=("Arial", 14), justify="center").pack(expand=True, padx=20, pady=20)

            def start_game():
                connected_window.destroy()
                root.destroy()
                from network.network_gui import start_network_gui
                start_network_gui(box["sock"], name, False)

            connected_window.after(2000, start_game)
            connected_window.mainloop()

    wait_window.after(100, poll)
    wait_window.mainloop()


def on_bot_click(root):
    root.destroy()
    try:
        from ui.gui_app import SeaBattleApp
        game_root = tk.Tk()
        SeaBattleApp(game_root)
        game_root.mainloop()
    except Exception as err:
        err_root = tk.Tk()
        err_root.withdraw()
        messagebox.showerror("Ошибка запуска игры", str(err))
        err_root.destroy()


if __name__ == "__main__":
    show_menu()
