from django.core import signing

TOKEN_SALT = "telegram-connect"
TOKEN_MAX_AGE = 600   # 10 daqiqa


def create_connect_token(user_id: int) -> str:
    """
    URL-safe token yaratadi.
    """
    return signing.dumps(
        {"user_id": user_id},
        salt=TOKEN_SALT,
    )


def verify_connect_token(token: str):
    """
    Tokenni tekshiradi.
    """

    try:

        data = signing.loads(
            token,
            salt=TOKEN_SALT,
            max_age=TOKEN_MAX_AGE,
        )

        return data["user_id"]

    except Exception:

        return None