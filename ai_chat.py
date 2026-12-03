"""O'zbek va ingliz tillarida suhbatlashuvchi, veb-interfeys, Google va AI API qo'llab-quvvatlovchi Python AI."""

from __future__ import annotations

import ast
import json
import math
import operator
import os
import random
import re
import sys
import threading
import urllib.error
import urllib.parse
import urllib.request
import webbrowser
from datetime import datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

MEMORY_FILE = Path(__file__).resolve().parent / "ai_memory.json"
ENV_FILE = Path(__file__).resolve().parent / ".env"
EXIT_COMMANDS = {"/exit", "exit", "quit", "chiqish"}
USER_AGENT = "PythonSmartAI/2.0 (https://localhost)"

SYSTEM_INSTRUCTION = (
    "Siz foydalanuvchining barcha foydali savollariga aniq, muloyim va tushunarli "
    "javob beradigan aqlli AI yordamchisiz. O'zbek va ingliz tillarida erkin "
    "muloqot qiling. Uyatsiz, haqoratli yoki zararli so'zlarga ruxsat bermang."
)

BLOCKED_EXACT_WORDS = {
    "am",
    "sik",
    "xuy",
    "xxx",
    "sex",
}

BLOCKED_ROOTS = (
    "jalab",
    "fohisha",
    "sikish",
    "siktir",
    "qotoq",
    "dalbayob",
    "dolboeb",
    "pidar",
    "blya",
    "suka",
    "fuck",
    "shit",
    "bitch",
    "porn",
    "nude",
)

UZBEK_SUFFIXES = (
    "larimizning",
    "larimizga",
    "larimizda",
    "larimizdan",
    "laringiz",
    "larining",
    "laridan",
    "lariga",
    "larida",
    "larini",
    "lardan",
    "larga",
    "larda",
    "larni",
    "ning",
    "miz",
    "ing",
    "dan",
    "ga",
    "da",
    "ni",
    "lar",
    "mi",
    "chi",
    "lik",
)

STOPWORDS = {
    "va",
    "yoki",
    "bu",
    "u",
    "shu",
    "men",
    "sen",
    "siz",
    "biz",
    "nima",
    "kim",
    "qayer",
    "qayerda",
    "qachon",
    "qanday",
    "qaysi",
    "haqida",
    "uchun",
    "bilan",
    "ham",
    "bo'lsa",
    "bor",
    "yo'q",
    "qilish",
    "mumkin",
    "ayt",
    "tushuntir",
    "ber",
    "menga",
    "the",
    "is",
    "are",
    "who",
    "what",
    "where",
    "when",
    "how",
    "about",
}

FOLLOWUP_KEYWORDS = {
    "batafsil",
    "batafsilroq",
    "ko'proq",
    "koproq",
    "davom et",
    "davomi",
    "yana ayt",
    "more",
    "details",
}

