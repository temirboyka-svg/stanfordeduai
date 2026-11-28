from django.core.management.base import BaseCommand
from django.core.management.base import CommandError
from django.conf import settings

from aiogram import Bot, Dispatcher

import asyncio

from telegram_bot.handlers.start import router


class Command(BaseCommand):

    help = "Run Telegram Bot"

    async def start_bot(self):
        if not settings.BOT_TOKEN:
            raise CommandError(
                "BOT_TOKEN sozlanmagan. Railway Variables ga BOT_TOKEN qo'shing."
            )

        dp = Dispatcher()
        dp.include_router(router)

        async with Bot(token=settings.BOT_TOKEN) as bot:
            self.stdout.write(
                self.style.SUCCESS("Telegram bot polling boshlandi.")
            )
            await dp.start_polling(bot)

    def handle(self, *args, **kwargs):

        asyncio.run(
            self.start_bot()
        )