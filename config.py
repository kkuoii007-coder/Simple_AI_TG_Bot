"""Конфигурация проекта: токены и настройки бота/OpenRouter."""
import os
from dotenv import load_dotenv

load_dotenv()

# --- Токены ---
OPENROUTER_API_KEY = os.getenv("Openrouter_API_KEY")
BOT_TOKEN = os.getenv("BOT_TOKEN")

# --- Прокси (опционально). Нужно, если api.telegram.org недоступен напрямую.
# Поддерживаются: http://host:port, socks5://host:port, socks5://user:pass@host:port
PROXY_URL = os.getenv("PROXY_URL", "").strip() or None

# --- Настройки OpenRouter ---
# Бюджетная "думающая" китайская LLM (reasoning-модель DeepSeek R1)
OPENROUTER_MODEL = "deepseek/deepseek-r1"
OPENROUTER_API_URL = "https://openrouter.ai/api/v1/chat/completions"
OPENROUTER_SITE_URL = "https://github.com/"
OPENROUTER_SITE_NAME = "TG-DeepSeek-Bot"

# --- Настройки модели ---
MAX_TOKENS = 2000
TEMPERATURE = 0.7

# --- Таймауты Telegram API (в секундах) ---
TELEGRAM_CONNECT_TIMEOUT = 30.0
TELEGRAM_READ_TIMEOUT = 60.0
TELEGRAM_WRITE_TIMEOUT = 60.0
TELEGRAM_POOL_TIMEOUT = 30.0

# --- Таймаут OpenRouter (в секундах) ---
OPENROUTER_TIMEOUT = 180

# --- Настройки контекста ---
# Сколько последних пар сообщений хранить на пользователя
MAX_HISTORY_MESSAGES = 20

# --- Команды ---
CLEAR_COMMANDS = ["очистить контекст", "/clear", "/reset", "очисти контекст"]

# --- Системный промпт ---
SYSTEM_PROMPT = (
    "Ты — полезный, дружелюбный и лаконичный ассистент в Telegram. "
    "Отвечай на том же языке, на котором задан вопрос. "
    "Не используй markdown-разметку, которая плохо отображается в Telegram "
    "(например, заголовки), можно использовать простое выделение *жирным* или _курсивом_."
)


def validate() -> None:
    """Проверяет, что обязательные переменные окружения заданы."""
    missing = []
    if not OPENROUTER_API_KEY:
        missing.append("Openrouter_API_KEY")
    if not BOT_TOKEN:
        missing.append("BOT_TOKEN")
    if missing:
        raise RuntimeError(
            "Не найдены обязательные переменные окружения: "
            + ", ".join(missing)
            + ". Проверь файл .env"
        )
