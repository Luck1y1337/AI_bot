"""Restore each bot privately before starting its normal polling process."""
import asyncio
import contextlib
import io
import multiprocessing as mp
import runpy
import os
from pathlib import Path
import signal
import sqlite3
import sys
import tempfile
import zipfile

import aiohttp

APPS = (
    ("support", "SUPPORT_BOT_TOKEN", "BOT_TOKEN", "bot.py", "bot.db",
     {"donations", "contact_messages", "users"}),
    ("jpn", "JPN_BOT_TOKEN", "BOT_TOKEN", "bot.py", "bot.db",
     {"srs_progress", "grammar_points", "users"}),
    ("oyama", "OYAMA_BOT_TOKEN", "TELEGRAM_TOKEN", "main.py", "mahiro.db",
     {"active_raids", "star_payments", "users"}),
)
LIMIT = 10 * 1024 * 1024
OWNER = int(os.getenv("BOT_ADMIN_ID") or "0")
DATA = Path(os.getenv("RAILWAY_VOLUME_MOUNT_PATH") or "/data")
ROOT = Path(__file__).resolve().parent
START_DELAY = {'support': 0, 'jpn': 10, 'oyama': 20}
SECRET_NAMES = {x[1] for x in APPS} | {"MISTRAL_API_KEY", "CLOUDFLARE_AI_TOKEN"}


def import_zip(raw, destination, expected_tables):
    if len(raw) > LIMIT:
        raise ValueError("oversize archive")
    with zipfile.ZipFile(io.BytesIO(raw)) as archive:
        entries = [i for i in archive.infolist() if i.filename == destination.name]
        if len(entries) != 1 or entries[0].file_size > LIMIT:
            raise ValueError("missing or oversized DB")
        db = archive.read(entries[0])
    if not db.startswith(b"SQLite format 3\x00"):
        raise ValueError("not SQLite")
    with tempfile.NamedTemporaryFile(dir=destination.parent, delete=False) as f:
        f.write(db)
        temp = Path(f.name)
    try:
        with contextlib.closing(sqlite3.connect(temp.as_uri() + "?mode=ro&immutable=1", uri=True)) as conn:
            conn.execute("PRAGMA trusted_schema=OFF")
            tables = {t for (t,) in conn.execute("SELECT name FROM sqlite_schema WHERE type='table'")}
            if not expected_tables <= tables or conn.execute("PRAGMA integrity_check").fetchall() != [("ok",)]:
                raise ValueError("wrong or corrupt DB")
        os.link(temp, destination)  # atomically publish only if no existing data
    finally:
        temp.unlink(missing_ok=True)


async def api(session, token, method, **params):
    async with session.post(f"https://api.telegram.org/bot{token}/{method}", json=params) as res:
        result = await res.json()
        if not result.get("ok"):
            raise RuntimeError(f"{method} returned {res.status}")
        return result["result"]


async def restore(session, token, destination, tables):
    offset = None
    while not destination.exists():
        params = {"timeout": 22, "allowed_updates": ["message"]}
        if offset is not None:
            params["offset"] = offset
        for update in await api(session, token, "getUpdates", **params):
            offset = update["update_id"] + 1
            msg = update.get("message") or {}
            chat = msg.get("chat") or {}
            if chat.get("type") != "private" or chat.get("id") != OWNER or (msg.get("from") or {}).get("id") != OWNER:
                continue
            doc = msg.get("document") or {}
            if not doc:
                if (msg.get("text") or "").split(" ")[0] in {"/start", "/restore"}:
                    await api(session, token, "sendMessage", chat_id=OWNER, text="Пришли ZIP с резервной копией прямо в этот чат. До восстановления бот не будет обслуживать обычные запросы.")
                continue
            try:
                if not 0 < doc.get("file_size", 0) <= LIMIT or not doc.get("file_name", "").lower().endswith(".zip"):
                    raise ValueError("wrong file")
                metadata = await api(session, token, "getFile", file_id=doc["file_id"])
                async with session.get(f"https://api.telegram.org/file/bot{token}/{metadata['file_path']}") as res:
                    res.raise_for_status()
                    data = bytearray()
                    async for chunk in res.content.iter_chunked(64 * 1024):
                        data.extend(chunk)
                        if len(data) > LIMIT:
                            raise ValueError("oversize archive")
                await asyncio.to_thread(import_zip, data, destination, tables)
            except (ValueError, OSError, zipfile.BadZipFile, sqlite3.Error):
                await api(session, token, "sendMessage", chat_id=OWNER, text="Архив не принят: нужен целый ZIP именно этого бота. Базу не менял.")
                continue
            # Confirm the restore message before handing polling over to the app.
            await api(session, token, "getUpdates", offset=offset, limit=1, timeout=0, allowed_updates=["message"])
            await api(session, token, "sendMessage", chat_id=OWNER, text="База восстановлена. Бот запускается.")
            return


