import mimetypes
from .common import *


@login_required
def chatbot(request):

    response_text = ""

    if request.method == "POST":

        question = (request.POST.get("question") or "").strip()

        attachment = request.FILES.get("attachment")

        if not question and not attachment:
            response_text = "Iltimos, savol kiriting yoki fayl yuklang."
        elif not settings.OPENROUTER_API_KEY:
            response_text = "AI xizmati sozlanmagan (OPENROUTER_API_KEY mavjud emas)."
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

            url = "https://openrouter.ai/api/v1/chat/completions"

            headers = {
                "Authorization": f"Bearer {settings.OPENROUTER_API_KEY}",
                "Content-Type": "application/json"
            }

            data = {
                "model": getattr(settings, "OPENROUTER_MODEL", "google/gemini-2.5-flash"),
                "max_tokens": 1200,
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

            try:
                response = requests.post(
                    url,
                    headers=headers,
                    json=data,
                    timeout=60
                )
                result = response.json()

                if "choices" in result and result["choices"]:
                    response_text = result["choices"][0]["message"]["content"]
                else:
                    error_msg = result.get("error", {}).get("message", "Noma'lum xatolik")
                    response_text = f"AI javob qaytara olmadi: {error_msg}"

            except Exception as e:
                response_text = f"Xatolik yuz berdi: {str(e)}"

    return render(
        request,
        "ai/chatbot.html",
        {
            "response": response_text
        }
    )