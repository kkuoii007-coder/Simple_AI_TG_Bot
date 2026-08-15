"""Основной файл Telegram-бота."""
import logging
import sys

from telegram import Update
from telegram.error import TelegramError, TimedOut
from telegram.ext import (
    Application,
    ApplicationBuilder,
    CommandHandler,
    ContextTypes,
    MessageHandler,
    filters,
)

import config
import context_manager
from OR_client import chat_completion

# --- Настройка логирования ---
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(name)s | %(levelname)s | %(message)s",
    handlers=[
        logging.StreamHandler(sys.stdout),
    ],
)
logger = logging.getLogger(__name__)


# --- Вспомогательные функции ---


async def _safe_send(
    context: ContextTypes.DEFAULT_TYPE, chat_id: int, text: str, retries: int = 2
) -> bool:
    """Отправляет сообщение, повторяя попытку при таймауте. Возвращает успех."""
    for attempt in range(1, retries + 1):
        try:
            await context.bot.send_message(chat_id=chat_id, text=text)
            return True
        except TimedOut:
            logger.warning(
                "Таймаут отправки в Telegram (попытка %s/%s)", attempt, retries
            )
        except TelegramError as exc:
            logger.error("Ошибка отправки в Telegram: %s", exc)
            return False
    logger.error("Не удалось отправить сообщение после %s попыток", retries)
    return False


async def _safe_typing(context: ContextTypes.DEFAULT_TYPE, chat_id: int) -> None:
    """Отправляет статус 'печатает', игнорируя ошибки."""
    try:
        await context.bot.send_chat_action(chat_id=chat_id, action="typing")
    except (TelegramError, TimedOut):
        pass


# --- Обработчики команд ---


async def cmd_start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Обработчик команды /start."""
    text = (
        "👋 Привет! Я бот-ассистент, работающий на базе модели "
        f"`{config.OPENROUTER_MODEL}`.\n\n"
        "Я запоминаю контекст нашего диалога, так что можно общаться в одну линию.\n\n"
        "📝 Команды:\n"
        "/clear или /reset — очистить контекст диалога\n"
        "/help — справка\n\n"
        "Просто напиши мне сообщение и я отвечу! 💬"
    )
    await _safe_send(context, update.effective_chat.id, text)


async def cmd_help(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Обработчик команды /help."""
    text = (
        "🤖 Я бот-ассистент с памятью диалога.\n\n"
        "Команды:\n"
        "/start — начало работы\n"
        "/clear, /reset — очистить контекст\n"
        "/help — эта справка\n\n"
        "Или просто напиши мне сообщение."
    )
    await _safe_send(context, update.effective_chat.id, text)


async def cmd_clear(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Обработчик команды очистки контекста."""
    user_id = update.effective_user.id
    context_manager.clear_context(user_id)
    logger.info("Пользователь %s очистил контекст (команда)", user_id)
    await _safe_send(context, update.effective_chat.id, "🧹 Контекст диалога очищен!")


async def handle_message(
    update: Update, context: ContextTypes.DEFAULT_TYPE
) -> None:
    """Основной обработчик текстовых сообщений."""
    user = update.effective_user
    user_id = user.id
    user_text = update.message.text

    logger.info("Сообщение от %s (@%s): %s", user_id, user.username, user_text[:100])

    chat_id = update.effective_chat.id

    # Проверка команды "очистить контекст" на естественном языке
    if user_text.strip().lower() in [c.lower() for c in config.CLEAR_COMMANDS]:
        context_manager.clear_context(user_id)
        logger.info("Пользователь %s очистил контекст (текстовая команда)", user_id)
        await _safe_send(context, chat_id, "🧹 Контекст диалога очищен!")
        return

    # Добавляем сообщение пользователя в контекст
    context_manager.add_message(user_id, "user", user_text, config.MAX_HISTORY_MESSAGES)

    # Формируем полный список сообщений для API (системный промпт + история)
    messages = [{"role": "system", "content": config.SYSTEM_PROMPT}]
    messages.extend(context_manager.get_context(user_id))

    # Показываем пользователю, что бот "печатает" (ошибки игнорируем)
    await _safe_typing(context, chat_id)

    # Отправляем запрос к OpenRouter
    try:
        reply_text = chat_completion(messages)
    except RuntimeError as exc:
        logger.error("Ошибка при запросе к OpenRouter: %s", exc)
        await _safe_send(context, chat_id, f"⚠️ {exc}")
        # При ошибке удаляем последнее сообщение пользователя из контекста,
        # чтобы следующий запрос не зависел от неудачного
        context_manager.get_context(user_id).pop()
        return

    # Сохраняем ответ ассистента в контекст
    context_manager.add_message(
        user_id, "assistant", reply_text, config.MAX_HISTORY_MESSAGES
    )

    logger.info("Ответ пользователю %s готов, длина=%s", user_id, len(reply_text))

    # Отправляем ответ пользователю (с повторной попыткой при таймауте)
    sent = await _safe_send(context, chat_id, reply_text, retries=3)
    if not sent:
        logger.error("Не удалось доставить ответ пользователю %s", user_id)


async def on_error(update: object, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Глобальный обработчик ошибок."""
    logger.error("Неперехваченное исключение: %s", context.error, exc_info=True)
    if isinstance(update, Update) and update.effective_chat:
        try:
            await context.bot.send_message(
                chat_id=update.effective_chat.id,
                text="⚠️ Произошла непредвиденная ошибка. Попробуйте позже.",
            )
        except Exception:
            pass


def main() -> None:
    """Точка входа: запуск бота."""
    # Проверяем наличие токенов
    config.validate()

    if not config.BOT_TOKEN:
        logger.critical("BOT_TOKEN не задан. Завершение работы.")
        sys.exit(1)

    logger.info("Запуск бота. Модель: %s", config.OPENROUTER_MODEL)

    # Настраиваем билдер с увеличенными таймаутами и опциональным прокси
    builder = ApplicationBuilder().token(config.BOT_TOKEN)

    # Прокси: если задан PROXY_URL в .env
    if config.PROXY_URL:
        logger.info("Используется прокси: %s", config.PROXY_URL)
        builder = builder.proxy(config.PROXY_URL).get_updates_proxy(config.PROXY_URL)

    # Увеличенные таймауты для нестабильного соединения
    builder = builder.connect_timeout(config.TELEGRAM_CONNECT_TIMEOUT)
    builder = builder.read_timeout(config.TELEGRAM_READ_TIMEOUT)
    builder = builder.write_timeout(config.TELEGRAM_WRITE_TIMEOUT)
    builder = builder.pool_timeout(config.TELEGRAM_POOL_TIMEOUT)

    app = builder.build()

    # Регистрируем обработчики
    app.add_handler(CommandHandler("start", cmd_start))
    app.add_handler(CommandHandler("help", cmd_help))
    app.add_handler(CommandHandler("clear", cmd_clear))
    app.add_handler(CommandHandler("reset", cmd_clear))
    app.add_handler(
        MessageHandler(filters.TEXT & ~filters.COMMAND, handle_message)
    )

    # Глобальный обработчик ошибок
    app.add_error_handler(on_error)

    # Запуск (с повторными попытками инициализации при нестабильной сети)
    logger.info("Бот запущен. Нажмите Ctrl+C для остановки.")
    app.run_polling(
        allowed_updates=Update.ALL_TYPES,
        bootstrap_retries=5,
        drop_pending_updates=True,
    )


if __name__ == "__main__":
    main()
