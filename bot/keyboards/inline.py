from aiogram.utils.keyboard import InlineKeyboardBuilder
from aiogram.types import InlineKeyboardButton
from urllib.parse import quote_plus
from bot.keyboards.inline_factory import BuyPhoto, StyleMenuCallback, ListModelsCallback, SettingsCallback
from config import FIRST_BUY_PHOTO_PRICE, SECOND_BUY_PHOTO_PRICE, THIRD_BUY_PHOTO_PRICE, FOURTH_BUY_PHOTO_PRICE




def keyboard_for_test():
    builder = InlineKeyboardBuilder()
    # Кнопка "Случайное творение" удалена
    builder.adjust(1)
    return builder.as_markup()

def proceed_to_payment(amount):
    builder = InlineKeyboardBuilder()
    builder.add(
        InlineKeyboardButton(
            text="Перейти к оплате",
            callback_data=f"payment_{amount}"
        )
    )

    builder.adjust(1)
    return builder.as_markup()




def link_for_buy(url):
    builder = InlineKeyboardBuilder()
    builder.add(
        InlineKeyboardButton(
            text="Оплатить",
            url=url
        )
    )

    builder.adjust(1)
    return builder.as_markup()


def buy_access_and_manuals_inline_keyboar():
    builder = InlineKeyboardBuilder()
    
    # Кнопки расположены вертикально
    builder.add(
        InlineKeyboardButton(
            text="Инструкция",
            callback_data="manuals"
        )
    )
    
    builder.add(
        InlineKeyboardButton(
            text="Оплатить",
            callback_data="buy_access"
        )
    )
    
    # Настраиваем расположение - одна кнопка в строке
    builder.adjust(1)
    
    return builder.as_markup()

def create_support_link(user_id: int = None) -> str:
    """Создает ссылку на поддержку с ID пользователя"""
    if user_id:
        return f"https://t.me/clickpicksupport?start=user_{user_id}"
    return "https://t.me/clickpicksupport"

def dozhim_keyboard(amount, user_id=None):
    builder = InlineKeyboardBuilder()
    
    # Кнопки расположены вертикально
    builder.add(
        InlineKeyboardButton(
            text="Перейти к оплате",
            callback_data=f"payment_{amount}"
        )
    )
    
    # Формируем ссылку поддержки с ID пользователя
    support_url = create_support_link(user_id)
    
    builder.add(
        InlineKeyboardButton(
            text="Служба поддержки",
            url=support_url
        )
    )
    
    # Настраиваем расположение - одна кнопка в строке
    builder.adjust(1)
    
    return builder.as_markup()

def buy_access_keyboard():
    builder = InlineKeyboardBuilder()
    builder.row(
        InlineKeyboardButton(
            text="Оплатить",
            callback_data="buy_access"
        )
    )
    return builder.as_markup()

