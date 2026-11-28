import requests

from django.conf import settings


class TelegramService:

    @staticmethod
    def send_message(chat_id, text):

        if not chat_id:
            return False

        url = (
            f"https://api.telegram.org/bot"
            f"{settings.BOT_TOKEN}"
            f"/sendMessage"
        )

        try:

            response = requests.post(

                url,

                json={
                    "chat_id": chat_id,
                    "text": text,
                    "parse_mode": "HTML"
                },

                timeout=10

            )

            return response.ok

        except Exception as e:

            print("Telegram Error:", e)

            return False