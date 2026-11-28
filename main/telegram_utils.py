import logging
import requests
from django.conf import settings

logger = logging.getLogger(__name__)


def _send_telegram(chat_id, message):
    token = getattr(settings, "BOT_TOKEN", None)
    if not token or not chat_id:
        return None

    url = f"https://api.telegram.org/bot{token}/sendMessage"
    try:
        return requests.post(
            url,
            data={"chat_id": chat_id, "text": message},
            timeout=5,
        )
    except requests.RequestException as exc:
        logger.warning("Telegram message delivery failed: %s", exc)
        return None


def send_telegram_message(message):
    """Admin/dev uchun — BOT_ADMIN_CHAT_ID env o'zgaruvchisidan oladi."""
    admin_chat_id = getattr(settings, 'BOT_ADMIN_CHAT_ID', None)
    return _send_telegram(admin_chat_id, message)


def send_telegram_message_to_user(chat_id, message):
    """Foydalanuvchiga uning chat_id si orqali xabar yuborish."""
    return _send_telegram(chat_id, message)
