import sys
import os
import subprocess
import time
import threading
from pathlib import Path
from datetime import datetime
import re

# === Настройки ===
BOT_FOLDERS = [str(i) for i in range(1, 4)]
PYTHON_EXEC = sys.executable
TIMEOUT_SECONDS = 1600
REFRESH_INTERVAL = 3

# === Глобальные переменные ===
processes = {}
user_input = None
input_lock = threading.Lock()
stop_flag = threading.Event()
stop_mode = False  # <-- НОВОЕ

def read_single_char():
    if sys.platform == "win32":
        import msvcrt
        try:
            char = msvcrt.getch()
            if char == b'\xe0':
                msvcrt.getch()
                return ''
            return char.decode('utf-8', errors='ignore').lower()
        except:
            return ''
    else:
        import select, termios, tty
        try:
            fd = sys.stdin.fileno()
            old = termios.tcgetattr(fd)
            tty.setraw(fd)
            ready, _, _ = select.select([sys.stdin], [], [], 0.05)
            char = sys.stdin.read(1) if ready else ''
            termios.tcsetattr(fd, termios.TCSADRAIN, old)
            return char.lower()
        except:
            return ''

def clear_console():
    os.system('cls' if os.name == 'nt' else 'clear')

def start_bots():
    global processes
    for folder in BOT_FOLDERS:
        folder_path = Path(folder)
        main_py = folder_path / "main.py"
        if not (folder_path.exists() and main_py.exists()):
            continue
        try:
            proc = subprocess.Popen([PYTHON_EXEC, "main.py"], cwd=str(folder_path))
            processes[folder] = proc
        except Exception:
            pass

def stop_bot(folder):
    if folder in processes:
        proc = processes[folder]
        if proc.poll() is None:
            proc.terminate()
        del processes[folder]

def restart_bot(folder):
    stop_bot(folder)
    time.sleep(0.3)
    folder_path = Path(folder)
    main_py = folder_path / "main.py"
    if folder_path.exists() and main_py.exists():
        try:
            proc = subprocess.Popen([PYTHON_EXEC, "main.py"], cwd=str(folder_path))
            processes[folder] = proc
        except Exception:
            pass

def stop_all_bots():
    for proc in processes.values():
        if proc.poll() is None:
            proc.terminate()
    time.sleep(1)
    for proc in processes.values():
        if proc.poll() is None:
            proc.kill()
    processes.clear()

def read_last_log_line_and_mtime(folder):
    log_path = Path(folder) / f"bot_{folder}.log"
    if not log_path.exists():
        return "—", 0
    try:
        mtime = log_path.stat().st_mtime
        with open(log_path, "r", encoding="utf-8") as f:
            lines = f.readlines()
            if not lines:
                return "—", mtime
            last_line = lines[-1].strip()
            if not last_line:
                return "—", mtime
            clean_line = last_line
            if last_line.startswith("[") and "]" in last_line:
                end = last_line.find("]")
                if end != -1:
                    cand = last_line[1:end]
                    try:
                        datetime.strptime(cand, "%Y-%m-%d %H:%M:%S")
                        clean_line = last_line[end + 2:].strip()
                    except ValueError:
                        pass
            return clean_line or "—", mtime
    except Exception:
        return "⚠️ ошибка", 0

def get_last_earnings_display(folder):
    log_path = Path(folder) / f"bot_{folder}.log"
    if not log_path.exists():
        return "—"
    try:
        with open(log_path, "r", encoding="utf-8") as f:
            lines = f.readlines()
        for line in reversed(lines):
            match = re.search(r'Заработано:\s*([^⭐️]+?)\s*⭐️', line)
            if match:
                value_str = match.group(1).strip()
                if value_str:
                    return f"{value_str} ⭐️"
    except Exception:
        pass
    return "—"

def get_profile_tag_from_info(folder):
    info_path = Path(folder) / "info.txt"
    if not info_path.exists():
        return ""
    try:
        with open(info_path, "r", encoding="utf-8") as f:
            lines = f.readlines()
        username = ""
        name = ""
        for line in lines:
            if line.startswith("Username:"):
                username = line.split(":", 1)[1].strip()
            elif line.startswith("Name:"):
                name = line.split(":", 1)[1].strip()
        return username or name
    except Exception:
        return ""

