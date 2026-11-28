from aiogram import Router
from aiogram.filters import CommandStart
from aiogram.types import Message

from asgiref.sync import sync_to_async

from main.models import UserProfile

router = Router()


@router.message(CommandStart())
async def start_handler(message: Message):

    print("=" * 70)
    print("MESSAGE:", message.text)
    print("=" * 70)

    parts = message.text.split(maxsplit=1)

    if len(parts) != 2:
        await message.answer(
            "⚠️ Profil sahifasidagi <b>Telegram ulash</b> tugmasidan foydalaning.",
            parse_mode="HTML",
        )
        return

    token = parts[1]

    print("TOKEN:", token)

    try:

        profile = await sync_to_async(
            lambda: UserProfile.objects.select_related("user").get(
                telegram_token=token
            )
        )()

    except UserProfile.DoesNotExist:

        await message.answer(
            "❌ Havola eskirgan yoki noto'g'ri."
        )

        return

    profile.telegram_chat_id = str(message.chat.id)

    profile.telegram_token = None

    await sync_to_async(profile.save)(
        update_fields=[
            "telegram_chat_id",
            "telegram_token",
        ]
    )

    await message.answer(
        f"""
    ✅ <b>Telegram muvaffaqiyatli ulandi!</b>

👤 <b>Foydalanuvchi:</b> {profile.user.username}

    Endi Stanford EduAI sizga Telegram orqali xabar yuboradi.
    """,
        parse_mode="HTML",
    )

    print("SUCCESS")
    print("USER:", profile.user.username)
    print("CHAT ID:", message.chat.id)