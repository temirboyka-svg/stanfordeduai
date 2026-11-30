import json
import re

import requests

from main.models import Assignment
from main.services.ai_provider import (
    AIProviderConfigurationError,
    get_ai_provider_config,
)


class AIAssignmentGenerationError(Exception):
    pass


def generate_assignment(
    lesson,
    topic,
    level_preference,
    score,
    question_count=1,
    draft_title="",
    draft_description="",
):
    try:
        ai_config = get_ai_provider_config()
    except AIProviderConfigurationError as exc:
        raise AIAssignmentGenerationError(str(exc)) from exc
    if not ai_config.api_key:
        raise AIAssignmentGenerationError(
            "AI API kaliti sozlanmagan. GROQ_API_KEY yoki OPENROUTER_API_KEY ni tekshiring."
        )

    level_instructions = {
        "auto": "Qiyinlik darajasini mavzu va topshiriq hajmiga qarab tanla.",
        "easy": "Topshiriqni boshlovchilar uchun oson darajada tuz.",
        "medium": "Topshiriqni o‘rtacha tajribadagi o‘quvchilar uchun tuz.",
        "hard": "Topshiriqni chuqur fikrlash va mustaqil yechim talab qiladigan qiyin darajada tuz.",
    }
    problems_example = json.dumps(
        [
            f"{index}-masala yoki savol"
            for index in range(1, question_count + 1)
        ],
        ensure_ascii=False,
    )
    prompt = (
        "O‘qituvchi uchun aniq, amalda bajariladigan o‘zbekcha vazifa yarat. "
        "Vazifa dars mavzusi va berilgan ko‘rsatmaga mos bo‘lsin, noaniq "
        "umumiy topshiriq bo‘lmasin.\n"
        f"Kurs: {lesson.course.title}\n"
        f"Dars: {lesson.title}\n"
        f"Dars mazmuni: {(lesson.content or '')[:5000]}\n"
        f"O‘qituvchi mavzusi/ko‘rsatmasi: {topic}\n"
        f"O‘qituvchi kiritgan nom uchun yo‘nalish: {draft_title or 'berilmagan'}\n"
        "O‘qituvchi kiritgan tavsif uchun yo‘nalish: "
        f"{draft_description or 'berilmagan'}\n"
        f"Aynan {question_count} ta mustaqil masala yoki savol tuz. "
        "Kam ham, ko‘p ham bo‘lmasin. Har bir masala alohida, aniq va "
        "bajariladigan bo‘lsin; savollarni instructions yoki rubric ichida "
        "takrorlama.\n"
        f"Vazifa eng ko‘pi bilan {score} ball bilan baholanadi.\n"
        f"Qiyinlik talabi: {level_instructions[level_preference]}\n\n"
        "Vazifa turini o‘zing tanla: dastur yozish yoki kodni tuzatish talab "
        "qilinsa `code`; yozma tushuntirish, hisoblash yoki savolga javob "
        "kerak bo‘lsa `text`; topshiriqning natijasi alohida hujjat/rasm/"
        "matn-kod fayli sifatida topshirilishi zarur bo‘lsagina `file` tanla. "
        "instructions maydonida umumiy ko‘rsatmalarni, problems massivida "
        "so‘ralgan sondagi masalalarni, rubric maydonida esa ballari yig‘indisi "
        "aynan maksimal ballga teng mezonni ber. Fayl turi haqiqatan zarur "
        "bo‘lgandagina `file` tanla; "
        "topshiriladigan fayl tarkibi va formatini aniq ko‘rsat. Avtomatik "
        "AI tekshiruvi matn/kod fayllari va JPG/PNG/WEBP rasmlarni o‘qiy oladi; "
        "boshqa fayl turlarini o‘qituvchi ko‘rib chiqadi.\n"
        "Qiyinlik qiymati `easy`, `medium` yoki `hard` bo‘lsin. Agar "
        "o‘qituvchi aniq qiyinlik tanlagan bo‘lsa, boshqa darajani qaytarma.\n\n"
        "Faqat quyidagi JSON obyektini qaytar; problems massivida aynan "
        f"{question_count} ta matn bo‘lsin:\n"
        '{"title":"qisqa va aniq vazifa nomi",'
        '"instructions":"umumiy ko‘rsatmalar",'
        f'"problems":{problems_example},'
        '"rubric":"ballar bo‘yicha baholash mezoni",'
        '"assignment_type":"code","level":"medium"}'
    )

    try:
        response = requests.post(
            ai_config.url,
            headers=ai_config.headers,
            json={
                "model": ai_config.model,
                ai_config.max_tokens_parameter: 3000,
                "messages": [
                    {
                        "role": "system",
                        "content": (
                            "Sen ta'lim vazifalarini puxta loyihalovchi "
                            "yordamchisan. Faqat amaliy, o‘lchanadigan va "
                            "darsga mos topshiriq tuz."
                        ),
                    },
                    {"role": "user", "content": prompt},
                ],
            },
            timeout=60,
        )
        status_code = getattr(response, "status_code", 200)
        if isinstance(status_code, int) and status_code >= 400:
            if status_code in {401, 403}:
                message = "AI API kaliti yoki model ruxsatini tekshiring."
            elif status_code == 402:
                message = "AI hisobidagi mablag‘ yoki limitni tekshiring."
            elif status_code == 429:
                message = "AI so‘rovlari limiti tugadi."
            elif status_code == 404 and ai_config.provider == "groq":
                message = (
                    "Groq modeli topilmadi. GROQ_MODEL sozlamasida faol "
                    "model ID sini kiriting."
                )
            else:
                message = f"AI xizmatida xatolik yuz berdi (HTTP {status_code})."
            raise AIAssignmentGenerationError(message)
        response_data = response.json()
    except ValueError as exc:
        raise AIAssignmentGenerationError(
            "AI xizmati yaroqsiz javob qaytardi."
        ) from exc
    except requests.RequestException as exc:
        raise AIAssignmentGenerationError(
            "AI xizmatiga ulanib bo‘lmadi."
        ) from exc

    if isinstance(response_data, dict) and response_data.get("error"):
        raise AIAssignmentGenerationError(
            "AI vazifa yaratish so‘rovini bajara olmadi."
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
            result = json.loads(content)
        except json.JSONDecodeError:
            start = content.find("{")
            end = content.rfind("}")
            if start < 0 or end <= start:
                raise
            result = json.loads(content[start:end + 1])
    except (KeyError, IndexError, TypeError, json.JSONDecodeError) as exc:
        raise AIAssignmentGenerationError(
            "AI javobi kerakli formatda emas. Qayta urinib ko‘ring."
        ) from exc

    if not isinstance(result, dict):
        raise AIAssignmentGenerationError(
            "AI vazifani kerakli formatda yaratmadi."
        )

    title = result.get("title")
    instructions = result.get("instructions")
    problems = result.get("problems")
    rubric = result.get("rubric")
    assignment_type = result.get("assignment_type")
    level = result.get("level")
    valid_types = {value for value, _ in Assignment.ASSIGNMENT_TYPES}
    valid_levels = {value for value, _ in Assignment.LEVEL_CHOICES}

    if not isinstance(title, str) or not title.strip() or len(title.strip()) > 255:
        raise AIAssignmentGenerationError("AI vazifa nomini to‘g‘ri yaratmadi.")
    if not isinstance(instructions, str) or not instructions.strip():
        raise AIAssignmentGenerationError(
            "AI vazifa ko‘rsatmalarini to‘g‘ri yaratmadi."
        )
    if (
        not isinstance(problems, list)
        or len(problems) != question_count
        or any(
            not isinstance(problem, str)
            or not problem.strip()
            or len(problem.strip()) > 2000
            for problem in problems
        )
    ):
        raise AIAssignmentGenerationError(
            f"AI aynan {question_count} ta masala yaratmadi. Qayta urinib ko‘ring."
        )
    if not isinstance(rubric, str) or not rubric.strip():
        raise AIAssignmentGenerationError(
            "AI baholash mezonini to‘g‘ri yaratmadi."
        )
    if not isinstance(assignment_type, str) or assignment_type not in valid_types:
        raise AIAssignmentGenerationError(
            "AI vazifa turini to‘g‘ri tanlamadi."
        )
    if level_preference != "auto":
        level = level_preference
    if not isinstance(level, str) or level not in valid_levels:
        raise AIAssignmentGenerationError(
            "AI qiyinlik darajasini to‘g‘ri tanlamadi."
        )

    description = (
        f"{instructions.strip()}\n\n"
        + "\n".join(
            f"{index}. {problem.strip()}"
            for index, problem in enumerate(problems, start=1)
        )
        + f"\n\nBaholash mezoni: {rubric.strip()}"
    )
    if len(description) > 10000:
        raise AIAssignmentGenerationError(
            "AI yaratgan vazifa tavsifi juda uzun. Qayta urinib ko‘ring."
        )

    return {
        "title": title.strip(),
        "description": description,
        "assignment_type": assignment_type,
        "level": level,
        "score": score,
        "question_count": question_count,
    }
