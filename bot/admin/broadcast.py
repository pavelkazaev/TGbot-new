from __future__ import annotations

from aiogram import Router, F, types
from aiogram.filters import Command, BaseFilter
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.utils.keyboard import InlineKeyboardBuilder

from bot.database.postgresql.select import get_users_without_purchase_access, get_all_user_ids, get_all_purchase_access_user_ids
from bot.keyboards.admin_keyboard import admin_back_keyboard

from config import ADMIN  


CATEGORIES: dict[str, str] = {
    "all": "Все пользователи",
    "buy_access": "Купили доступ",
    "not_buy_access": "Не купили доступ",
    "test": "Тест",
}

# --- Шаблоны inline‑кнопок ---
PRESET_BUTTON_SETS = {
    "generations": [
        [types.InlineKeyboardButton(text="Генерации", callback_data="generations")]
    ],
    "try": [
        [types.InlineKeyboardButton(text="Попробовать!", callback_data="try")]
    ]
}

PRESET_BUTTONS_TITLES = {
    "generations": "Генерации",
    "try": "Попробовать!"
}

PROGRESS_STEP = 1000  # Каждые сколько пользователей отправлять прогресс

async def get_users_by_category(slug: str) -> list[int]:
    if slug == "test":
        return ADMIN
    if slug == "not_buy_access":
        return await get_users_without_purchase_access()
    if slug == "buy_access":
        return await get_all_purchase_access_user_ids()
    if slug == "all":
        return await get_all_user_ids()
    else:
        return []


router = Router()


class IsAdmin(BaseFilter):
    async def __call__(self, message: types.Message) -> bool:
        return message.from_user.id in ADMIN


class Newsletter(StatesGroup):
    text = State()
    media = State()
    buttons_mode = State()
    buttons = State()
    audience = State()
    confirm = State()


@router.callback_query(F.data == "admin_broadcast")
async def admin_broadcast_menu(callback: types.CallbackQuery, state: FSMContext):
    """Меню рассылки"""
    if callback.from_user.id not in ADMIN:
        await callback.answer("❌ У вас нет доступа к админ-панели")
        return
    
    await state.set_state(Newsletter.text)
    
    text = "📢 <b>Рассылка</b>\n\nОтправьте текст рассылки:"
    
    await callback.message.edit_text(
        text,
        reply_markup=admin_back_keyboard()
    )


@router.message(Command("broadcast"), IsAdmin())
async def cmd_newsletter(message: types.Message, state: FSMContext) -> None:
    await state.set_state(Newsletter.text)
    await message.answer("✍️ Отправьте текст рассылки")


@router.message(Newsletter.text, IsAdmin(), F.text)
async def receive_text(message: types.Message, state: FSMContext) -> None:
    await state.update_data(text=message.html_text, parse_mode="HTML")
    await state.set_state(Newsletter.media)

    kb = InlineKeyboardBuilder()
    kb.button(text="Без медиа", callback_data="skip_media")
    await message.answer(
        "📎 Пришлите медиа (фото/видео/документ/аудио) или нажмите «Без медиа».",
        reply_markup=kb.as_markup()
    )


def _extract_media(message: types.Message) -> dict[str, str]:
    if message.photo:
        return {"type": "photo", "file_id": message.photo[-1].file_id}
    if message.video:
        return {"type": "video", "file_id": message.video.file_id}
    if message.document:
        return {"type": "document", "file_id": message.document.file_id}
    if message.audio:
        return {"type": "audio", "file_id": message.audio.file_id}
    raise ValueError("Unsupported media type")


@router.callback_query(Newsletter.media, IsAdmin(), F.data == "skip_media")
async def skip_media(cb: types.CallbackQuery, state: FSMContext) -> None:
    await cb.answer()
    await state.set_state(Newsletter.buttons_mode)
    await cb.message.edit_text(
        "🔗 Как добавить кнопки?",
        reply_markup=_buttons_mode_kb(),
    )


@router.message(Newsletter.media, IsAdmin(), F.content_type.in_({"photo", "video", "document", "audio"}))
async def receive_media(message: types.Message, state: FSMContext) -> None:
    await state.update_data(media=_extract_media(message))
    await state.set_state(Newsletter.buttons_mode)
    await message.answer(
        "🔗 Как добавить кнопки?",
        reply_markup=_buttons_mode_kb(),
    )

