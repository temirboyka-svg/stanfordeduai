import mimetypes
from .common import *
from main.services.ai_provider import (
    AIProviderConfigurationError,
    get_ai_provider_config,
)


@login_required
def chatbot(request):

    response_text = ""

    if request.method == "POST":

        question = (request.POST.get("question") or "").strip()

        attachment = request.FILES.get("attachment")

        if not question and not attachment:
            response_text = "Iltimos, savol kiriting yoki fayl yuklang."
        elif not (
            settings.GROQ_API_KEY or settings.OPENROUTER_API_KEY
        ):
            response_text = (
                "AI API kaliti sozlanmagan. GROQ_API_KEY yoki "
                "OPENROUTER_API_KEY ni tekshiring."
            )
        else:
            user_content = question

            if attachment:

                ChatAttachment.objects.create(
                    user=request.user,
                    question=question,
                    file=attachment
                )

                attachment.seek(0)
                content_type = getattr(attachment, "content_type", "") or mimetypes.guess_type(attachment.name)[0] or ""

                if content_type.startswith("image/"):
                    image_base64 = base64.b64encode(
                        attachment.read()
                    ).decode("utf-8")

                    user_content = [
                        {
                            "type": "text",
                            "text": question or "Ushbu rasmni tahlil qilib tushuntirib ber."
                        },
                        {
                            "type": "image_url",
                            "image_url": {
                                "url": f"data:{content_type};base64,{image_base64}"
                            }
                        }
                    ]
                else:
                    file_text = attachment.read(20000).decode("utf-8", errors="replace")
                    user_content = f"{question}\n\n[Biriktirilgan fayl: {attachment.name}]\n{file_text}"

            try:
                ai_config = get_ai_provider_config()
                if not ai_config.api_key:
                    raise AIProviderConfigurationError(
                        "AI API kaliti sozlanmagan. GROQ_API_KEY yoki "
                        "OPENROUTER_API_KEY ni tekshiring."
                    )
                data = {
                    "model": ai_config.model,
                    ai_config.max_tokens_parameter: 1200,
                    "messages": [
                        {
                            "role": "system",
                            "content": (
                                "Sen informatika, Python, Django va dasturlash "
                                "bo‘yicha professional o‘qituvchisan. "
                                "Savollarga o‘zbek tilida tushunarli va batafsil javob ber."
                            )
                        },
                        {
                            "role": "user",
                            "content": user_content
                        }
                    ]
                }
                response = requests.post(
                    ai_config.url,
                    headers=ai_config.headers,
                    json=data,
                    timeout=60
                )
                response.raise_for_status()
                result = response.json()

                choices = result.get("choices") if isinstance(result, dict) else None
                if not isinstance(choices, list) or not choices:
                    raise ValueError("AI response has no choices.")
                message = choices[0].get("message", {})
                content = message.get("content") if isinstance(message, dict) else None
                if isinstance(content, list):
                    content = "".join(
                        item.get("text", "")
                        for item in content
                        if isinstance(item, dict) and item.get("type") == "text"
                    )
                if not isinstance(content, str) or not content.strip():
                    raise ValueError("AI response content is empty.")
                response_text = content.strip()

            except AIProviderConfigurationError as exc:
                response_text = str(exc)
            except requests.HTTPError as exc:
                status_code = exc.response.status_code if exc.response else 0
                if status_code in {401, 403}:
                    response_text = "AI API kaliti yoki model ruxsatini tekshiring."
                elif status_code == 402:
                    response_text = "AI hisobidagi mablag‘ yoki limitni tekshiring."
                elif status_code == 429:
                    response_text = "AI so‘rovlari limiti tugadi. Birozdan so‘ng urinib ko‘ring."
                elif status_code == 404 and ai_config.provider == "groq":
                    response_text = (
                        "Groq modeli topilmadi. GROQ_MODEL sozlamasida faol "
                        "model ID sini kiriting."
                    )
                else:
                    response_text = (
                        f"AI xizmatida xatolik yuz berdi (HTTP {status_code})."
                    )
            except requests.RequestException:
                response_text = "AI xizmatiga ulanib bo‘lmadi."
            except (ValueError, KeyError, IndexError, TypeError):
                response_text = "AI yaroqsiz javob qaytardi. Qayta urinib ko‘ring."

    return render(
        request,
        "ai/chatbot.html",
        {
            "response": response_text
        }
    )