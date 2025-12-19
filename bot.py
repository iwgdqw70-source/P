import os
import json
import asyncio

from pyrogram import Client, filters, idle
from pyrogram.types import InlineKeyboardMarkup, InlineKeyboardButton

import config

QUEUE_FILE = "pending.json"
os.makedirs("thumbs", exist_ok=True)

video_queue = asyncio.Queue()
pending = set()

app = Client(
    "filebot_v2",
    api_id=config.API_ID,
    api_hash=config.API_HASH,
    bot_token=config.BOT_TOKEN
)

# ---------------- UTIL ----------------

def save_queue():
    with open(QUEUE_FILE, "w") as f:
        json.dump(list(pending), f)

def load_queue():
    if os.path.exists(QUEUE_FILE):
        with open(QUEUE_FILE) as f:
            return json.load(f)
    return []

def caption(link):
    return f"Here Is Your Link:\n\n{link}"

# ---------------- THUMB ----------------

async def get_video_thumb(client, message):
    if message.video and message.video.thumbs:
        try:
            return await client.download_media(message.video.thumbs[-1])
        except Exception:
            pass
    return "default.jpg"

# ---------------- STORAGE HANDLER ----------------

@app.on_message(
    filters.channel &
    filters.chat(config.STORAGE_CHANNEL) &
    (filters.video | filters.photo)
)

async def storage_handler(client, message):
    print(f"🔥 VIDEO RECEIVED | Chat: {message.chat.id}")

    if message.id in pending:
        return

    pending.add(message.id)
    save_queue()
    await video_queue.put(message.id)

    print(f"📦 Queued: {message.id}")

# ---------------- WORKER ----------------

async def worker(wid):
    while True:
        msg_id = await video_queue.get()
        try:
            print(f"[WORKER {wid}] Processing {msg_id}")

            msg = await app.get_messages(config.STORAGE_CHANNEL, msg_id)
            deep_link = f"https://t.me/{app.me.username}?start={msg_id}"

            thumb = await get_video_thumb(app, msg)

            await app.send_photo(
                config.PUBLIC_CHANNEL,
                photo=thumb,
                caption=caption(deep_link),

            )

            print(f"[DONE] {msg_id}")

        except Exception as e:
            print(f"[ERROR {wid}] {e}")

        finally:
            pending.discard(msg_id)
            save_queue()
            video_queue.task_done()
            await asyncio.sleep(config.PROCESS_DELAY)

# ---------------- START ----------------

@app.on_message(filters.command("start"))
async def start_handler(client, message):
    if len(message.command) == 1:
        return  # silently ignore

    try:
        msg_id = int(message.command[1])
    except:
        return  # invalid link, ignore silently

    try:
        await client.copy_message(
            message.chat.id,
            config.STORAGE_CHANNEL,
            msg_id
        )
    except Exception as e:
        await message.reply(
            "❌ File not available anymore.\nPlease contact admin."
        )


# ---------------- MAIN ----------------

async def main():
    await app.start()

    print("🤖 Logged in as:", app.me.username)

    for mid in load_queue():
        pending.add(mid)
        await video_queue.put(mid)

    for i in range(config.MAX_WORKERS):
        asyncio.create_task(worker(i + 1))

    print("🚀 BOT RUNNING (Waiting for videos...)")
    await idle()

if __name__ == "__main__":
    app.run(main())