# --- Выбор способа добавления кнопок ---
def _buttons_mode_kb() -> types.InlineKeyboardMarkup:
    kb = InlineKeyboardBuilder()
    kb.button(text="Выбрать из шаблонов", callback_data="buttons_mode:preset")
    # kb.button(text="Ввести вручную", callback_data="buttons_mode:manual")
    kb.button(text="Без кнопок", callback_data="buttons_mode:none")
    return kb.as_markup()


@router.callback_query(Newsletter.buttons_mode, IsAdmin(), F.data.startswith("buttons_mode:"))
async def choose_buttons_mode(cb: types.CallbackQuery, state: FSMContext) -> None:
    await cb.answer()
    mode = cb.data.removeprefix("buttons_mode:")
    if mode == "preset":
        await state.set_state(Newsletter.buttons)
        await cb.message.edit_text(
            "🧩 Выберите набор кнопок:",
            reply_markup=_preset_buttons_kb(),
        )
    elif mode == "manual":
        await state.set_state(Newsletter.buttons)
        await cb.message.edit_text(
            "🔗 Отправьте кнопки в формате `Текст-URL; Текст-URL` (каждая кнопка через `;`).\n"
            "Пример: `Наш сайт-https://example.com; FAQ-https://t.me/faq`",
            reply_markup=_skip_kb("skip_buttons"),
        )
    else:  # none
        await state.update_data(buttons=None)
        await _ask_audience(cb.message, state)

# --- Шаблонные inline‑кнопки ---
def _preset_buttons_kb() -> types.InlineKeyboardMarkup:
    kb = InlineKeyboardBuilder()
    for slug, title in PRESET_BUTTONS_TITLES.items():
        kb.button(text=title, callback_data=f"preset_btns:{slug}")
    return kb.as_markup()

@router.callback_query(Newsletter.buttons, IsAdmin(), F.data.startswith("preset_btns:"))
async def preset_buttons_selected(cb: types.CallbackQuery, state: FSMContext) -> None:
    await cb.answer()
    key = cb.data.removeprefix("preset_btns:")
    rows = PRESET_BUTTON_SETS.get(key, [])
    builder = InlineKeyboardBuilder()
    for row in rows:
        builder.row(*row)
    await state.update_data(buttons=builder.as_markup() if rows else None)
    await _ask_audience(cb.message, state)

# --- Ручной ввод inline‑кнопок ---
def _skip_kb(cb_data: str) -> types.InlineKeyboardMarkup:
    kb = InlineKeyboardBuilder()
    kb.button(text="Без кнопок", callback_data=cb_data)
    return kb.as_markup()

def _parse_buttons(text: str) -> list[list[types.InlineKeyboardButton]]:
    rows: list[list[types.InlineKeyboardButton]] = []
    for raw_btn in text.split(";"):
        raw_btn = raw_btn.strip()
        if not raw_btn:
            continue
        try:
            title, url = map(str.strip, raw_btn.split("-", 1))
        except ValueError:
            raise ValueError("Неверный формат. Пример: `Наш сайт-https://example.com; FAQ-https://t.me/faq`")
        rows.append([types.InlineKeyboardButton(text=title, url=url)])
    return rows

@router.callback_query(Newsletter.buttons, IsAdmin(), F.data == "skip_buttons")
async def skip_buttons(cb: types.CallbackQuery, state: FSMContext) -> None:
    await cb.answer()
    await state.update_data(buttons=None)
    await _ask_audience(cb.message, state)

@router.message(Newsletter.buttons, IsAdmin(), F.text)
async def receive_buttons(message: types.Message, state: FSMContext) -> None:
    try:
        rows = _parse_buttons(message.text)
    except ValueError as e:
        await message.answer(str(e))
        return

    builder = InlineKeyboardBuilder()
    for row in rows:
        builder.row(*row)
    await state.update_data(buttons=builder.as_markup())
    await _ask_audience(message, state)

