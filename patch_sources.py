from pathlib import Path

def edit(filename, old, new):
    p = Path(filename)
    t = p.read_text()
    if old not in t:
        raise RuntimeError(f"Unexpected source version: {filename}")
    p.write_text(t.replace(old, new))

edit("oyama/media/charts.py",
     "import matplotlib\nmatplotlib.use('Agg')\nimport matplotlib.pyplot as plt\n",
     "")
edit("oyama/media/charts.py", "    def draw():\n", "    def draw():\n        import matplotlib.pyplot as plt\n")
edit("oyama/config/settings.py", "from pydantic import BaseModel, field_validator",
     "from pydantic import BaseModel, ConfigDict, field_validator")
edit("oyama/config/settings.py", "class Settings(BaseModel):\n",
     "class Settings(BaseModel):\n    model_config = ConfigDict(hide_input_in_errors=True)\n")

edit("jpn/locales.py", "{lang}", "{language_name}")
edit("jpn/handlers/settings.py", "lang=lang_name,", "language_name=lang_name,")

edit("oyama/main.py", "    mistral = MistralClient(settings.MISTRAL_API_KEY)\n",
     "    mistral = MistralClient(settings.MISTRAL_API_KEY)\n    ai_probe = asyncio.create_task(mistral.probe())\n")


