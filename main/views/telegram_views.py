from urllib.parse import urlencode

from django.http import HttpResponseServerError

from .common import *
from main.telegram_utils import send_telegram_message_to_user


@login_required
def generate_telegram_token(request):
    bot_username = settings.BOT_USERNAME
    if not settings.BOT_TOKEN or not bot_username:
        return HttpResponseServerError(
            "Telegram bot sozlanmagan. BOT_TOKEN va BOT_USERNAME ni tekshiring."
        )

    profile, _ = UserProfile.objects.get_or_create(user=request.user)
    profile.telegram_token = str(uuid.uuid4())
    profile.save(update_fields=["telegram_token"])

    start_parameter = urlencode({"start": profile.telegram_token})
    app_url = "tg://resolve?" + urlencode({
        "domain": bot_username,
        "start": profile.telegram_token,
    })
    web_url = f"https://t.me/{bot_username}?{start_parameter}"

    return render(
        request,
        "auth/telegram_connect.html",
        {
            "telegram_app_url": app_url,
            "telegram_web_url": web_url,
        },
    )


@login_required
def telegram_test(request):

    profile, _ = UserProfile.objects.get_or_create(user=request.user)
    if not profile.telegram_chat_id:
        return HttpResponse("Telegram ulanmagan ❌")

    res = send_telegram_message_to_user(
        request.user,
        """🎉 Stanford EduAI

Bu Notification Service orqali yuborilgan birinchi test xabari.

✅ Agar bu xabar kelgan bo'lsa, demak Notification System ishlayapti."""
    )

    if res is not None and res.ok:
        return HttpResponse("Telegramga yuborildi ✅")

    return HttpResponse("Telegramga yuborishda xatolik ❌")