# --- Аудитория ---
async def _ask_audience(sender: types.Message | types.CallbackQuery, state: FSMContext) -> None:
    builder = InlineKeyboardBuilder()
    for slug, title in CATEGORIES.items():
        builder.button(text=title, callback_data=f"aud:{slug}")
    builder = builder.adjust(1)
    await state.set_state(Newsletter.audience)

    if isinstance(sender, types.CallbackQuery):
        await sender.message.edit_text("👥 Кому отправить рассылку?",
                                       reply_markup=builder.as_markup())
    else:
        await sender.answer("👥 Кому отправить рассылку?", reply_markup=builder.as_markup())

@router.callback_query(Newsletter.audience, IsAdmin(), F.data.startswith("aud:"))
async def choose_audience(cb: types.CallbackQuery, state: FSMContext) -> None:
    await cb.answer()
    slug = cb.data.removeprefix("aud:")
    await state.update_data(audience=slug)

    data = await state.get_data()
    preview = await _send_preview(cb.message, data)
    await state.update_data(preview_id=preview.message_id)

    builder = InlineKeyboardBuilder()
    builder.button(text="✅ Отправить", callback_data="send_yes")
    builder.button(text="❌ Отмена", callback_data="send_no")

    await state.set_state(Newsletter.confirm)
    await cb.message.answer("Готово к отправке?", reply_markup=builder.as_markup())

async def _send_preview(reply_to: types.Message, data: dict) -> types.Message:
    kb = data.get("buttons")
    if media := data.get("media"):
        mtype = media["type"]
        file_id = media["file_id"]
        send = getattr(reply_to.bot, f"send_{mtype}")
        return await send(reply_to.chat.id, **{mtype: file_id}, caption=data["text"],
                           parse_mode=data.get("parse_mode"), reply_markup=kb)
    return await reply_to.answer(data["text"], parse_mode=data.get("parse_mode"), reply_markup=kb)

# --- Подтверждение и отправка ---

@router.callback_query(Newsletter.confirm, IsAdmin(), F.data == "send_no")
async def cancel(cb: types.CallbackQuery, state: FSMContext) -> None:
    await cb.answer("Отменено ✓")
    await state.clear()

@router.callback_query(Newsletter.confirm, IsAdmin(), F.data == "send_yes")
async def do_send(cb: types.CallbackQuery, state: FSMContext) -> None:
    await cb.answer()
    data = await state.get_data()
    await state.clear()

    slug: str = data["audience"]
    users = await get_users_by_category(slug)

    # Удалить/скрыть кнопки "Отправить" и "Отменить"
    try:
        # Найти сообщение с этими кнопками — это последнее в чате, после превью
        # Можно добавить отдельное сохранение message_id в стейте, если будет нужен 100% контроль
        await cb.message.edit_reply_markup(reply_markup=None)
    except Exception:
        pass

    status_msg = await cb.message.answer(
        f"Начинаю рассылку…\n"
        f"Всего пользователей: {len(users)}\n"
        "Отправка началась…"
    )

    kb = data.get("buttons")
    media = data.get("media")
    stats = {"sent": 0, "failed": 0}

    for idx, uid in enumerate(users, start=1):
        try:
            if media:
                mtype = media["type"]
                file_id = media["file_id"]
                send = getattr(cb.message.bot, f"send_{mtype}")
                await send(uid, **{mtype: file_id}, caption=data["text"], parse_mode=data.get("parse_mode"), reply_markup=kb)
            else:
                await cb.message.bot.send_message(uid, data["text"], parse_mode=data.get("parse_mode"), reply_markup=kb)
            stats["sent"] += 1
        except Exception:
            stats["failed"] += 1

        # Прогресс-отчёт каждые PROGRESS_STEP пользователей
        if idx % PROGRESS_STEP == 0 or idx == len(users):
            try:
                await status_msg.edit_text(
                    f"Всего пользователей: {len(users)}\n"
                    f"Успешно отправлено: {stats['sent']}\n"
                    f"Ошибок: {stats['failed']}\n"
                    f"Прогресс: {idx}/{len(users)}"
                )
            except Exception:
                pass

    await status_msg.edit_text(
        f"✅ Разослано: {stats['sent']}\n"
        f"⚠️ Ошибок: {stats['failed']}\n"
        f"Категория: {CATEGORIES.get(slug, slug)}\n"
        "Рассылка завершена."
    )
