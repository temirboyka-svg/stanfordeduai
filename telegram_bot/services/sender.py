from aiogram import Bot
from django.conf import settings
from asgiref.sync import sync_to_async

from main.models import UserProfile


bot = Bot(token=settings.BOT_TOKEN)


async def send_message(user, text, parse_mode="HTML"):
    """
    Foydalanuvchiga Telegram xabar yuboradi.
    """

    try:

        profile = await sync_to_async(
            lambda: UserProfile.objects.only(
                "telegram_chat_id"
            ).get(user=user)
        )()

    except UserProfile.DoesNotExist:

        return False

    if not profile.telegram_chat_id:

        return False

    try:

        await bot.send_message(
            chat_id=profile.telegram_chat_id,
            text=text,
            parse_mode=parse_mode
        )

        return True

    except Exception as e:

        print("=" * 60)
        print("Telegram Error")
        print(e)
        print("=" * 60)

        return False