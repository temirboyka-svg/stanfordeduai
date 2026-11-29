import json
import re

import requests
from django.conf import settings

from main.models import Assignment


class AIAssignmentGenerationError(Exception):
    pass


def generate_assignment(
    lesson,
    topic,
    level_preference,
    score,
    draft_title="",
    draft_description="",
):
    api_key = settings.OPENROUTER_API_KEY
    if not api_key:
        raise AIAssignmentGenerationError(
            "AI sozlanmagan. OPENROUTER_API_KEY ni tekshiring."
        )

    level_instructions = {
        "auto": "Qiyinlik darajasini mavzu va topshiriq hajmiga qarab tanla.",
        "easy": "Topshiriqni boshlovchilar uchun oson darajada tuz.",
        "medium": "Topshiriqni o‘rtacha tajribadagi o‘quvchilar uchun tuz.",
        "hard": "Topshiriqni chuqur fikrlash va mustaqil yechim talab qiladigan qiyin darajada tuz.",
    }
    prompt = (
        "O‘qituvchi uchun bitta aniq, amalda bajariladigan o‘zbekcha vazifa "
        "yarat. Vazifa dars mavzusi va berilgan ko‘rsatmaga mos bo‘lsin, "
        "noaniq umumiy topshiriq bo‘lmasin.\n"
        f"Kurs: {lesson.course.title}\n"
        f"Dars: {lesson.title}\n"
        f"Dars mazmuni: {(lesson.content or '')[:5000]}\n"
        f"O‘qituvchi mavzusi/ko‘rsatmasi: {topic}\n"
        f"O‘qituvchi kiritgan nom uchun yo‘nalish: {draft_title or 'berilmagan'}\n"
        "O‘qituvchi kiritgan tavsif uchun yo‘nalish: "
        f"{draft_description or 'berilmagan'}\n"
        f"Vazifa eng ko‘pi bilan {score} ball bilan baholanadi.\n"
        f"Qiyinlik talabi: {level_instructions[level_preference]}\n\n"
        "Vazifa turini o‘zing tanla: dastur yozish yoki kodni tuzatish talab "
        "qilinsa `code`; yozma tushuntirish, hisoblash yoki savolga javob "
        "kerak bo‘lsa `text`; topshiriqning natijasi alohida hujjat/rasm/"
        "matn-kod fayli sifatida topshirilishi zarur bo‘lsagina `file` tanla. "
        "Kod vazifasida talablar, shartlar va tekshiriladigan natijalarni "
        "aniq yoz. Matnli vazifada savollar yoki bajariladigan bosqichlarni "
        "aniq bandla. Tavsifda kutiladigan natija va jami ko‘rsatilgan ballga "
        "mos, bandlari yig‘indisi aynan shu ballga teng baholash mezonini "
        "ham yoz. Fayl turi haqiqatan zarur bo‘lgandagina `file` tanla; "
        "topshiriladigan fayl tarkibi va formatini aniq ko‘rsat. Avtomatik "
        "AI tekshiruvi matn/kod fayllari va JPG/PNG/WEBP rasmlarni o‘qiy oladi; "
        "boshqa fayl turlarini o‘qituvchi ko‘rib chiqadi.\n"
        "Qiyinlik qiymati `easy`, `medium` yoki `hard` bo‘lsin. Agar "
        "o‘qituvchi aniq qiyinlik tanlagan bo‘lsa, boshqa darajani qaytarma.\n\n"
        "Faqat quyidagi JSON obyektini qaytar:\n"
        '{"title":"qisqa va aniq vazifa nomi",'
        '"description":"o‘quvchi bajarishi kerak bo‘lgan to‘liq topshiriq",'
        '"assignment_type":"code","level":"medium"}'
    )

    try:
        response = requests.post(
            "https://openrouter.ai/api/v1/chat/completions",
            headers={
                "Authorization": f"Bearer {api_key}",
                "Content-Type": "application/json",
                "HTTP-Referer": "https://stanfordeduai.up.railway.app",
                "X-Title": "Stanford EduAI",
            },
            json={
                "model": getattr(
                    settings,
                    "OPENROUTER_MODEL",
                    "google/gemini-2.5-flash",
                ),
                "max_tokens": 1200,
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
                message = "OpenRouter API kaliti yoki model ruxsatini tekshiring."
            elif status_code == 402:
                message = "OpenRouter hisobidagi mablag‘ yoki limitni tekshiring."
            elif status_code == 429:
                message = "AI so‘rovlari limiti tugadi."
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
            "OpenRouter AI vazifa yaratish so‘rovini bajara olmadi."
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
    description = result.get("description")
    assignment_type = result.get("assignment_type")
    level = result.get("level")
    valid_types = {value for value, _ in Assignment.ASSIGNMENT_TYPES}
    valid_levels = {value for value, _ in Assignment.LEVEL_CHOICES}

    if not isinstance(title, str) or not title.strip() or len(title.strip()) > 255:
        raise AIAssignmentGenerationError("AI vazifa nomini to‘g‘ri yaratmadi.")
    if (
        not isinstance(description, str)
        or not description.strip()
        or len(description.strip()) > 10000
    ):
        raise AIAssignmentGenerationError(
            "AI vazifa tavsifini to‘g‘ri yaratmadi."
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

    return {
        "title": title.strip(),
        "description": description.strip(),
        "assignment_type": assignment_type,
        "level": level,
        "score": score,
    }
