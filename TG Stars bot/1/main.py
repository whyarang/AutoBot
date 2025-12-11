import sys
import os
import asyncio
from datetime import datetime
from telethon import TelegramClient, events, types, functions
import re

# === Имя лога ===
CURRENT_DIR = os.path.basename(os.getcwd())
LOG_FILE = f"bot_{CURRENT_DIR}.log"

def log(msg):
    """Записывает сообщение в лог-файл с временной меткой"""
    timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    line = f"[{timestamp}] {msg}"
    try:
        with open(LOG_FILE, "a", encoding="utf-8") as f:
            f.write(line + "\n")
            f.flush()
    except Exception as e:
        sys.stderr.write(f"[LOG ERROR] {e}\n")

# ========
API_ID = 38574476
API_HASH = '8f3b460b9d030e4da1c93b8fb744dd33'
PHONE = '+918131992386'
CHAT_IDENTIFIER = '@StarsovEarnBot'
SKIP_DELAY = 10

client = TelegramClient('session', API_ID, API_HASH)
processed_message_ids = set()

# === Очистка старого лога при запуске ===
try:
    if os.path.exists(LOG_FILE):
        os.remove(LOG_FILE)
        # Можно закомментировать строку ниже, если не хочешь видеть это в логе
        # log("[🔄] Старый лог удалён")
except Exception as e:
    sys.stderr.write(f"[CLEANUP ERROR] Не удалось удалить {LOG_FILE}: {e}\n")

# ... остальной код без изменений ...

async def delayed_skip(skip_button, event):
    await asyncio.sleep(SKIP_DELAY)
    msg_id = event.message.id
    if msg_id in processed_message_ids:
        log(f"[⏭️] Пропуск отменён: сообщение {msg_id} уже обработано")
        return
    try:
        log(f"[⏭️] Автоматический пропуск через {SKIP_DELAY} сек: {repr(skip_button.text)}")
        await skip_button.click()
        log("[⏭️] Кнопка 'Пропустить' нажата!")
    except Exception as e:
        log(f"[!] Ошибка при нажатии 'Пропустить': {e}")

