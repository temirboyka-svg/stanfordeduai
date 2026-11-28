from telegram_bot.services.sender import send_message
from telegram_bot.templates.test_result import (
    build_test_result_message,
)


async def notify_test_result(
    user,
    score,
    total,
    test_name,
):
    text = build_test_result_message(
        test_name=test_name,
        score=score,
        total=total,
    )

    return await send_message(
        user=user,
        text=text,
    )