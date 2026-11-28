from asgiref.sync import async_to_sync
from .common import *
from main.telegram_utils import send_telegram_message_to_user


@login_required
def generate_telegram_token(request):

    profile, _ = UserProfile.objects.get_or_create(user=request.user)

    profile.telegram_token = str(uuid.uuid4())

    profile.save(update_fields=["telegram_token"])

    bot_username = getattr(settings, "BOT_USERNAME", "stanfordeduai_bot")

    return redirect(
        f"https://t.me/{bot_username}?start={profile.telegram_token}"
    )


@login_required
def telegram_test(request):

    profile, _ = UserProfile.objects.get_or_create(user=request.user)
    if not profile.telegram_chat_id:
        return HttpResponse("Telegram ulanmagan ❌")

    res = send_telegram_message_to_user(
        profile.telegram_chat_id,
        """🎉 Stanford EduAI

Bu Notification Service orqali yuborilgan birinchi test xabari.

✅ Agar bu xabar kelgan bo'lsa, demak Notification System ishlayapti."""
    )

    if res is not None and res.ok:
        return HttpResponse("Telegramga yuborildi ✅")

    return HttpResponse("Telegramga yuborishda xatolik ❌")