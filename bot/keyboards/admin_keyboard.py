from aiogram.utils.keyboard import InlineKeyboardBuilder
from aiogram.types import InlineKeyboardButton

def admin_main_keyboard():
    """Главная клавиатура админки"""
    builder = InlineKeyboardBuilder()
    
    builder.row(
        InlineKeyboardButton(text="👤 Проверить пользователя", callback_data="admin_checkuser")
    )
    builder.row(
        InlineKeyboardButton(text="🔄 Сбросить пользователя", callback_data="admin_resetuser")
    )
    builder.row(
        InlineKeyboardButton(text="🎁 Выдать бесплатный доступ", callback_data="admin_add_advs")
    )
    builder.row(
        InlineKeyboardButton(text="➕ Обновить генерации", callback_data="admin_updgen")
    )
    builder.row(
        InlineKeyboardButton(text="🔗 Создать рекламную ссылку", callback_data="admin_create_ad_link")
    )
    builder.row(
        InlineKeyboardButton(text="📢 Рассылка", callback_data="admin_broadcast")
    )
    builder.row(
        InlineKeyboardButton(text="💰 Создать счет для доната", callback_data="admin_donate")
    )
    
    return builder.as_markup()


def admin_user_selection_keyboard(action: str, users: list):
    """Клавиатура для выбора пользователя"""
    builder = InlineKeyboardBuilder()
    
    for user_id, username in users:
        support_flag = " [ПОДДЕРЖКА]" if "[ПОДДЕРЖКА]" in username else ""
        clean_username = username.replace("[ПОДДЕРЖКА] ", "")
        
        text = f"{user_id} - {clean_username}{support_flag}"
        callback_data = f"admin_{action}_user_{user_id}"
        
        builder.row(InlineKeyboardButton(text=text, callback_data=callback_data))
    
    builder.row(InlineKeyboardButton(text="✏️ Ввести ID вручную", callback_data=f"admin_{action}_manual"))
    builder.row(InlineKeyboardButton(text="🔙 Назад", callback_data="admin_main"))
    
    return builder.as_markup()


def admin_updgen_amount_keyboard(user_id: int):
    """Клавиатура для выбора количества генераций"""
    builder = InlineKeyboardBuilder()
    
    positive_amounts = [10, 20, 30, 50, 70, 100]
    negative_amounts = [-10, -20, -30, -50, -70, -100]
    
    # Размещаем положительные кнопки по 2 в строке
    for i in range(0, len(positive_amounts), 2):
        row_buttons = []
        row_buttons.append(
            InlineKeyboardButton(
                text=f"+{positive_amounts[i]} генераций", 
                callback_data=f"admin_updgen_amount_{user_id}_{positive_amounts[i]}"
            )
        )
        
        # Добавляем вторую кнопку в строку, если она есть
        if i + 1 < len(positive_amounts):
            row_buttons.append(
                InlineKeyboardButton(
                    text=f"+{positive_amounts[i+1]} генераций", 
                    callback_data=f"admin_updgen_amount_{user_id}_{positive_amounts[i+1]}"
                )
            )
        
        builder.row(*row_buttons)
    
    # Добавляем разделитель
    builder.row(InlineKeyboardButton(text="➖➖➖➖➖➖➖➖", callback_data="no_action"))
    
    # Размещаем отрицательные кнопки по 2 в строке
    for i in range(0, len(negative_amounts), 2):
        row_buttons = []
        row_buttons.append(
            InlineKeyboardButton(
                text=f"{negative_amounts[i]} генераций", 
                callback_data=f"admin_updgen_amount_{user_id}_{negative_amounts[i]}"
            )
        )
        
        # Добавляем вторую кнопку в строку, если она есть
        if i + 1 < len(negative_amounts):
            row_buttons.append(
                InlineKeyboardButton(
                    text=f"{negative_amounts[i+1]} генераций", 
                    callback_data=f"admin_updgen_amount_{user_id}_{negative_amounts[i+1]}"
                )
            )
        
        builder.row(*row_buttons)
    
    builder.row(InlineKeyboardButton(text="✏️ Ввести количество вручную", callback_data=f"admin_updgen_manual_{user_id}"))
    builder.row(InlineKeyboardButton(text="🔙 Назад", callback_data="admin_updgen"))
    
    return builder.as_markup()


def admin_confirm_keyboard(action: str, user_id: int, data: str = ""):
    """Клавиатура подтверждения действия"""
    builder = InlineKeyboardBuilder()
    
    # Если data пустая, не добавляем её в callback_data
    if data:
        callback_data = f"admin_{action}_confirm_{user_id}_{data}"
    else:
        callback_data = f"admin_{action}_confirm_{user_id}"
    

    
    builder.row(
        InlineKeyboardButton(text="✅ Подтвердить", callback_data=callback_data),
        InlineKeyboardButton(text="❌ Отмена", callback_data="admin_main")
    )
    
    return builder.as_markup()


def admin_back_keyboard():
    """Клавиатура с кнопкой назад"""
    builder = InlineKeyboardBuilder()
    builder.row(InlineKeyboardButton(text="🔙 Назад", callback_data="admin_main"))
    return builder.as_markup()
