import json
import re

import requests
from django.conf import settings

from quiz.models import Question


class AIQuestionGenerationError(Exception):
    pass


class AIQuestionConfigurationError(AIQuestionGenerationError):
    pass


CHOICE_TYPES = {"single", "multiple", "true_false"}


def generate_quiz_question(quiz, question_type, difficulty, topic):
    if not settings.OPENROUTER_API_KEY:
        raise AIQuestionConfigurationError

    question_type_label = dict(Question.QUESTION_TYPES)[question_type]
    difficulty_label = dict(Question.DIFFICULTY_CHOICES)[difficulty]
    lesson = quiz.lesson
    prompt = (
        "Quyidagi ma'lumotlar asosida bitta o'zbek tilidagi quiz savolini yarat.\n"
        f"Quiz: {quiz.title}\n"
        f"Quiz tavsifi: {quiz.description or 'Ko‘rsatilmagan'}\n"
        f"Dars: {lesson.title}\n"
        f"Dars mazmuni: {(lesson.content or '')[:5000]}\n"
        f"O‘qituvchi ko‘rsatmasi yoki mavzu: {topic or 'Dars mazmunidan tanla'}\n"
        f"Savol turi: {question_type_label} ({question_type})\n"
        f"Qiyinlik: {difficulty_label} ({difficulty})\n\n"
        "Faqat quyidagi JSON obyektini qaytar, markdown yoki qo‘shimcha izohsiz:\n"
        '{"title":"savol matni","explanation":"izoh",'
        '"expected_answer":"kutilgan javob yoki baholash mezoni",'
        '"code":"kod savoli uchun boshlang‘ich kod, aks holda bo‘sh",'
        '"expected_code":"kod savoli uchun namunaviy yechim, aks holda bo‘sh",'
        '"options":[{"text":"variant","is_correct":true}]}\n'
        "single turi uchun 4 ta variant va aynan 1 ta to‘g‘ri javob yarat. "
        "multiple uchun 4 ta variant va kamida 1 ta to‘g‘ri javob yarat. "
        "true_false uchun aynan To‘g‘ri va Noto‘g‘ri variantlarini, ulardan "
        "faqat bittasini to‘g‘ri qilib yarat. short_text va essay turlari uchun "
        "options bo‘sh ro‘yxat bo‘lsin va expected_answer javob/mezonni bersin. "
        "code turi uchun options bo‘sh, code boshlang‘ich kod, expected_code "
        "esa to‘liq namunaviy yechim bo‘lsin. Code savolida darsda ko‘rsatilgan "
        "dasturlash tilidan foydalan; til noma’lum bo‘lsa Python tanla."
    )
    messages = [
        {
            "role": "system",
            "content": (
                "Sen o‘qituvchilar uchun aniq, yoshga mos va dars mavzusiga "
                "tegishli test savollari tuzadigan yordamchisan. Javobing "
                "yaroqli JSON bo‘lishi shart."
            ),
        },
        {"role": "user", "content": prompt},
    ]

    try:
        response = requests.post(
            "https://openrouter.ai/api/v1/chat/completions",
            headers={
                "Authorization": f"Bearer {settings.OPENROUTER_API_KEY}",
                "Content-Type": "application/json",
            },
            json={
                "model": getattr(
                    settings,
                    "OPENROUTER_MODEL",
                    "google/gemini-2.5-flash",
                ),
                "max_tokens": 1800,
                "response_format": {"type": "json_object"},
                "messages": messages,
            },
            timeout=45,
        )
        response.raise_for_status()
        response_data = response.json()
    except requests.RequestException as exc:
        raise AIQuestionGenerationError(
            "AI xizmatiga ulanib bo‘lmadi."
        ) from exc
    except ValueError as exc:
        raise AIQuestionGenerationError(
            "AI xizmati yaroqsiz javob qaytardi."
        ) from exc

    try:
        content = response_data["choices"][0]["message"]["content"]
        if not isinstance(content, str):
            raise TypeError("AI response content must be text.")

        content = content.strip()
        fenced_json = re.fullmatch(
            r"```(?:json)?\s*(.*?)\s*```",
            content,
            flags=re.IGNORECASE | re.DOTALL,
        )
        if fenced_json:
            content = fenced_json.group(1)

        generated = json.loads(content)
    except (KeyError, IndexError, TypeError, json.JSONDecodeError) as exc:
        raise AIQuestionGenerationError(
            "AI savolni kerakli formatda yarata olmadi."
        ) from exc

    return _validate_generated_question(generated, question_type)


def _validate_generated_question(generated, question_type):
    if not isinstance(generated, dict):
        raise AIQuestionGenerationError(
            "AI savolni kerakli formatda yarata olmadi."
        )

    title = _text_value(generated, "title", required=True)
    explanation = _text_value(generated, "explanation")
    expected_answer = _text_value(generated, "expected_answer")
    code = _text_value(generated, "code")
    expected_code = _text_value(generated, "expected_code")
    options = generated.get("options", [])

    if question_type in CHOICE_TYPES:
        if not isinstance(options, list) or not 2 <= len(options) <= 6:
            raise AIQuestionGenerationError(
                "AI kamida 2 ta va ko‘pi bilan 6 ta javob varianti yaratishi kerak."
            )

        normalized_options = []
        for option in options:
            if not isinstance(option, dict):
                raise AIQuestionGenerationError(
                    "AI javob variantlarini noto‘g‘ri formatda yaratdi."
                )
            text = _text_value(option, "text", required=True)
            is_correct = option.get("is_correct")
            if not isinstance(is_correct, bool):
                raise AIQuestionGenerationError(
                    "AI to‘g‘ri javoblarni belgilay olmadi."
                )
            normalized_options.append({
                "text": text,
                "is_correct": is_correct,
            })

        correct_count = sum(
            option["is_correct"] for option in normalized_options
        )
        if question_type in {"single", "true_false"} and correct_count != 1:
            raise AIQuestionGenerationError(
                "AI aynan bitta to‘g‘ri javob yaratmadi."
            )
        if question_type == "multiple" and correct_count < 1:
            raise AIQuestionGenerationError(
                "AI kamida bitta to‘g‘ri javob yaratmadi."
            )
        if question_type == "true_false" and len(normalized_options) != 2:
            raise AIQuestionGenerationError(
                "To‘g‘ri/Noto‘g‘ri savolida 2 ta variant bo‘lishi kerak."
            )
    else:
        normalized_options = []

    if question_type in {"short_text", "essay"} and not expected_answer:
        raise AIQuestionGenerationError(
            "AI kutilgan javob yoki baholash mezonini yaratmadi."
        )
    if question_type == "code" and not expected_code:
        raise AIQuestionGenerationError(
            "AI kod savoli uchun namunaviy yechim yaratmadi."
        )

    return {
        "title": title,
        "explanation": explanation,
        "expected_answer": expected_answer,
        "code": code,
        "expected_code": expected_code,
        "options": normalized_options,
    }


def _text_value(data, key, required=False):
    value = data.get(key, "")
    if not isinstance(value, str):
        raise AIQuestionGenerationError(
            "AI savolni kerakli formatda yarata olmadi."
        )
    value = value.strip()
    if required and not value:
        raise AIQuestionGenerationError(
            "AI savol matnini yaratmadi."
        )
    return value