@client.on(events.NewMessage(chats=CHAT_IDENTIFIER))
async def handler(event):
    msg_id = event.message.id
    msg_text = (event.message.text or '').strip()

    if "к сожалению задания закончились" in msg_text.lower():
        await client.send_message(CHAT_IDENTIFIER, '🎁 Вывести Звёзды')
        await asyncio.sleep(2)
        log("\n[⚠️] Задания закончились. Ждём 10 минут...")
        await asyncio.sleep(10 * 60)
        log("[📤] Отправляем /start...")
        try:
            await client.send_message(CHAT_IDENTIFIER, '/start')
            log("[✅] /start отправлен!")
        except Exception as e:
            log(f"[!] Ошибка: {e}")
        return

    log(f"\n[📩] Сообщение ID={msg_id}: {msg_text}")

    if not event.buttons:
        return

    button_goto = None
    button_confirm = None
    button_skip = None

    for row in event.buttons:
        for btn in row:
            txt = btn.text or ''
            log(f"[🔘] Кнопка: {repr(txt)}")
            if 'перейти' in txt.lower():
                button_goto = btn
            elif 'подтвердить' in txt.lower():
                button_confirm = btn
            elif 'пропустить' in txt.lower():
                button_skip = btn

    if button_skip:
        log(f"[⏳] Найдена кнопка 'Пропустить'. Запуск таймера на {SKIP_DELAY} сек...")
        asyncio.create_task(delayed_skip(button_skip, event))

    if button_goto:
        log("[🎯] Нажимаем 'Перейти'...")
        try:
            await button_goto.click()
            log("[✅] 'Перейти' нажата")
        except Exception as e:
            log(f"[❌] Ошибка: {e}")
            return

        await asyncio.sleep(2)

        url = None
        if hasattr(button_goto, 'url') and button_goto.url:
            url = button_goto.url
        else:
            match_url = re.search(r'https?://t\.me/[^\s\)]+', msg_text)
            if match_url:
                url = match_url.group(0)

        target_entity = None

        if url:
            log(f"[🌐] Ссылка: {url}")
            if '/+' in url:
                invite_hash = url.split('/+')[-1].split('?')[0]
                try:
                    invite_result = await client(functions.messages.ImportChatInviteRequest(invite_hash))
                    if hasattr(invite_result, 'chats') and invite_result.chats:
                        target_entity = invite_result.chats[0]
                        log(f"[✅] Вступили в группу: {target_entity.title}")
                except Exception as e:
                    log(f"[!] Ошибка вступления: {e}")
            else:
                match = re.search(r't\.me/([a-zA-Z0-9_]+)', url)
                if match:
                    username = match.group(1)
                    try:
                        entity = await client.get_entity(username)
                        if hasattr(entity, 'bot') and entity.bot:
                            log(f"[🤖] Бот @{username} — отправляем /start")
                            await client.send_message(entity, '/start')
                            target_entity = entity
                        else:
                            await client(functions.channels.JoinChannelRequest(entity))
                            log(f"[✅] Подписались на @{username}")
                            target_entity = entity
                    except Exception as e:
                        log(f"[!] Ошибка: {e}")

        if target_entity:
            try:
                await client(functions.account.UpdateNotifySettingsRequest(
                    peer=target_entity,
                    settings=types.InputPeerNotifySettings(silent=True, mute_until=2147483647)
                ))
                name = getattr(target_entity, 'title', getattr(target_entity, 'username', str(target_entity.id)))
                log(f"[🔇] Мьют: {name}")
            except Exception as e:
                log(f"[!] Ошибка мьюта: {e}")

        if button_confirm:
            await asyncio.sleep(2)
            try:
                log(f"[✅] Подтверждаем: {repr(button_confirm.text)}")
                await button_confirm.click()
                log("[🎉] Подтверждение отправлено!")
                processed_message_ids.add(msg_id)
            except Exception as e:
                log(f"[!] Ошибка подтверждения: {e}")

        return

async def main():
    log("🔐 Авторизация...")
    await client.start(phone=PHONE)

    # === Создаём info.txt при первом запуске ===
    INFO_FILE = "info.txt"
    if not os.path.exists(INFO_FILE):
        try:
            me = await client.get_me()
            first_name = getattr(me, 'first_name', '') or ''
            last_name = getattr(me, 'last_name', '') or ''
            username = getattr(me, 'username', '') or ''
            full_name = f"{first_name} {last_name}".strip()

            with open(INFO_FILE, "w", encoding="utf-8") as f:
                f.write(f"Name: {full_name}\n")
                if username:
                    f.write(f"Username: @{username}\n")
                f.write(f"Phone: {PHONE}\n")

            log(f"[📄] Создан файл профиля: {INFO_FILE}")
        except Exception as e:
            log(f"[!] Не удалось создать {INFO_FILE}: {e}")

    log(f"📤 Отправляем /start в {CHAT_IDENTIFIER}...")
    try:
        await client.send_message(CHAT_IDENTIFIER, '/start')
        log("[✅] /start отправлен")
    except Exception as e:
        log(f"[!] Ошибка: {e}")

    log("✅ Скрипт запущен! Ожидание новых сообщений...\n")
    await client.run_until_disconnected()

    log(f"📤 Отправляем /start в {CHAT_IDENTIFIER}...")
    try:
        await client.send_message(CHAT_IDENTIFIER, '/start')
        log("[✅] /start отправлен")
    except Exception as e:
        log(f"[!] Ошибка: {e}")

    log("✅ Скрипт запущен! Ожидание новых сообщений...\n")
    await client.run_until_disconnected()

if __name__ == '__main__':
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        log("⏹️  Скрипт остановлен вручную.")
    except Exception as e:
        log(f"💥 КРИТИЧЕСКАЯ ОШИБКА: {e}")
    # ❌ НЕ удаляем лог при завершении — чтобы менеджер мог видеть время последней записи!