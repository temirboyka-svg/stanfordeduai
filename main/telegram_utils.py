import logging
import requests
from django.conf import settings
from main.models import UserProfile

logger = logging.getLogger(__name__)


def _send_telegram(chat_id, message):
    token = getattr(settings, "BOT_TOKEN", None)
    if not token or not chat_id:
        return None

    url = f"https://api.telegram.org/bot{token}/sendMessage"
    try:
        response = requests.post(
            url,
            data={"chat_id": chat_id, "text": message},
            timeout=5,
        )
        if not response.ok:
            logger.warning(
                "Telegram API rejected a message with status %s",
                response.status_code,
            )
        return response
    except requests.RequestException as exc:
        logger.warning("Telegram message delivery failed: %s", exc)
        return None


def send_telegram_message(message):
    """Admin/dev uchun — BOT_ADMIN_CHAT_ID env o'zgaruvchisidan oladi."""
    admin_chat_id = getattr(settings, 'BOT_ADMIN_CHAT_ID', None)
    return _send_telegram(admin_chat_id, message)


def send_telegram_message_to_user(user, message):
    """Foydalanuvchiga uning ulangan Telegram chatiga xabar yuborish."""
    profile = UserProfile.objects.filter(user=user).only(
        "telegram_chat_id"
    ).first()
    if not profile:
        return None
    return _send_telegram(profile.telegram_chat_id, message)