def styles_menu_inline_keyboard(items: list, page_num: int = 0):
    items_per_page = 10
    total_pages = max((len(items) + items_per_page - 1) // items_per_page, 1)
    current_page = page_num % total_pages
    start_idx = current_page * items_per_page
    page_items = items[start_idx : start_idx + items_per_page]
    
    builder = InlineKeyboardBuilder()
    
    # Кнопки стилей (используем CallbackData)
    buttons = [
        InlineKeyboardButton(
            text=item,
            callback_data=StyleMenuCallback(action="select_style", value=item).pack()
        ) for item in page_items
    ]
    builder.add(*buttons)
    builder.adjust(2)
    
    # Навигационные кнопки
    prev_page = (current_page - 1) % total_pages
    next_page = (current_page + 1) % total_pages
    
    builder.row(
        InlineKeyboardButton(
            text="⬅️ Назад",
            callback_data=StyleMenuCallback(action="page", value=prev_page).pack()
        ),
        InlineKeyboardButton(
            text="Случайный 🔄",
            callback_data=StyleMenuCallback(action="random").pack()
        ),
        InlineKeyboardButton(
            text="Вперёд ➡️",
            callback_data=StyleMenuCallback(action="page", value=next_page).pack()
        ),
        width=3
    )
    
    return builder.as_markup()


def manual_keyboard(step: int):
    builder = InlineKeyboardBuilder()
    data = {
        2: [
            "Погнали", "manual_step_2"
        ],
        3: [
            "Дальше!", "manual_step_3"
        ],
        4: [
            "А сколько стоит?", "manual_buy"
        ]
    }

    builder.add(
        InlineKeyboardButton(text=data[step][0], callback_data=data[step][1])
    )

    return builder.as_markup()


def choice_gender_for_model():
    builder = InlineKeyboardBuilder()

    builder.row(
        InlineKeyboardButton(
            text="🤵‍♂️ Парень", callback_data="gender_boy"
        ),
        InlineKeyboardButton(
            text="👩 Девушка", callback_data="gender_girl"
        )
    )

    return builder.as_markup()


def select_number_photos():
    builder = InlineKeyboardBuilder()

    builder.add(
        InlineKeyboardButton(
            text="10 фото", callback_data=BuyPhoto(action="buy_photo", value=FIRST_BUY_PHOTO_PRICE).pack()
        ),
        InlineKeyboardButton(
            text="30 фото (-45%)", callback_data=BuyPhoto(action="buy_photo", value=SECOND_BUY_PHOTO_PRICE).pack()
        ),
        InlineKeyboardButton(
            text="100 фото (-55%)", callback_data=BuyPhoto(action="buy_photo", value=THIRD_BUY_PHOTO_PRICE).pack()
        ),
        InlineKeyboardButton(
            text="500 фото (-70%)", callback_data=BuyPhoto(action="buy_photo", value=FOURTH_BUY_PHOTO_PRICE).pack()
        ),
    )

    builder.adjust(1)
    return builder.as_markup()


def instructions_creator_mode_keyboard():
    builder = InlineKeyboardBuilder()

    builder.row(
        InlineKeyboardButton(
            text="Инструкция", callback_data="instructions_creator_mode"
        ),
    )

    return builder.as_markup()


def share_keyboard(link: str):
    builder = InlineKeyboardBuilder()
    # Приводим параметры к URL‑safe формату

    # encoded_link  = quote_plus(link)
    encoded_text  = quote_plus(f"📸 КликПик ИИ - {link}")

    # Telegram‑схема «t.me/share/url» вызывает окно выбора чата
    share_deeplink = (
        f"https://t.me/share/url?"
        f"url={encoded_text}"
    ) 

    builder.row(
        InlineKeyboardButton(
            text="📤 Поделиться ссылкой",
            url=share_deeplink,
        )
    )

    return builder.as_markup()


def payment_method_keyboard(amount: int):
    """
    Создает клавиатуру для выбора способа оплаты
    """
    builder = InlineKeyboardBuilder()
    
    # Кнопки расположены вертикально (одна под другой)
    builder.add(
        InlineKeyboardButton(
            text="Оплата в рублях 🇷🇺",
            callback_data=f"payment_yookassa_{amount}"
        )
    )
    
    builder.add(
        InlineKeyboardButton(
            text="Карты всех стран (кроме РФ) 💳",
            callback_data=f"payment_lavatop_{amount}"
        )
    )
    
    # Настраиваем расположение - одна кнопка в строке
    builder.adjust(1)
    
    return builder.as_markup()


def model_management_menu_keyboard():
    builder = InlineKeyboardBuilder()

    builder.row(
        InlineKeyboardButton(text="Выбрать модель", callback_data="choose_model")
    )
    builder.row(
        InlineKeyboardButton(text="Добавить новую модель", callback_data="add_new_model")
    )

    return builder.as_markup()


def list_models_keyboard(
        names: list[str],
        ids: list[int],
        *,
        selected_id: int | None = None,
        page: int = 0,
        per_page: int = 6
):
    """
    Инлайн-клавиатура с моделями.
    names  — подписи,
    ids    — id тех же элементов,
    selected_id — ставим «✅»,
    page   — номер страницы (с нуля).
    """
    if len(names) != len(ids):
        raise ValueError("Длины lists names и ids должны совпадать")

    total_pages = max((len(names) + per_page - 1) // per_page, 1)
    page = page % total_pages

    start, stop = page * per_page, (page + 1) * per_page
    builder = InlineKeyboardBuilder()

    for idx, (item_id, title) in enumerate(zip(ids[start:stop], names[start:stop]), start=start):
        prefix = "✅ " if item_id == selected_id else ""
        builder.add(
            InlineKeyboardButton(
                text=f"{prefix}{title}",
                callback_data=ListModelsCallback(action="select", value=idx, page=page).pack()
            )
        )

    builder.adjust(1)

    if total_pages > 1:  # стрелки
        prev_page = (page - 1) % total_pages
        next_page = (page + 1) % total_pages
        builder.row(
            InlineKeyboardButton(
                text="⬅️",
                callback_data=ListModelsCallback(action="page", value=prev_page).pack()
            ),
            InlineKeyboardButton(
                text="➡️",
                callback_data=ListModelsCallback(action="page", value=next_page).pack()
            ),
            width=2
        )

    return builder.as_markup()


def aspect_ratio_keyboard(current_ratio: str = "1:1"):
    """Клавиатура для выбора разрешения фото"""
    builder = InlineKeyboardBuilder()
    
    # Определяем префикс для выбранного разрешения с красивыми эмодзи
    def get_prefix(ratio: str) -> str:
        return "✅ " if ratio == current_ratio else "⚪ "
    
    # Функция для преобразования aspect_ratio в безопасный формат для callback
    def safe_ratio(ratio: str) -> str:
        return ratio.replace(":", "_")
    
    builder.add(
        InlineKeyboardButton(
            text=f"{get_prefix('1:1')}1. Квадрат (1:1)",
            callback_data=SettingsCallback(action="select_ratio", value=safe_ratio("1:1")).pack()
        )
    )
    
    builder.add(
        InlineKeyboardButton(
            text=f"{get_prefix('3:4')}2. Портрет (3:4)",
            callback_data=SettingsCallback(action="select_ratio", value=safe_ratio("3:4")).pack()
        )
    )
    
    builder.add(
        InlineKeyboardButton(
            text=f"{get_prefix('9:16')}3. Истории (9:16)",
            callback_data=SettingsCallback(action="select_ratio", value=safe_ratio("9:16")).pack()
        )
    )
    
    builder.add(
        InlineKeyboardButton(
            text=f"{get_prefix('16:9')}4. Широкий кадр (16:9)",
            callback_data=SettingsCallback(action="select_ratio", value=safe_ratio("16:9")).pack()
        )
    )
    
    # Кнопка "Назад"
    builder.add(
        InlineKeyboardButton(
            text="⬅️ Назад",
            callback_data=SettingsCallback(action="open", value="back").pack()
        )
    )
    
    builder.adjust(1)
    return builder.as_markup()