# Production schedule is explicitly tied to Uzbekistan time.
edit("support/scheduler.py", "from apscheduler.schedulers.asyncio import AsyncIOScheduler", "from zoneinfo import ZoneInfo\n\nfrom apscheduler.schedulers.asyncio import AsyncIOScheduler")
edit("support/scheduler.py", "scheduler = AsyncIOScheduler()", "scheduler = AsyncIOScheduler(timezone=ZoneInfo('Asia/Tashkent'))")
edit("support/scheduler.py", "        minute=0,", "        minute=20,")
edit("jpn/config.py", "DEFAULT_DAILY_TIME = \"09:00\"", "DEFAULT_DAILY_TIME = \"18:30\"")
edit("jpn/scheduler.py", "import logging", "import asyncio\nimport logging\n\nfrom aiogram.exceptions import TelegramRetryAfter")
edit("jpn/scheduler.py", "    for word in words:\n        await add_word_to_srs(user_id, word)\n    for kanji in kanji_list:\n        await add_kanji_to_srs(user_id, kanji)\n\n    text =", "    text =")
edit("jpn/scheduler.py", "    try:\n        await bot.send_message(user_id, text)\n    except Exception as error:\n        logger.warning(\"Не удалось отправить рассылку %s: %s\", user_id, error)", "    try:\n        try:\n            message = await bot.send_message(user_id, text)\n        except TelegramRetryAfter as error:\n            if not 0 <= error.retry_after <= 15:\n                raise\n            await asyncio.sleep(error.retry_after + 1)\n            message = await bot.send_message(user_id, text)\n    except Exception as error:\n        logger.warning(\"JPN_DAILY_UNCONFIRMED: %s\", type(error).__name__)\n        return False\n\n    if not message or not message.message_id:\n        return False\n    try:\n        for word in words:\n            await add_word_to_srs(user_id, word)\n        for kanji in kanji_list:\n            await add_kanji_to_srs(user_id, kanji)\n    except Exception as error:\n        logger.warning(\"JPN_DAILY_SRS_ERROR: %s\", type(error).__name__)\n    return True")
edit("jpn/scheduler.py", "        if user[\"lang\"] is None:\n            continue", "        if user[\"lang\"] is None or user[\"is_blocked\"]:\n            continue")
edit("jpn/scheduler.py", "        await database.set_last_daily_date(user[\"user_id\"], today)\n        await build_and_send_daily(bot, user)", "        if await build_and_send_daily(bot, user):\n            await database.set_last_daily_date(user[\"user_id\"], today)")
edit("oyama/main.py", "from logging.handlers import RotatingFileHandler", "from logging.handlers import RotatingFileHandler\nfrom zoneinfo import ZoneInfo")
edit("oyama/main.py", "from aiogram.enums import ParseMode", "from aiogram.enums import ParseMode\nfrom aiogram.filters import Command")
edit("oyama/main.py", "    candidates = [u for u in users if u.trust > 40]", "    candidates = [\n        u for u in users\n        if u.trust > 40\n        and await db.get_setting(f\"checkins:{u.id}\", \"0\") == \"1\"\n        and not await db.is_user_banned(u.id)\n    ]")
edit("oyama/main.py", "    dp.include_router(admin_handler.router)", "    async def checkins_on(message):\n        if message.chat.type != \"private\" or message.from_user is None:\n            return\n        await db.set_setting(f\"checkins:{message.from_user.id}\", \"1\")\n        await message.answer(\"Личные сообщения включены. Махиро может написать в среду и субботу в 19:30 по Ташкенту. Отключить: /checkins_off\")\n\n    async def checkins_off(message):\n        if message.chat.type != \"private\" or message.from_user is None:\n            return\n        await db.set_setting(f\"checkins:{message.from_user.id}\", \"0\")\n        await message.answer(\"Махиро больше не будет писать первой. Личные напоминания не изменились.\")\n\n    dp.message.register(checkins_on, Command(\"checkins_on\"))\n    dp.message.register(checkins_off, Command(\"checkins_off\"))\n\n    dp.include_router(admin_handler.router)")
edit("oyama/main.py", "    scheduler = AsyncIOScheduler()", "    scheduler = AsyncIOScheduler(timezone=ZoneInfo('Asia/Tashkent'))")
edit("oyama/main.py", "scheduler.add_job(proactive_message, 'cron', hour='8,23', args=[bot, db, mistral, memory])", "scheduler.add_job(proactive_message, 'cron', day_of_week='wed,sat', hour=19, minute=30, args=[bot, db, mistral, memory])")
edit("oyama/main.py", "scheduler.add_job(perform_backup, 'cron', hour='3', minute='0', args=[bot, db])", "scheduler.add_job(perform_backup, 'cron', hour=3, minute=40, args=[bot, db])")
edit("oyama/main.py", "            BotCommand(command=\"reminders\", description=\"Список ваших активных напоминаний.\"),", "            BotCommand(command=\"reminders\", description=\"Список ваших активных напоминаний.\"),\n            BotCommand(command=\"checkins_on\", description=\"Разрешить Махиро иногда писать первой.\"),\n            BotCommand(command=\"checkins_off\", description=\"Отключить инициативные сообщения Махиро.\"),")
edit("support/scheduler.py", "from zoneinfo import ZoneInfo", "import logging\nfrom zoneinfo import ZoneInfo")
edit("support/scheduler.py", "    scheduler.start()", "    scheduler.start()\n    logging.info(\"SCHEDULE_SUPPORT %s\", [(job.func.__name__, job.next_run_time.isoformat()) for job in scheduler.get_jobs()])")
edit("jpn/scheduler.py", "    scheduler.start()", "    scheduler.start()\n    logger.info(\"SCHEDULE_JPN %s\", [(job.func.__name__, job.next_run_time.isoformat()) for job in scheduler.get_jobs()])")
edit("oyama/main.py", "    scheduler.start()", "    scheduler.start()\n    logging.info(\"SCHEDULE_OYAMA %s\", [(job.func.__name__, job.next_run_time.isoformat()) for job in scheduler.get_jobs()])")
edit("jpn/scheduler.py", "    grammar = await database.get_random_grammar(level)\n\n    text =", "    grammar = await database.get_random_grammar(level)\n    if not (words or kanji_list or grammar):\n        logger.warning(\"JPN_DAILY_NO_CONTENT\")\n        return False\n\n    text =")
edit("jpn/scheduler.py", "        if await build_and_send_daily(bot, user):\n            await database.set_last_daily_date(user[\"user_id\"], today)", "        try:\n            if await build_and_send_daily(bot, user):\n                await database.set_last_daily_date(user[\"user_id\"], today)\n        except Exception as error:\n            logger.warning(\"JPN_DAILY_USER_JOB_ERROR: %s\", type(error).__name__)")