def run_source(directory, entry, env):
    os.environ.clear()
    os.environ.update(env)
    os.chdir(directory)
    sys.path.insert(0, directory)
    runpy.run_path(entry, run_name="__main__")


async def run_one(session, app):
    name, token_var, app_token_var, entry, filename, tables = app
    await asyncio.sleep(START_DELAY[name])
    while True:
        child = None
        try:
            token = os.getenv(token_var)
            expected = os.getenv(f"{name.upper()}_BOT_USERNAME", "").lstrip("@").lower()
            cloud_ai = bool(os.getenv("CLOUDFLARE_ACCOUNT_ID") and os.getenv("CLOUDFLARE_AI_TOKEN"))
            if not token or not OWNER or not expected:
                print(f"{name}: waiting for Railway Variables")
                await asyncio.sleep(60)
                continue
            info = await api(session, token, "getMe")
            if info.get("username", "").lower() != expected:
                raise RuntimeError("incorrect bot token")
            directory = DATA / name
            directory.mkdir(mode=0o700, parents=True, exist_ok=True)
            db = directory / filename
            if not db.exists():
                if (await api(session, token, "getWebhookInfo")).get("url"):
                    raise RuntimeError("existing webhook; leave untouched")
                print(f"{name}: waiting for admin backup")
                await restore(session, token, db, tables)
            env = {k: v for k, v in os.environ.items() if k not in SECRET_NAMES}
            env.update({app_token_var: token, "DB_PATH": str(db), "ADMIN_ID": str(OWNER),
                        "ADMIN_USER_IDS": str(OWNER), "TIMEZONE": "Asia/Tashkent"})
            if name == "oyama":
                env["MISTRAL_API_KEY"] = os.getenv("MISTRAL_API_KEY") or "disabled"
                if cloud_ai:
                    env["CLOUDFLARE_AI_TOKEN"] = os.environ["CLOUDFLARE_AI_TOKEN"]
            child = mp.get_context("forkserver").Process(
                target=run_source, args=(str(ROOT / name), entry, env), name=name)
            child.start()
            print(f"{name}: worker started")
            await asyncio.to_thread(child.join)
            code = child.exitcode
            print(f"{name}: worker exited with code {code}")
            if code == -9:
                with contextlib.suppress(OSError):
                    print(f"{name}: cgroup metrics: " + Path("/sys/fs/cgroup/memory.events").read_text().strip().replace("\n", ", "))
        except asyncio.CancelledError:
            if child and child.is_alive():
                child.terminate()
                await asyncio.to_thread(child.join, 5)
                if child.is_alive():
                    child.kill()
                    await asyncio.to_thread(child.join)
            raise
        except RuntimeError as e:
            print(f"{name}: {e}")
        except (aiohttp.ClientError, OSError, TimeoutError, ValueError) as e:
            print(f"{name}: {type(e).__name__}; retrying")
        await asyncio.sleep(25 + START_DELAY[name])


async def main():
    if os.getenv("RAILWAY_ENVIRONMENT_ID") and not DATA.is_mount():
        raise RuntimeError("Persistent volume not mounted")
    loop = asyncio.get_running_loop()
    parent = asyncio.current_task()
    for sig in (signal.SIGTERM, signal.SIGINT):
        loop.add_signal_handler(sig, parent.cancel)
    async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=35)) as session:
        with contextlib.suppress(asyncio.CancelledError):
            await asyncio.gather(*(run_one(session, cfg) for cfg in APPS))


if __name__ == "__main__":
    mp.set_forkserver_preload(["aiogram", "aiosqlite", "apscheduler", "httpx"])
    asyncio.run(main())
