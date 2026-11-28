import os
import asyncio
import django
from asgiref.sync import sync_to_async

os.environ.setdefault(
    "DJANGO_SETTINGS_MODULE",
    "config.settings"
)

django.setup()

from aiogram import Bot, Dispatcher
from aiogram.filters import CommandStart
from aiogram.types import Message

from main.models import UserProfile

BOT_TOKEN = os.getenv("BOT_TOKEN")

bot = Bot(BOT_TOKEN)
dp = Dispatcher()


@dp.message(CommandStart())
async def start(message: Message):

    parts = message.text.split()

    if len(parts) < 2:

        await message.answer(
            "Profil sahifasidagi Telegram ulash tugmasidan foydalaning."
        )

        return

    token = parts[1]

    try:

        profile = await sync_to_async(
            UserProfile.objects.get
        )(
            telegram_token=token
        )

        profile.telegram_chat_id = str(
            message.chat.id
        )

        await sync_to_async(
            profile.save
        )()

        await message.answer(
            "✅ Stanford EduAI akkauntingiz muvaffaqiyatli ulandi!"
        )

    except UserProfile.DoesNotExist:

        await message.answer(
            "❌ Token topilmadi."
        )


async def main():

    print("🤖 Stanford EduAI Bot ishga tushdi...")

    await dp.start_polling(bot)


if __name__ == "__main__":

    asyncio.run(main())