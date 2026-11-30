import json
import re

import requests

from quiz.models import Question
from main.services.ai_provider import (
    AIProviderConfigurationError,
    get_ai_provider_config,
)


class AIQuestionGenerationError(Exception):
    pass


class AIQuestionConfigurationError(AIQuestionGenerationError):
    pass


CHOICE_TYPES = {"single", "multiple", "true_false"}


def generate_quiz_questions(quiz, question_type, difficulty, topic, count=1):
    try:
        ai_config = get_ai_provider_config()
    except AIProviderConfigurationError as exc:
        raise AIQuestionConfigurationError(str(exc)) from exc
    if not ai_config.api_key:
        raise AIQuestionConfigurationError(
            "AI API kaliti sozlanmagan. GROQ_API_KEY yoki OPENROUTER_API_KEY ni tekshiring."
        )

    if not 1 <= count <= 10:
        raise AIQuestionGenerationError(
            "Bir martada 1 tadan 10 tagacha savol yaratish mumkin."
        )

    question_type_label = dict(Question.QUESTION_TYPES)[question_type]
    difficulty_label = dict(Question.DIFFICULTY_CHOICES)[difficulty]
    lesson = quiz.lesson
    prompt = (
        f"Quyidagi ma'lumotlar asosida aynan {count} ta o'zbek tilidagi "
        "quiz savolini yarat.\n"
        f"Quiz: {quiz.title}\n"
        f"Quiz tavsifi: {quiz.description or 'Ko‘rsatilmagan'}\n"
        f"Dars: {lesson.title}\n"
        f"Dars mazmuni: {(lesson.content or '')[:5000]}\n"
        f"O‘qituvchi ko‘rsatmasi yoki mavzu: {topic or 'Dars mazmunidan tanla'}\n"
        f"Savol turi: {question_type_label} ({question_type})\n"
        f"Qiyinlik: {difficulty_label} ({difficulty})\n\n"
        "Savollar bir-biridan farqli bo'lsin. Faqat quyidagi shakldagi JSON "
        "obyektini qaytar, markdown yoki qo‘shimcha izohsiz:\n"
        '{"questions":[{"title":"savol matni","explanation":"izoh",'
        '"expected_answer":"kutilgan javob yoki baholash mezoni",'
        '"code":"kod savoli uchun boshlang‘ich kod, aks holda bo‘sh",'
        '"expected_code":"kod savoli uchun namunaviy yechim, aks holda bo‘sh",'
        '"options":[{"text":"variant","is_correct":true}]}]}\n'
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
            ai_config.url,
            headers=ai_config.headers,
            json={
                "model": ai_config.model,
                ai_config.max_tokens_parameter: min(1000 * count + 800, 8192),
                "messages": messages,
            },
            timeout=60,
        )
        status_code = getattr(response, "status_code", 200)
        if isinstance(status_code, int) and status_code >= 400:
            if status_code in {401, 403}:
                message = "AI API kaliti yaroqsiz yoki ruxsati yo‘q."
            elif status_code == 402:
                message = "AI hisobidagi mablag‘ yoki limitni tekshiring."
            elif status_code == 429:
                message = "AI so‘rovlari limiti tugadi. Birozdan so‘ng urinib ko‘ring."
            elif status_code == 404 and ai_config.provider == "groq":
                message = (
                    "Groq modeli topilmadi. GROQ_MODEL sozlamasida faol "
                    "model ID sini kiriting."
                )
            elif status_code == 400:
                message = "AI modeli so‘rovni qabul qilmadi. Model sozlamasini tekshiring."
            else:
                message = f"AI xizmatida xatolik yuz berdi (HTTP {status_code})."
            raise AIQuestionGenerationError(message)
        response_data = response.json()
    except ValueError as exc:
        raise AIQuestionGenerationError(
            "AI xizmati yaroqsiz javob qaytardi."
        ) from exc
    except requests.RequestException as exc:
        raise AIQuestionGenerationError(
            "AI xizmatiga ulanib bo‘lmadi."
        ) from exc

    if isinstance(response_data, dict) and response_data.get("error"):
        raise AIQuestionGenerationError(
            "AI so‘rovini bajara olmadi. Model va hisob sozlamalarini tekshiring."
        )

    try:
        content = response_data["choices"][0]["message"]["content"]
        if isinstance(content, list):
            content = "".join(
                item.get("text", "")
                for item in content
                if isinstance(item, dict) and item.get("type") == "text"
            )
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

        try:
            generated = json.loads(content)
        except json.JSONDecodeError:
            start = content.find("{")
            end = content.rfind("}")
            if start < 0 or end <= start:
                raise
            generated = json.loads(content[start:end + 1])
    except (KeyError, IndexError, TypeError, json.JSONDecodeError) as exc:
        raise AIQuestionGenerationError(
            "AI javobi JSON formatida emas. Qayta urinib ko‘ring."
        ) from exc

    if isinstance(generated, dict) and isinstance(generated.get("questions"), list):
        generated_questions = generated["questions"]
    elif count == 1 and isinstance(generated, dict):
        generated_questions = [generated]
    else:
        raise AIQuestionGenerationError(
            "AI savollar ro‘yxatini kerakli formatda qaytarmadi."
        )

    if len(generated_questions) != count:
        raise AIQuestionGenerationError(
            f"AI {count} ta o‘rniga {len(generated_questions)} ta savol yaratdi. "
            "Kamroq savol sonini tanlab qayta urinib ko‘ring."
        )

    return [
        _validate_generated_question(question, question_type)
        for question in generated_questions
    ]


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