def get_display_data():
    now_ts = time.time()
    data = []
    for folder in sorted(BOT_FOLDERS, key=int):
        if folder not in processes:
            status = "\033[31m❌ не запущен\033[0m"
            msg = "—"
        else:
            proc = processes[folder]
            if proc.poll() is not None:
                status = "\033[31m💀 завершён\033[0m"
                msg = "—"
            else:
                message, mtime = read_last_log_line_and_mtime(folder)
                if mtime == 0:
                    status = "\033[36m⚠️ лог недоступен\033[0m"
                    msg = message
                elif (now_ts - mtime) < TIMEOUT_SECONDS:
                    earnings_display = get_last_earnings_display(folder)
                    if earnings_display == "—":
                        status = "\033[32m✅ активен\033[0m"
                    else:
                        status = f"\033[32m✅ активен\033[0m \033[33m[{earnings_display}]\033[0m"
                else:
                    status = "\033[33m💤 не активен\033[0m"
                msg = message
        data.append((folder, status, msg))
    return data

def input_thread():
    global user_input, stop_mode
    while not stop_flag.is_set():
        char = read_single_char()
        if char == 'p':
            with input_lock:
                stop_mode = not stop_mode
        elif char in ('q', 'r') or (char.isdigit() and char in BOT_FOLDERS):
            with input_lock:
                user_input = char
        time.sleep(0.05)

def main():
    global user_input, stop_mode
    start_bots()

    input_t = threading.Thread(target=input_thread, daemon=True)
    input_t.start()

    try:
        while not stop_flag.is_set():
            clear_console()
            print("\033[1;36m🤖 Telegram Bot Manager\033[0m")
            print("\033[37m" + "=" * 70 + "\033[0m")

            for folder, status, msg in get_display_data():
                if len(msg) > 60:
                    msg = msg[:57] + "..."
                profile_tag = get_profile_tag_from_info(folder)
                label = f"[{folder} {profile_tag}]" if profile_tag else f"[{folder}]"
                print(f"\033[37m{label}\033[0m {status} | {msg}")

            # Показываем режим
            with input_lock:
                current_stop_mode = stop_mode

            if current_stop_mode:
                print("\n\033[37m" + "=" * 70 + "\033[0m")
                print("\033[31m⏹️ РЕЖИМ ОСТАНОВКИ: введите номер бота для ВЫКЛЮЧЕНИЯ\033[0m")
                print("\033[37mНажмите 'p' снова, чтобы выйти из режима\033[0m")
            else:
                print("\n\033[37m" + "=" * 70 + "\033[0m")
                print("\033[37mУправление: r — всё | q — выход | 1/2 — перезапуск | p — режим остановки\033[0m")

            for _ in range(int(REFRESH_INTERVAL / 0.1)):
                time.sleep(0.1)
                with input_lock:
                    if user_input is not None:
                        break
            else:
                continue

            # Обработка команды
            with input_lock:
                cmd = user_input
                current_stop_mode = stop_mode
                user_input = None

            if cmd == 'r':
                stop_all_bots()
                time.sleep(0.4)
                start_bots()
                input_t.join(timeout=0.1)
                input_t = threading.Thread(target=input_thread, daemon=True)
                input_t.start()
                clear_console()
                print("\033[32m✅ Все боты перезапущены\033[0m")
                time.sleep(0.4)

            elif cmd == 'q':
                stop_all_bots()
                stop_flag.set()
                clear_console()
                print("\033[33m👋 Выход.\033[0m")
                break

            elif cmd == 'p':
                # Уже переключено в input_thread, просто обновим экран
                pass

            elif cmd and cmd.isdigit() and cmd in BOT_FOLDERS:
                if current_stop_mode:
                    stop_bot(cmd)
                    with input_lock:
                        stop_mode = False
                    clear_console()
                    print(f"\033[31m⏹️ Бот {cmd} остановлен\033[0m")
                    time.sleep(0.4)
                else:
                    restart_bot(cmd)
                    input_t.join(timeout=0.1)
                    input_t = threading.Thread(target=input_thread, daemon=True)
                    input_t.start()
                    clear_console()
                    print(f"\033[32m✅ Бот {cmd} перезапущен\033[0m")
                    time.sleep(0.4)

    except KeyboardInterrupt:
        stop_all_bots()
        stop_flag.set()
        clear_console()
        print("\033[33m👋 Прервано.\033[0m")

    input_t.join(timeout=0.1)

if __name__ == "__main__":
    main()