CONVERSATIONAL_INTENTS: list[dict] = [
    {
        "triggers": ("salom", "assalomu alaykum", "assalom", "salam", "salomlar"),
        "uz": [
            "Va alaykum assalom! Qanday yordam bera olaman?",
            "Salom! Xush kelibsiz. Bugun qanday savolingiz bor?",
            "Salom! Tayyorman, istalgan savolingizni yozishingiz mumkin.",
        ],
        "en": ["Hello! How can I help you today?"],
    },
    {
        "triggers": ("hello", "hi", "hey", "good morning", "good evening", "good afternoon"),
        "uz": ["Salom! Qanday yordam beray?"],
        "en": [
            "Hello! Great to see you. What would you like to ask?",
            "Hi there! How can I assist you today?",
        ],
    },
    {
        "triggers": ("xayrli tong", "xayrli kun", "xayrli kech"),
        "uz": ["Sizga ham xayrli va barakali bo'lsin! Qanday yordam bera olaman?"],
        "en": ["Wishing you a wonderful day! How can I help?"],
    },
    {
        "triggers": (
            "qalaysan",
            "qalaysiz",
            "yaxshimisiz",
            "yaxshimisan",
            "ishlar qalay",
            "ahvollar qalay",
            "nima gap",
            "nima gaplar",
            "tuzukmisiz",
        ),
        "uz": [
            "Rahmat, hammasi a'lo! O'zingiz qalaysiz? Qanday yordam kerak?",
            "Juda yaxshi, rahmat! Savollaringizga javob berishga tayyorman.",
        ],
        "en": ["I'm doing great, thank you! How can I help?"],
    },
    {
        "triggers": ("how are you", "how is it going", "what's up", "whats up"),
        "uz": ["Yaxshiman, rahmat! Sizga qanday yordam beray?"],
        "en": [
            "I'm doing great, thanks for asking! What are we working on today?",
            "All good here! Feel free to ask me anything.",
        ],
    },
    {
        "triggers": (
            "ajoyib",
            "zo'r",
            "zor",
            "gap yo'q",
            "barakalla",
            "super",
            "klass",
            "uda",
            "juda yaxshi",
            "zur",
            "ofarin",
            "malades",
        ),
        "uz": [
            "Xursandman! Yana qanday savol yoki mavzu bo'yicha yordam beray?",
            "Rahmat! Yana davom etamizmi?",
            "Yoqganidan xursandman! Yana nima haqida gaplashamiz?",
        ],
        "en": ["Glad to hear that! What would you like to explore next?"],
    },
    {
        "triggers": ("awesome", "great", "amazing", "cool", "nice", "wow", "perfect", "brilliant"),
        "uz": ["Ajoyib! Yana qanday savolingiz bor?"],
        "en": [
            "Awesome! Let me know if you'd like to ask anything else.",
            "Glad you liked it! What's next?",
        ],
    },
    {
        "triggers": ("yaxshi", "xo'p", "xop", "mayli", "tushundim", "tushunarli", "ok", "okay", "got it"),
        "uz": [
            "Yaxshi! Yana savolingiz bo'lsa bemalol yozing.",
            "Tushunarli. Keyingi savolingizni kutaman!",
        ],
        "en": ["Got it! Feel free to ask your next question whenever you're ready."],
    },
    {
        "triggers": ("rahmat", "tashakkur", "kattakon rahmat", "raxmat"),
        "uz": [
            "Arzimaydi! Har doim yordam berishga tayyorman.",
            "Sog' bo'ling! Yana savollar bo'lsa bemalol murojaat qiling.",
        ],
        "en": ["You're very welcome!"],
    },
    {
        "triggers": ("thanks", "thank you", "thx"),
        "uz": ["Arzimaydi!"],
        "en": ["You're welcome! Happy to help anytime."],
    },
    {
        "triggers": ("xayr", "ko'rishguncha", "sog' bo'l", "bye", "goodbye", "see you"),
        "uz": ["Xayr, sog' bo'ling! Yana ko'rishguncha."],
        "en": ["Goodbye! Have a great day ahead."],
    },
    {
        "triggers": ("zerikdim", "charchadim", "xafaman", "kayfiyat yo'q", "bored", "tired", "sad"),
        "uz": [
            "Biros dam oling yoki qiziqarli biror mavzu haqida gaplashamiz! Xohlasangiz `hazil ayt` deb yozing.",
            "Tushunaman. Kichik tanaffus qiling, suv iching — keyin birga qiziqarli narsa o'rganamiz!",
        ],
        "en": [
            "Take a short breather! If you want a boost, ask me for a joke or a fun fact.",
        ],
    },
    {
        "triggers": ("hazil", "latifa", "kulgili", "joke", "funny"),
        "uz": [
            "Dasturchidan so'rashibdi: 'Nega tunda uxlamaysan?' — 'Xatolar kunduzi ham yetarli, kechasi tinchroq!'",
            "Kompyuter bilan muzlatgichning farqi nima? Muzlatgich qayta yuklangandan keyin ham ovqatni esdan chiqarmaydi.",
        ],
        "en": [
            "Why do programmers prefer dark mode? Because light attracts bugs!",
            "There are 10 types of people in the world: those who understand binary, and those who don't.",
        ],
    },
    {
        "triggers": ("motivatsiya", "maslahat", "ilhom", "motivate", "advice"),
        "uz": [
            "Har kuni atigi 30 daqiqa muntazam mashq qilish bir oyda katta natija beradi. Kichik qadamdan boshlang, to'xtamang!",
            "Xato qilishdan qo'rqmang — har bir xato keyingi muvaffaqiyatning eng yaxshi darsidir.",
        ],
        "en": [
            "Consistency beats intensity. Even 20 minutes of focused practice every day compounds fast!",
        ],
    },
    {
        "triggers": ("sen kimsan", "kim yaratdi", "nima qila olasan", "who are you", "what can you do"),
        "uz": [
            "Men Python'da yaratilgan aqlli AI yordamchiman. O'zbek va ingliz tillarida suhbatlashaman, "
            "matematik misollarni yechaman, Wikipedia va Google orqali ma'lumot topaman, "
            "suhbatlarni `/yangi` bilan saqlayman va `/o'rgat` orqali yangi bilim o'rganaman.",
        ],
        "en": [
            "I am a Python AI assistant supporting Uzbek and English chat, math solving, "
            "Wikipedia & Google search, multi-chat sessions, and custom memory learning.",
        ],
    },
]

DEFAULT_KNOWLEDGE: list[dict[str, str]] = [
    {
        "question": "python dasturlash tili pythonni o'rganish",
        "answer": (
            "Python — o'qilishi oson, kuchli va ko'p qirrali dasturlash tili. "
            "Veb-dasturlash (Django, FastAPI), sun'iy intellekt, Telegram botlar va ma'lumotlar tahlilida keng qo'llaniladi."
        ),
    },
    {
        "question": "sun'iy intellekt artificial intelligence ai",
        "answer": (
            "Sun'iy intellekt (AI) — kompyuter tizimlarining matn tushunish, o'rganish, "
            "qaror qabul qilish va muammolarni hal qilish qobiliyatidir."
        ),
    },
    {
        "question": "ingliz tili o'rganish english learning",
        "answer": (
            "Ingliz tilini tez o'rganish uchun har kuni 15-20 ta yangi so'zni kontekstda yodlang, "
            "qisqa videolar ko'ring va o'rgangan gaplaringizni ovoz chiqarib takrorlang."
        ),
    },
    {
        "question": "dasturlashni qanday boshlash kerak learn coding",
        "answer": (
            "Dasturlashni boshlash uchun Python tilini tanlash juda qulay: avval o'zgaruvchilar, "
            "shartlar (`if/else`), sikllar (`for/while`) va funksiyalarni o'rganing, so'ng kichik loyihalar qiling."
        ),
    },
]

BINARY_OPS = {
    ast.Add: operator.add,
    ast.Sub: operator.sub,
    ast.Mult: operator.mul,
    ast.Div: operator.truediv,
    ast.FloorDiv: operator.floordiv,
    ast.Mod: operator.mod,
    ast.Pow: operator.pow,
}
UNARY_OPS = {ast.UAdd: operator.pos, ast.USub: operator.neg}
SAFE_MATH_FUNCS = {
    "sqrt": math.sqrt,
    "sin": math.sin,
    "cos": math.cos,
    "tan": math.tan,
    "log": math.log,
    "log10": math.log10,
    "abs": abs,
    "round": round,
    "pow": pow,
    "factorial": math.factorial,
}
SAFE_MATH_CONSTS = {"pi": math.pi, "e": math.e}


