"""Управление контекстом диалога пользователей (хранение в памяти)."""
import logging
from collections import defaultdict
from typing import Dict, List

logger = logging.getLogger(__name__)

# Хранилище контекстов: {user_id: [{"role": ..., "content": ...}, ...]}
_contexts: Dict[int, List[dict]] = defaultdict(list)


def get_context(user_id: int) -> List[dict]:
    """Возвращает список сообщений (историю) для пользователя."""
    return _contexts[user_id]


def add_message(user_id: int, role: str, content: str, max_history: int) -> None:
    """
    Добавляет сообщение в контекст пользователя и обрезает историю,
    оставляя не более max_history последних сообщений.
    """
    history = _contexts[user_id]
    history.append({"role": role, "content": content})

    # Оставляем только последние max_history сообщений (без системного промпта,
    # который добавляется отдельно при запросе к API).
    if len(history) > max_history:
        _contexts[user_id] = history[-max_history:]
    logger.debug(
        "Контекст пользователя %s обновлён, сообщений в истории: %s",
        user_id,
        len(_contexts[user_id]),
    )


def clear_context(user_id: int) -> None:
    """Очищает контекст для указанного пользователя."""
    if user_id in _contexts:
        _contexts[user_id].clear()
    else:
        _contexts[user_id] = []
    logger.info("Контекст пользователя %s очищен", user_id)


def has_context(user_id: int) -> bool:
    """Проверяет, есть ли непустой контекст у пользователя."""
    return bool(_contexts.get(user_id))
