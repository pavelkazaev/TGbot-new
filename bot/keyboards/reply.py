from aiogram.utils.keyboard import ReplyKeyboardBuilder
from aiogram.types import KeyboardButton

try:
    from config import ADMIN
except ImportError:
    ADMIN = []


def main_menu_kb():
    builder = ReplyKeyboardBuilder()

    builder.row(
        KeyboardButton(
            text="Стили"
        ),
        KeyboardButton(
            text="Режим творца"
        )
    )

    builder.row(
        KeyboardButton(
            text="Генерации"
        )
    )
    
    builder.row(
        KeyboardButton(
            text="Формат"
        ),
        KeyboardButton(
            text="Модели"
        )
    )

    builder.row(
        KeyboardButton(
            text="Пригласить друга 🎁"
        ),
        KeyboardButton(
            text="Поддержка"
        )
    )

    return builder.as_markup(resize_keyboard=True)


def main_menu_kb_with_admin(user_id: int = None):
    """Создает главное меню с кнопкой админки для администраторов"""
    builder = ReplyKeyboardBuilder()

    builder.row(
        KeyboardButton(
            text="Стили"
        ),
        KeyboardButton(
            text="Режим творца"
        )
    )

    # Креатор PRO теперь доступен всем пользователям
    builder.row(
        KeyboardButton(
            text="Генерации"
        ),
        KeyboardButton(
            text="Креатор PRO 🆕"
        )
    )
    
    builder.row(
        KeyboardButton(
            text="Формат"
        ),
        KeyboardButton(
            text="Модели"
        )
    )

    builder.row(
        KeyboardButton(
            text="Пригласить друга 🎁"
        ),
        KeyboardButton(
            text="Поддержка"
        )
    )

    # Добавляем кнопку админки только для администраторов
    if user_id and user_id in ADMIN:
        builder.row(
            KeyboardButton(
                text="🔧 Админка"
            )
        )

    return builder.as_markup(resize_keyboard=True)