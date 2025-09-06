import os
from aiogram import Router, F
from aiogram.types import CallbackQuery
from aiogram.exceptions import TelegramBadRequest
from aiogram.types import FSInputFile

from bot.keyboards.inline_factory import SettingsCallback
from bot.keyboards.inline import aspect_ratio_keyboard
from bot.message.other_msgs import aspect_ratio_message
from bot.database.redis.redis_storage import set_user_data, get_user_data
from bot.utils.settings import get_user_aspect_ratio, set_user_aspect_ratio, get_aspect_ratio_name

def get_image_path(filename: str) -> str:
    """Получить абсолютный путь к изображению"""
    current_dir = os.path.dirname(os.path.abspath(__file__))
    project_root = os.path.dirname(os.path.dirname(os.path.dirname(current_dir)))
    return os.path.join(project_root, "image", filename)

router = Router()


async def safe_edit(message, *, reply_markup, text=None):
    """Edit reply_markup ignoring «message is not modified» error."""
    try:
        if text:
            await message.edit_caption(caption=text, reply_markup=reply_markup)
        else:
            await message.edit_reply_markup(reply_markup=reply_markup)
    except TelegramBadRequest as exc:  # nothing changed – игнорируем
        if "message is not modified" not in str(exc):
            raise


@router.callback_query(SettingsCallback.filter(F.action == "open"))
async def handle_settings_open(callback: CallbackQuery, callback_data: SettingsCallback):
    """Обработчик открытия меню настроек"""
    try:
        await callback.answer()
    except TelegramBadRequest:
        pass
    
    value = callback_data.value
    
    if value == "menu":
        # Сразу открываем выбор разрешения
        current_ratio = await get_user_aspect_ratio(callback.from_user.id)
        await callback.message.answer_photo(
            photo=FSInputFile("/home/ClickPick/image/change.png"),
            caption=aspect_ratio_message,
            reply_markup=aspect_ratio_keyboard(current_ratio)
        )
        await callback.message.delete()
    elif value == "aspect_ratio":
        # Открываем выбор разрешения
        current_ratio = await get_user_aspect_ratio(callback.from_user.id)
        await callback.message.answer_photo(
            photo=FSInputFile("/home/ClickPick/image/change.png"),
            caption=aspect_ratio_message,
            reply_markup=aspect_ratio_keyboard(current_ratio)
        )
        await callback.message.delete()
    elif value == "back":
        # Возвращаемся к стилям
        from bot.database.postgresql.select import get_gender_model, get_btn_texts_by_gender
        from bot.keyboards.inline import styles_menu_inline_keyboard
        
        gender = await get_gender_model(callback.from_user.id)
        promts_btn = await get_btn_texts_by_gender(gender)
        
        await safe_edit(
            callback.message,
            text="Выбери стиль и получи 3 фото через 60 секунд\n\nВ каждом стиле 30 разных фото, выбирается случайно",
            reply_markup=styles_menu_inline_keyboard(promts_btn, 0)
        )


@router.callback_query(SettingsCallback.filter(F.action == "select_ratio"))
async def handle_aspect_ratio_select(callback: CallbackQuery, callback_data: SettingsCallback):
    """Обработчик выбора разрешения фото"""
    try:
        await callback.answer()
    except TelegramBadRequest:
        pass
    
    # Преобразуем безопасный формат обратно в aspect_ratio
    selected_ratio = callback_data.value.replace("_", ":") if callback_data.value else "1:1"
    
    # Сохраняем выбранное разрешение в Redis
    await set_user_aspect_ratio(callback.from_user.id, selected_ratio)
    
    # Обновляем подпись/клавиатуру с защитой от «message is not modified»
    try:
        await callback.message.edit_caption(
            caption=aspect_ratio_message,
            reply_markup=aspect_ratio_keyboard(selected_ratio)
        )
    except TelegramBadRequest as exc:
        if "message is not modified" not in str(exc):
            raise
    
    # Показываем уведомление о выборе
    ratio_name = get_aspect_ratio_name(selected_ratio)
    await callback.answer(f"✅ Разрешение изменено на: {ratio_name}")