def configure_console_encoding() -> None:
    """Windows terminalida UTF-8 matnlar to'g'ri chiqishi uchun sozlaydi."""
    for stream in (sys.stdin, sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            try:
                stream.reconfigure(encoding="utf-8")
            except OSError:
                pass


def load_env_file(env_path: Path) -> None:
    """Mavjud .env fayldan muhit o'zgaruvchilarini yuklaydi."""
    if not env_path.is_file():
        return
    for raw_line in env_path.read_text(encoding="utf-8", errors="ignore").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        key = key.strip()
        value = value.strip().strip('"').strip("'")
        if key and key not in os.environ:
            os.environ[key] = value


def is_english_text(text: str) -> bool:
    """Matn asosan ingliz tilida ekanini taxminiy aniqlaydi."""
    cleaned = re.sub(r"[!.,?]+", " ", text.lower())
    lower = f" {cleaned} "
    uz_markers = ("o'", "g'", "sh", "ch", "salom", "nima", "qalay", "rahmat", "yaxshi", "ajoyib")
    if any(m in lower for m in uz_markers):
        return False
    en_markers = (" hello ", " hi ", " hey ", " how ", " what ", " who ", " thanks ", " thank ", " awesome ", " great ", " why ", " bye ", " joke ", " advice ")
    return any(m in lower for m in en_markers)


def contains_inappropriate_language(text: str) -> bool:
    """Uyatsiz yoki haqoratli so'zlar bor-yo'qligini tekshiradi."""
    lower = f" {text.lower()} "
    if any(re.search(rf"\b{re.escape(word)}\b", lower) for word in BLOCKED_EXACT_WORDS):
        return True
    return any(re.search(rf"\b{re.escape(root)}", lower) for root in BLOCKED_ROOTS)


def normalize_token(word: str) -> str:
    """So'zni kichik harfga o'tkazib, oddiy o'zbekcha qo'shimchalarni qisqartiradi."""
    token = word.lower().replace("’", "'").replace("‘", "'").replace("`", "'")
    for suffix in UZBEK_SUFFIXES:
        if len(token) > len(suffix) + 2 and token.endswith(suffix):
            return token[: -len(suffix)]
    return token


def tokenize(text: str) -> list[str]:
    """Matnni ma'noli tokenlar ro'yxatiga ajratadi."""
    raw_words = re.findall(r"[a-zA-Z0-9а-яА-ЯёЁo'g'O'G''-]+", text.lower())
    tokens = []
    for raw in raw_words:
        norm = normalize_token(raw)
        if norm and norm not in STOPWORDS:
            tokens.append(norm)
    return tokens or [normalize_token(w) for w in raw_words if w]


def evaluate_ast_node(node: ast.AST) -> float:
    """Faqat ruxsat etilgan matematik AST tugunlarini xavfsiz hisoblaydi."""
    if isinstance(node, ast.Expression):
        return evaluate_ast_node(node.body)
    if isinstance(node, ast.Constant) and isinstance(node.value, (int, float)):
        return node.value
    if isinstance(node, ast.Name) and node.id in SAFE_MATH_CONSTS:
        return SAFE_MATH_CONSTS[node.id]
    if isinstance(node, ast.UnaryOp) and type(node.op) in UNARY_OPS:
        return UNARY_OPS[type(node.op)](evaluate_ast_node(node.operand))
    if isinstance(node, ast.BinOp) and type(node.op) in BINARY_OPS:
        left = evaluate_ast_node(node.left)
        right = evaluate_ast_node(node.right)
        if isinstance(node.op, ast.Pow) and abs(right) > 1000:
            raise ValueError("Daraja juda katta")
        return BINARY_OPS[type(node.op)](left, right)
    if isinstance(node, ast.Call) and isinstance(node.func, ast.Name):
        if node.func.id in SAFE_MATH_FUNCS and not node.keywords:
            args = [evaluate_ast_node(arg) for arg in node.args]
            return SAFE_MATH_FUNCS[node.func.id](*args)
    raise ValueError("Ruxsat etilmagan ifoda")


def format_number(value: float) -> str:
    """Sonni chiroyli ko'rinishga keltiradi."""
    if isinstance(value, float) and value.is_integer():
        return str(int(value))
    if isinstance(value, float):
        return str(round(value, 8))
    return str(value)


def try_solve_math(text: str) -> str | None:
    """Matematik misollar va foiz masalalarini xavfsiz hisoblaydi."""
    lower = text.lower().strip()
    pct_uz = re.search(r"(\d+(?:\.\d+)?)\s*(?:ning|dan)?\s*(\d+(?:\.\d+)?)\s*(?:%|foiz)", lower)
    if pct_uz:
        return f"Natija: {format_number(float(pct_uz.group(1)) * float(pct_uz.group(2)) / 100)}"

    pct_en = re.search(r"(\d+(?:\.\d+)?)\s*%\s*(?:of)\s*(\d+(?:\.\d+)?)", lower)
    if pct_en:
        return f"Natija: {format_number(float(pct_en.group(1)) * float(pct_en.group(2)) / 100)}"

    cleaned = text.strip().replace("^", "**").replace("×", "*").replace("÷", "/")
    cleaned = re.sub(r"[?=]+$", "", cleaned).strip()
    if not re.search(r"[\d]", cleaned):
        return None
    if not re.search(r"[+\-*/%()]|\b(sqrt|sin|cos|tan|log|log10|factorial|pow)\b", cleaned):
        return None

    candidate = re.sub(r"[^0-9a-zA-Z+\-*/%().,\s]", "", cleaned).strip()
    if not candidate:
        return None
    try:
        result = evaluate_ast_node(ast.parse(candidate, mode="eval"))
    except (SyntaxError, ValueError, ZeroDivisionError, OverflowError, TypeError):
        return None
    return f"Natija: {format_number(result)}"


def match_conversational_intent(text: str) -> str | None:
    """Salomlashish va kundalik suhbat gaplarini aniq ajratib javob qaytaradi."""
    cleaned = re.sub(r"[!.,?]+", " ", text.lower().replace("’", "'").replace("‘", "'")).strip()
    cleaned = re.sub(r"\s+", " ", cleaned)
    words = cleaned.split()
    if len(words) > 6:
        return None

    info_words = {"nima", "kim", "qayer", "qayerda", "qachon", "haqida", "what", "who", "where", "when"}
    allowed_info_phrases = ("nima gap", "sen kimsan", "kim yaratdi", "who are you", "what can you do", "whats up")
    if any(w in info_words for w in words) and not any(p in cleaned for p in allowed_info_phrases):
        return None

    use_en = is_english_text(text)
    for intent in CONVERSATIONAL_INTENTS:
        for trigger in intent["triggers"]:
            if re.search(rf"(?:^|\b){re.escape(trigger)}(?:\b|$)", cleaned):
                options = intent["en"] if use_en and intent["en"] else intent["uz"]
                return random.choice(options)
    return None


def should_search_wikipedia(question: str) -> bool:
    """Faqat haqiqiy bilim/fakt savollarida Wikipedia qidiruviga ruxsat beradi."""
    cleaned = question.strip()
    if "?" in cleaned:
        return True
    info_markers = (
        "nima",
        "kim",
        "qayer",
        "qachon",
        "qanday",
        "qaysi",
        "haqida",
        "tarixi",
        "poytaxti",
        "what",
        "who",
        "where",
        "when",
        "define",
        "explain",
    )
    lower = cleaned.lower()
    if any(re.search(rf"\b{m}\b", lower) for m in info_markers):
        return True
    return len(tokenize(cleaned)) >= 2


def extract_search_query(question: str) -> str:
    """Savol gapidan qidiruv uchun asosiy mavzu so'zlarini ajratib oladi."""
    cleaned = question.strip().replace("?", "").replace("!", "")
    cleaned = re.sub(
        r"\b(nima|kim|qayerda|qachon|qanday|qaysi|haqida|menga|aytib ber|tushuntir|necha|nechanchi|degani|what|who|is|are|about)\b",
        " ",
        cleaned,
        flags=re.IGNORECASE,
    )
    return re.sub(r"\s+", " ", cleaned).strip() or question.strip()


def fetch_wikipedia_summary(query: str, lang: str, sentences: int = 4) -> tuple[str, str] | None:
    """Wikipedia API dan kalitsiz qisqa va aniq ma'lumot oladi."""
    params = urllib.parse.urlencode(
        {
            "action": "query",
            "format": "json",
            "generator": "search",
            "gsrsearch": query,
            "gsrlimit": 3,
            "prop": "extracts",
            "exintro": 1,
            "explaintext": 1,
            "exsentences": sentences,
        }
    )
    url = f"https://{lang}.wikipedia.org/w/api.php?{params}"
    request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    try:
        with urllib.request.urlopen(request, timeout=8) as response:
            data = json.loads(response.read().decode("utf-8"))
    except (urllib.error.URLError, urllib.error.HTTPError, TimeoutError, ValueError):
        return None

    pages = (data.get("query") or {}).get("pages") or {}
    for page in sorted(pages.values(), key=lambda p: p.get("index", 999)):
        title = (page.get("title") or "").strip()
        extract = (page.get("extract") or "").strip()
        if extract and "may refer to:" not in extract.lower():
            return title, extract
    return None


def search_wikipedia(query: str, sentences: int = 4) -> tuple[str, str, str] | None:
    """Avval o'zbekcha, topilmasa inglizcha Wikipedia dan qidiradi."""
    for lang in ("uz", "en"):
        result = fetch_wikipedia_summary(query, lang=lang, sentences=sentences)
        if result:
            return result[0], result[1], f"{lang}.wikipedia.org"
    return None


def google_search_url(query: str) -> str:
    """Google qidiruv havolasini yaratadi."""
    return f"https://www.google.com/search?q={urllib.parse.quote_plus(query)}"


class ExternalLLMClient:
    """Muhitda kalit yoki Ollama mavjud bo'lsa, tashqi AI API ga avtomatik ulanadi."""

    def __init__(self) -> None:
        self.provider, self.endpoint, self.api_key, self.model = self._detect_backend()

    def _detect_backend(self) -> tuple[str, str, str, str]:
        gemini_key = (os.getenv("GEMINI_API_KEY") or os.getenv("GOOGLE_API_KEY") or "").strip()
        if gemini_key:
            model = os.getenv("GEMINI_MODEL", "gemini-2.5-flash").strip() or "gemini-2.5-flash"
            url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
            return "Gemini API", url, gemini_key, model

        openai_key = (os.getenv("OPENAI_API_KEY") or "").strip()
        if openai_key:
            model = os.getenv("OPENAI_MODEL", "gpt-4o-mini").strip() or "gpt-4o-mini"
            return "ChatGPT (OpenAI)", "https://api.openai.com/v1/chat/completions", openai_key, model

        groq_key = (os.getenv("GROQ_API_KEY") or "").strip()
        if groq_key:
            model = os.getenv("GROQ_MODEL", "llama-3.3-70b-versatile").strip() or "llama-3.3-70b-versatile"
            return "Groq API", "https://api.groq.com/openai/v1/chat/completions", groq_key, model

        openrouter_key = (os.getenv("OPENROUTER_API_KEY") or "").strip()
        if openrouter_key:
            model = os.getenv("OPENROUTER_MODEL", "google/gemini-2.5-flash").strip() or "google/gemini-2.5-flash"
            return "OpenRouter API", "https://openrouter.ai/api/v1/chat/completions", openrouter_key, model

        ollama_model = self._detect_ollama_model()
        if ollama_model:
            return "Ollama (Mahalliy LLM)", "http://localhost:11434/api/chat", "", ollama_model

        return "", "", "", ""

    def _detect_ollama_model(self) -> str:
        try:
            with urllib.request.urlopen("http://localhost:11434/api/tags", timeout=0.4) as resp:
                data = json.loads(resp.read().decode("utf-8"))
                models = data.get("models") or []
                if models and isinstance(models[0], dict):
                    return str(models[0].get("name") or "")
        except Exception:
            return ""
        return ""

    @property
    def is_available(self) -> bool:
        return bool(self.provider)

    def ask(self, messages: list[dict], question: str) -> str | None:
        """Faol tashqi yoki mahalliy LLM API ga so'rov yuboradi."""
        if not self.is_available:
            return None
        recent = messages[-12:]
        try:
            if self.provider == "Gemini API":
                return self._ask_gemini(recent, question)
            if self.provider.startswith("Ollama"):
                return self._ask_ollama(recent, question)
            return self._ask_openai_compatible(recent, question)
        except Exception:
            return None

    def _ask_gemini(self, recent: list[dict], question: str) -> str | None:
        contents = [
            {
                "role": "model" if m.get("role") == "ai" else "user",
                "parts": [{"text": m.get("text", "")}],
            }
            for m in recent
            if m.get("text")
        ]
        contents.append({"role": "user", "parts": [{"text": question}]})
        payload = {
            "system_instruction": {"parts": [{"text": SYSTEM_INSTRUCTION}]},
            "contents": contents,
        }
        req = urllib.request.Request(
            self.endpoint,
            data=json.dumps(payload).encode("utf-8"),
            headers={"Content-Type": "application/json", "x-goog-api-key": self.api_key},
            method="POST",
        )
        with urllib.request.urlopen(req, timeout=30) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        parts = ((data.get("candidates") or [{}])[0].get("content") or {}).get("parts") or []
        text = "".join(p.get("text", "") for p in parts if isinstance(p, dict)).strip()
        return text or None

    def _ask_openai_compatible(self, recent: list[dict], question: str) -> str | None:
        chat_messages = [{"role": "system", "content": SYSTEM_INSTRUCTION}]
        for m in recent:
            if m.get("text"):
                role = "assistant" if m.get("role") == "ai" else "user"
                chat_messages.append({"role": role, "content": m["text"]})
        chat_messages.append({"role": "user", "content": question})

        payload = {"model": self.model, "messages": chat_messages}
        req = urllib.request.Request(
            self.endpoint,
            data=json.dumps(payload).encode("utf-8"),
            headers={
                "Content-Type": "application/json",
                "Authorization": f"Bearer {self.api_key}",
            },
            method="POST",
        )
        with urllib.request.urlopen(req, timeout=30) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        msg = ((data.get("choices") or [{}])[0].get("message") or {}).get("content", "")
        return msg.strip() or None

    def _ask_ollama(self, recent: list[dict], question: str) -> str | None:
        chat_messages = [{"role": "system", "content": SYSTEM_INSTRUCTION}]
        for m in recent:
            if m.get("text"):
                role = "assistant" if m.get("role") == "ai" else "user"
                chat_messages.append({"role": role, "content": m["text"]})
        chat_messages.append({"role": "user", "content": question})

        payload = {"model": self.model, "messages": chat_messages, "stream": False}
        req = urllib.request.Request(
            self.endpoint,
            data=json.dumps(payload).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urllib.request.urlopen(req, timeout=45) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        return (data.get("message") or {}).get("content", "").strip() or None


class SmartPythonAI:
    """Ko'p suhbatli, O'zbek/Ingliz suhbatli, Wikipedia va AI API qo'llab-quvvatlovchi AI."""

    def __init__(self, memory_path: Path) -> None:
        self.memory_path = memory_path
        self.user_name: str | None = None
        self.knowledge: list[dict[str, str]] = list(DEFAULT_KNOWLEDGE)
        self.sessions: list[dict] = []
        self.current_session_id: int = 1
        self.llm = ExternalLLMClient()
        self.lock = threading.Lock()
        self.load_memory()
        if not self.sessions:
            self.start_new_session()

    def mode_label(self) -> str:
        if self.llm.is_available:
            return f"{self.llm.provider} ({self.llm.model})"
        return "Ichki Python AI (O'zbek/Ingliz + Matematika + Wikipedia)"

    def load_memory(self) -> None:
        """Saqlangan bilimlar va suhbatlar tarixini JSON fayldan yuklaydi."""
        if not self.memory_path.is_file():
            return
        try:
            data = json.loads(self.memory_path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return
        if not isinstance(data, dict):
            return

        name = data.get("user_name")
        if isinstance(name, str) and name.strip():
            self.user_name = name.strip()

        for item in data.get("knowledge") or []:
            if isinstance(item, dict) and isinstance(item.get("question"), str) and isinstance(item.get("answer"), str):
                self.knowledge.append(item)

        sessions = data.get("sessions")
        if isinstance(sessions, list):
            self.sessions = [s for s in sessions if isinstance(s, dict)]
        saved_id = data.get("current_session_id")
        if isinstance(saved_id, int) and any(s.get("id") == saved_id for s in self.sessions):
            self.current_session_id = saved_id
        elif self.sessions:
            self.current_session_id = self.sessions[-1].get("id", 1)

    def save_memory(self) -> None:
        """Bilimlar va suhbatlarni JSON faylga saqlaydi."""
        payload = {
            "user_name": self.user_name,
            "knowledge": self.knowledge[len(DEFAULT_KNOWLEDGE) :],
            "current_session_id": self.current_session_id,
            "sessions": self.sessions,
        }
        self.memory_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")

    def current_session(self) -> dict:
        for session in self.sessions:
            if session.get("id") == self.current_session_id:
                return session
        return self.start_new_session()

    def start_new_session(self) -> dict:
        next_id = max((s.get("id", 0) for s in self.sessions), default=0) + 1
        session = {
            "id": next_id,
            "title": f"Suhbat #{next_id}",
            "created_at": datetime.now().strftime("%Y-%m-%d %H:%M"),
            "last_topic": "",
            "messages": [],
        }
        self.sessions.append(session)
        self.current_session_id = next_id
        self.save_memory()
        return session

    def switch_session(self, session_id: int) -> dict | None:
        for session in self.sessions:
            if session.get("id") == session_id:
                self.current_session_id = session_id
                self.save_memory()
                return session
        return None

    def record_turn(self, question: str, answer: str, topic: str = "") -> None:
        session = self.current_session()
        messages = session.setdefault("messages", [])
        if not messages:
            short_title = question.strip()[:42]
            session["title"] = short_title + ("..." if len(question.strip()) > 42 else "")
        messages.append({"role": "user", "text": question})
        messages.append({"role": "ai", "text": answer})
        if topic:
            session["last_topic"] = topic
        self.save_memory()

    def teach(self, question: str, answer: str) -> None:
        self.knowledge.append({"question": question.strip(), "answer": answer.strip()})
        self.save_memory()

    def _compute_idf(self) -> dict[str, float]:
        doc_count = len(self.knowledge)
        df: dict[str, int] = {}
        for item in self.knowledge:
            for token in set(tokenize(item["question"])):
                df[token] = df.get(token, 0) + 1
        return {token: math.log((doc_count + 1) / (count + 1)) + 1.0 for token, count in df.items()}

    def _similarity_score(self, q_tokens: list[str], d_tokens: list[str], idf: dict[str, float]) -> float:
        if not q_tokens or not d_tokens:
            return 0.0
        q_w: dict[str, float] = {}
        d_w: dict[str, float] = {}
        for t in q_tokens:
            q_w[t] = q_w.get(t, 0.0) + idf.get(t, 1.5)
        for t in d_tokens:
            d_w[t] = d_w.get(t, 0.0) + idf.get(t, 1.5)
        dot = sum(q_w[t] * d_w.get(t, 0.0) for t in q_w)
        denom = math.sqrt(sum(v * v for v in q_w.values())) * math.sqrt(sum(v * v for v in d_w.values()))
        return (dot / denom) if denom else 0.0

    def _handle_special_intents(self, text: str) -> str | None:
        lower = text.lower().strip()
        if "ismim nima" in lower or "kimman" in lower or "what is my name" in lower:
            if self.user_name:
                return f"Sizning ismingiz {self.user_name}."
            return "Hali ismingizni bilmayman. 'Mening ismim ...' deb tanishing."

        name_match = re.search(
            r"(?:mening\s+ismim|ismim|my name is)\s+([a-zA-Zа-яА-ЯёЁo'g'O'G''-]+)",
            lower,
        )
        if name_match:
            candidate = name_match.group(1).capitalize()
            if candidate.lower() not in {"nima", "kim", "qalay", "what"}:
                self.user_name = candidate
                self.save_memory()
                return f"Tanishganimdan xursandman, {self.user_name}!"

        if any(p in lower for p in ("soat necha", "vaqt necha", "hozir soat", "what time")):
            return f"Hozirgi vaqt: {datetime.now().strftime('%H:%M:%S')}"

        if any(p in lower for p in ("bugun nechanchi", "qaysi kun", "bugungi sana", "what date", "today's date")):
            return f"Bugungi sana: {datetime.now().strftime('%Y-%m-%d')}"
        return None

    def _search_local_knowledge(self, question: str) -> tuple[str, float]:
        q_tokens = tokenize(question)
        idf = self._compute_idf()
        best_score, best_answer = 0.0, ""
        for item in self.knowledge:
            score = self._similarity_score(q_tokens, tokenize(item["question"]), idf)
            if score > best_score:
                best_score, best_answer = score, item["answer"]
        return best_answer, best_score

    def answer(self, question: str) -> tuple[str, bool]:
        """Savolga javob beradi; uyatsiz gaplarni rad etadi va suhbatni buzmaydi."""
        with self.lock:
            if contains_inappropriate_language(question):
                msg = (
                    "Please keep our conversation respectful."
                    if is_english_text(question)
                    else "Iltimos, odobli va hurmatli tilda muloqot qiling. Uyatsiz so'zlarsiz savol bering."
                )
                return msg, True

            session = self.current_session()
            lower = question.lower().strip()

            conv_reply = match_conversational_intent(question)
            if conv_reply:
                self.record_turn(question, conv_reply)
                return conv_reply, True

            math_result = try_solve_math(question)
            if math_result:
                self.record_turn(question, math_result)
                return math_result, True

            special = self._handle_special_intents(question)
            if special:
                self.record_turn(question, special)
                return special, True

            if self.llm.is_available:
                llm_reply = self.llm.ask(session.get("messages", []), question)
                if llm_reply:
                    self.record_turn(question, llm_reply, topic=extract_search_query(question))
                    return llm_reply, True

            if any(kw in lower for kw in FOLLOWUP_KEYWORDS) and session.get("last_topic"):
                wiki = search_wikipedia(session["last_topic"], sentences=8)
                if wiki:
                    reply = f"{wiki[0]} ({wiki[2]}):\n{wiki[1]}"
                    self.record_turn(question, reply, topic=wiki[0])
                    return reply, True

            local_answer, local_score = self._search_local_knowledge(question)
            if local_score >= 0.40:
                self.record_turn(question, local_answer, topic=extract_search_query(question))
                return local_answer, True

            if should_search_wikipedia(question):
                wiki = search_wikipedia(extract_search_query(question), sentences=4)
                if wiki:
                    reply = f"{wiki[0]} ({wiki[2]}):\n{wiki[1]}"
                    self.record_turn(question, reply, topic=wiki[0])
                    return reply, True

            if local_score >= 0.25:
                self.record_turn(question, local_answer)
                return local_answer, True

            return (
                "Bu mavzu bo'yicha aniq javob topilmadi. Menga o'rgatishingiz yoki "
                "`/google " + question + "` orqali Google'da ochishingiz mumkin.",
                False,
            )


WEB_HTML = """<!DOCTYPE html>
<html lang="uz">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Python AI Chat</title>
<style>
  * { box-sizing: border-box; font-family: system-ui, -apple-system, sans-serif; }
  body { margin: 0; background: #0f172a; color: #e2e8f0; display: flex; height: 100vh; }
  aside { width: 260px; background: #1e293b; padding: 16px; display: flex; flex-direction: column; gap: 10px; border-right: 1px solid #334155; }
  main { flex: 1; display: flex; flex-direction: column; position: relative; }
  button { cursor: pointer; border: none; border-radius: 8px; padding: 10px 14px; font-weight: 600; }
  .btn-primary { background: #2563eb; color: #fff; }
  .btn-secondary { background: #334155; color: #e2e8f0; text-decoration: none; text-align: center; display: block; padding: 9px; border-radius: 8px; font-size: 14px; }
  .sessions { flex: 1; overflow-y: auto; display: flex; flex-direction: column; gap: 6px; }
  .session-item { text-align: left; background: transparent; color: #cbd5e1; padding: 8px 10px; font-weight: 400; }
  .session-item.active { background: #334155; color: #fff; font-weight: 600; }
  header { padding: 12px 20px; border-bottom: 1px solid #334155; font-size: 14px; color: #94a3b8; display: flex; justify-content: space-between; }
  #chat { flex: 1; overflow-y: auto; padding: 20px; display: flex; flex-direction: column; gap: 12px; }
  .msg { max-width: 78%; padding: 12px 16px; border-radius: 12px; white-space: pre-wrap; line-height: 1.5; }
  .msg.user { align-self: flex-end; background: #2563eb; color: #fff; }
  .msg.ai { align-self: flex-start; background: #1e293b; border: 1px solid #334155; }
  .google-link { display: inline-block; margin-top: 8px; font-size: 12px; color: #60a5fa; text-decoration: none; }
  form { display: flex; gap: 10px; padding: 16px 20px; border-top: 1px solid #334155; background: #0f172a; }
  input { flex: 1; padding: 12px 14px; border-radius: 8px; border: 1px solid #334155; background: #1e293b; color: #fff; font-size: 15px; }
  #welcome { position: absolute; inset: 0; background: rgba(15,23,42,0.97); display: flex; flex-direction: column; align-items: center; justify-content: center; gap: 16px; z-index: 10; text-align: center; padding: 24px; }
  #welcome.hidden { display: none; }
</style>
</head>
<body>
  <aside>
    <button class="btn-primary" onclick="newChat()">+ Yangi suhbat</button>
    <a class="btn-secondary" href="https://www.google.com" target="_blank">Google'ni ochish</a>
    <div class="sessions" id="sessions"></div>
  </aside>
  <main>
    <div id="welcome">
      <h1>Python AI Yordamchi</h1>
      <p>O'zbek va ingliz tillarida savollaringizga javob beradi.</p>
      <div style="display:flex; gap:12px;">
        <button class="btn-primary" onclick="startApp(false)">Boshlash</button>
        <button class="btn-secondary" onclick="startApp(true)">Boshlash + Google</button>
      </div>
    </div>
    <header><span id="title">Suhbat</span><span id="mode"></span></header>
    <div id="chat"></div>
    <form onsubmit="sendMsg(event)">
      <input id="input" placeholder="Savolingizni yozing (O'zbek / English)..." autocomplete="off">
      <button class="btn-primary" type="submit">Yuborish</button>
    </form>
  </main>
<script>
function startApp(openGoogle) {
  document.getElementById('welcome').classList.add('hidden');
  if (openGoogle) window.open('https://www.google.com', '_blank');
  document.getElementById('input').focus();
}
async function loadState() {
  const res = await fetch('/api/state');
  const data = await res.json();
  document.getElementById('mode').textContent = data.mode;
  const sDiv = document.getElementById('sessions');
  sDiv.innerHTML = '';
  data.sessions.forEach(s => {
    const b = document.createElement('button');
    b.className = 'session-item' + (s.id === data.current_id ? ' active' : '');
    b.textContent = s.title;
    b.onclick = () => switchChat(s.id);
    sDiv.appendChild(b);
  });
  const current = data.sessions.find(s => s.id === data.current_id) || {title:'', messages:[]};
  document.getElementById('title').textContent = current.title;
  const chat = document.getElementById('chat');
  chat.innerHTML = '';
  let lastUserText = '';
  current.messages.forEach(m => {
    if (m.role === 'user') lastUserText = m.text;
    const div = document.createElement('div');
    div.className = 'msg ' + m.role;
    div.textContent = m.text;
    if (m.role === 'ai' && lastUserText) {
      const a = document.createElement('a');
      a.className = 'google-link';
      a.href = 'https://www.google.com/search?q=' + encodeURIComponent(lastUserText);
      a.target = '_blank';
      a.textContent = "Google'da ko'rish ↗";
      div.appendChild(document.createElement('br'));
      div.appendChild(a);
    }
    chat.appendChild(div);
  });
  chat.scrollTop = chat.scrollHeight;
}
async function sendMsg(e) {
  e.preventDefault();
  const inp = document.getElementById('input');
  const text = inp.value.trim();
  if (!text) return;
  inp.value = '';
  await fetch('/api/chat', {method:'POST', headers:{'Content-Type':'application/json'}, body:JSON.stringify({question:text})});
  await loadState();
}
async function newChat() { await fetch('/api/new', {method:'POST'}); await loadState(); }
async function switchChat(id) {
  await fetch('/api/switch', {method:'POST', headers:{'Content-Type':'application/json'}, body:JSON.stringify({id})});
  await loadState();
}
loadState();
</script>
</body>
</html>
"""


def run_web_server(ai: SmartPythonAI, port: int = 8765) -> None:
    """Brauzerda 'Boshlash' tugmali ChatGPT-uslubidagi veb-interfeysni ishga tushiradi."""

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, format: str, *args) -> None:
            return

        def _send_json(self, payload: dict, status: int = 200) -> None:
            body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def _read_json(self) -> dict:
            length = int(self.headers.get("Content-Length", "0"))
            raw = self.rfile.read(length).decode("utf-8") if length else "{}"
            return json.loads(raw)

        def do_GET(self) -> None:
            if self.path == "/":
                body = WEB_HTML.encode("utf-8")
                self.send_response(200)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)
                return
            if self.path == "/api/state":
                with ai.lock:
                    self._send_json(
                        {
                            "mode": ai.mode_label(),
                            "current_id": ai.current_session_id,
                            "sessions": ai.sessions,
                        }
                    )
                return
            self._send_json({"error": "Not found"}, status=404)

        def do_POST(self) -> None:
            if self.path == "/api/chat":
                data = self._read_json()
                reply, _ = ai.answer(str(data.get("question", "")).strip())
                self._send_json({"reply": reply})
                return
            if self.path == "/api/new":
                with ai.lock:
                    session = ai.start_new_session()
                self._send_json({"session": session})
                return
            if self.path == "/api/switch":
                data = self._read_json()
                with ai.lock:
                    ai.switch_session(int(data.get("id", 0)))
                self._send_json({"ok": True})
                return
            self._send_json({"error": "Not found"}, status=404)

    server = ThreadingHTTPServer(("127.0.0.1", port), Handler)
    url = f"http://127.0.0.1:{port}"
    print(f"Veb-interfeys ishga tushdi: {url}")
    print("To'xtatish uchun Ctrl+C bosing.")
    webbrowser.open(url)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nVeb-server to'xtatildi.")
        server.server_close()


def print_help() -> None:
    print(
        "\nBuyruqlar:\n"
        "  /yangi                   Yangi suhbat boshlash\n"
        "  /suhbatlar               Barcha suhbatlar ro'yxati\n"
        "  /och <raqam>             Oldingi suhbatni ochish\n"
        "  /tarix                   Joriy suhbat tarixi\n"
        "  /veb                     Brauzerda veb-interfeysni ochish\n"
        "  /google <savol>          Google'da qidiruvni ochish\n"
        "  /o'rgat savol => javob   Yangi bilim o'rgatish\n"
        "  /bilimlar                Bilimlar sonini ko'rish\n"
        "  /yordam                  Buyruqlar ro'yxati\n"
        "  /exit                    Chiqish\n"
    )


def handle_command(ai: SmartPythonAI, user_input: str) -> str:
    lowered = user_input.lower()
    if lowered in EXIT_COMMANDS:
        print("Xayr!")
        return "exit"
    if lowered == "/yordam":
        print_help()
        return "handled"
    if lowered == "/yangi":
        session = ai.start_new_session()
        print(f"\nYangi suhbat ochildi: [{session['id']}] {session['title']}\n")
        return "handled"
    if lowered == "/suhbatlar":
        print("\nSuhbatlar:")
        for s in ai.sessions:
            mark = "*" if s.get("id") == ai.current_session_id else " "
            print(f"  {mark} [{s.get('id')}] {s.get('title')} ({len(s.get('messages', [])) // 2} ta savol)")
        print()
        return "handled"
    if lowered == "/och" or lowered.startswith("/och "):
        arg = user_input[4:].strip()
        if arg.isdigit() and ai.switch_session(int(arg)):
            s = ai.current_session()
            print(f"\nSuhbat ochildi: [{s['id']}] {s['title']}\n")
        else:
            print("\nBunday suhbat ID topilmadi.\n")
        return "handled"
    if lowered == "/tarix":
        s = ai.current_session()
        print(f"\n--- {s.get('title')} ---")
        for m in s.get("messages", []):
            print(f"{'Siz' if m.get('role') == 'user' else 'AI'}: {m.get('text')}")
        print()
        return "handled"
    if lowered == "/veb":
        run_web_server(ai)
        return "handled"
    if lowered == "/google" or lowered.startswith("/google "):
        q = user_input[7:].strip()
        url = google_search_url(q) if q else "https://www.google.com"
        webbrowser.open(url)
        print(f"\nBrauzerda ochildi: {url}\n")
        return "handled"
    if lowered == "/bilimlar":
        print(f"\nHozir menda {len(ai.knowledge)} ta bilim bor.\n")
        return "handled"
    if lowered.startswith(("/o'rgat", "/orgat")):
        body = user_input.split(maxsplit=1)[1] if " " in user_input else ""
        if "=>" not in body:
            print("Format: /o'rgat savol => javob\n")
            return "handled"
        q, a = body.split("=>", 1)
        if q.strip() and a.strip():
            ai.teach(q, a)
            print("Rahmat! Yangi bilim xotiraga saqlandi.\n")
        return "handled"
    return "none"


def run_chat(ai: SmartPythonAI) -> None:
    session = ai.current_session()
    print(f"Python AI ishga tushdi — Rejim: {ai.mode_label()}")
    print(f"Faol suhbat: [{session['id']}] {session['title']}")
    print("Buyruqlar: `/yangi`, `/suhbatlar`, `/veb`, `/google <savol>`, `/yordam`\n")

    while True:
        try:
            user_input = input("Siz: ").strip()
        except (EOFError, KeyboardInterrupt):
            print("\nXayr!")
            break
        if not user_input:
            continue

        status = handle_command(ai, user_input)
        if status == "exit":
            break
        if status == "handled":
            continue

        reply, found = ai.answer(user_input)
        print(f"\nAI: {reply}\n")
        if not found:
            try:
                teach_reply = input("To'g'ri javobni yozsangiz eslab qolaman (Enter — o'tkazish): ").strip()
            except (EOFError, KeyboardInterrupt):
                print()
                continue
            if teach_reply:
                ai.teach(user_input, teach_reply)
                ai.record_turn(user_input, teach_reply)
                print("Saqlandi! Endi buni eslab qoldim.\n")


def main() -> None:
    configure_console_encoding()
    load_env_file(ENV_FILE)
    ai = SmartPythonAI(MEMORY_FILE)

    if "--web" in sys.argv:
        run_web_server(ai)
        return
    if len(sys.argv) > 1:
        reply, _ = ai.answer(" ".join(sys.argv[1:]).strip())
        print(reply)
        return
    run_chat(ai)


if __name__ == "__main__":
    main()
