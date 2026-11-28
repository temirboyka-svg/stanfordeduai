"""
Stanford EduAI

Telegram Test Result Message Template

Version: 1.0
"""


def build_test_result_message(
    test_name,
    score,
    total,
):

    percent = round(score / total * 100)

    return f"""
    🏆 <b>Test yakunlandi</b>

    📚 <b>Test:</b> {test_name}

    🎯 <b>Ball:</b> {score} / {total}

    📈 <b>Foiz:</b> {percent}%

    🎉 Tabriklaymiz! Davom eting!
    """