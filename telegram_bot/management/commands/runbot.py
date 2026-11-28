from django.core.management.base import BaseCommand
from django.conf import settings

from aiogram import Bot
from aiogram import Dispatcher

import asyncio

from telegram_bot.handlers.start import router


class Command(BaseCommand):

    help = "Run Telegram Bot"

    async def start_bot(self):
        if not settings.BOT_TOKEN:
            self.stderr.write(
                self.style.ERROR("❌ BOT_TOKEN sozlanmagan (.env yoki Railway Variables ga qo'shing).")
            )
            return

        bot = Bot(
            token=settings.BOT_TOKEN
        )

        dp = Dispatcher()

        dp.include_router(router)

        self.stdout.write(
            self.style.SUCCESS(
                "🤖 Telegram Bot ishga tushdi."
            )
        )

        await dp.start_polling(bot)

    def handle(self, *args, **kwargs):

        asyncio.run(
            self.start_bot()
        )