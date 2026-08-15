"""Клиент для общения с OpenRouter API."""
import json
import logging

import requests

import config

logger = logging.getLogger(__name__)


def chat_completion(messages: list) -> str:
    """
    Отправляет список сообщений в OpenRouter и возвращает текст ответа модели.

    :param messages: список сообщений в формате OpenAI
                     [{"role": "system"|"user"|"assistant", "content": "..."}]
    :return: текст ответа модели
    :raises RuntimeError: при ошибке запроса или парсинга ответа
    """
    headers = {
        "Authorization": f"Bearer {config.OPENROUTER_API_KEY}",
        "Content-Type": "application/json",
        "HTTP-Referer": config.OPENROUTER_SITE_URL,
        "X-OpenRouter-Title": config.OPENROUTER_SITE_NAME,
    }

    payload = {
        "model": config.OPENROUTER_MODEL,
        "messages": messages,
        "max_tokens": config.MAX_TOKENS,
        "temperature": config.TEMPERATURE,
    }

    logger.debug(
        "Запрос к OpenRouter: модель=%s, сообщений=%s",
        config.OPENROUTER_MODEL,
        len(messages),
    )

    try:
        response = requests.post(
            config.OPENROUTER_API_URL,
            headers=headers,
            data=json.dumps(payload),
            timeout=config.OPENROUTER_TIMEOUT,
        )
        response.raise_for_status()
    except requests.Timeout:
        logger.error("Таймаут при запросе к OpenRouter")
        raise RuntimeError("Время ожидания ответа от ИИ истекло. Попробуйте позже.")
    except requests.RequestException as exc:
        logger.error("Ошибка сети при запросе к OpenRouter: %s", exc)
        raise RuntimeError("Не удалось связаться с ИИ. Проверьте подключение к интернету.")

    try:
        data = response.json()
    except ValueError as exc:
        logger.error("Не удалось распарсить JSON-ответ OpenRouter: %s", exc)
        raise RuntimeError("ИИ вернул некорректный ответ.")

    # Проверяем наличие ошибки в теле ответа
    if "error" in data:
        err_msg = data["error"].get("message", "неизвестная ошибка")
        logger.error("OpenRouter вернул ошибку: %s", err_msg)
        raise RuntimeError(f"Ошибка ИИ: {err_msg}")

    try:
        content = data["choices"][0]["message"]["content"]
    except (KeyError, IndexError) as exc:
        logger.error("Неожиданная структура ответа OpenRouter: %s", exc)
        raise RuntimeError("ИИ вернул пустой или неожиданный ответ.")

    logger.debug("Получен ответ от OpenRouter, длина=%s", len(content))
    return content