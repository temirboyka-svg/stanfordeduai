"""
Stanford EduAI

Test Service

Bu modul test natijasini
hisoblash bilan shug'ullanadi.

Version: 1.0
"""

from dataclasses import dataclass


@dataclass
class TestResultData:
    score: int
    percentage: int
    passed: bool
    ai_message: str

def build_ai_message(
        percentage,
):
    if percentage == 100:

        return (
            "Mukammal natija! "
            "Siz testni a'lo darajada topshirdingiz."
        )

    elif percentage >= 90:

        return (
            "Juda yaxshi natija! "
            "Sizning bilimingiz yuqori."
        )

    elif percentage >= 80:

        return (
            "Tabriklaymiz! "
            "Siz testdan muvaffaqiyatli o'tdingiz."
        )

    elif percentage >= 50:

        return (
            "Yaxshi harakat. "
            "Yanada ko'proq mashq qiling."
        )

    return (
        "Natija past. "
        "Qayta urinib ko'ring."
    )

def calculate_percentage(
        score,
        total_questions,
):

    if total_questions == 0:
        return 0

    return int(
        score / total_questions * 100
    )

def is_test_passed(
        percentage,
):

    return percentage >= 80

def calculate_score(
        tests,
        post_data,
):
    score = 0

    for test in tests:

        user_answer = post_data.get(
            str(test.id)
        )

        if user_answer == test.correct_answer:
            score += 1

    return score