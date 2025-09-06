import string
import secrets 
from aiogram import Router, F
from aiogram.types import Message, InlineKeyboardButton, FSInputFile
from aiogram.utils.keyboard import InlineKeyboardBuilder
from aiogram.fsm.context import FSMContext
from datetime import datetime

from bot.keyboards.inline import styles_menu_inline_keyboard, select_number_photos, share_keyboard, model_management_menu_keyboard
from bot.keyboards.reply import main_menu_kb_with_admin

from bot.database.postgresql.select import get_gender_model, get_btn_texts_by_gender, get_balance, get_referrer_stats
from bot.database.postgresql.insert import insert_referrer_data
from bot.database.postgresql.select import check_model_exists
from bot.handlers.command.start import start

from bot.utils.set_menu import set_menu
from bot.utils.states import GodModeState

from bot.message.models_msgs import model_management_menu_message
from bot.message.other_msgs import choice_style_image, buy_generation_message
from config import BONUS_FOR_REF

router = Router()


@router.message(F.text=="Стили")
async def styles(msg: Message, state: FSMContext):
    if await check_model_exists(msg.from_user.id) == False:
        await start(msg)
        return
    await set_menu(msg.from_user.id)

    gender = await get_gender_model(msg.from_user.id)
    promts_btn = await get_btn_texts_by_gender(gender)

    await msg.answer(
        text=choice_style_image,
        reply_markup=styles_menu_inline_keyboard(promts_btn)
    )


@router.message(F.text=="Генерации")
async def generations(msg: Message, state: FSMContext, userid: int|str = None):
    if await check_model_exists(msg.from_user.id) == False:
        await start(msg)
        return
    generation_balance = await get_balance(msg.from_user.id)
    if userid is not None:
        generation_balance = await get_balance(userid)
    await msg.answer(
        text=buy_generation_message.format(generation_balance=generation_balance),
        reply_markup=select_number_photos()
    )


@router.message(F.text=="Поддержка")
async def support(msg: Message, state: FSMContext):
    user_id = msg.from_user.id
    support_link = f"https://t.me/clickpicksupport?start=user_{user_id}"
    
    # Записываем обращение в поддержку
    from bot.database.postgresql.insert import insert_support_request
    await insert_support_request(
        userid=user_id,
        message_text=f"Обращение в поддержку от пользователя {user_id}",
        date=datetime.now()
    )
    
    await msg.answer(
        text=f"""
Если что-то пошло не так — пиши нам сюда: @clickpicksupport

💬 Просто опиши, что произошло.
📸 Если нужно — добавь скриншоты.

Так мы быстрее поймём, как помочь, и всё решим 🙌

<i>P.S. Если удобно — можешь переслать это сообщение, так мы сразу увидим твой ID</i>

ID: {user_id}
""",
        reply_markup=InlineKeyboardBuilder().add(
            InlineKeyboardButton(
                text="Написать в поддержку",
                url=support_link
            )
        ).as_markup()
    )


@router.message(F.text=="Бесплатные генерации 🎁")
@router.message(F.text=="Пригласить друга 🎁")
async def referrer_stats(msg: Message, state: FSMContext):
    alphabet = string.ascii_letters + string.digits
    link_id =  ''.join(secrets.choice(alphabet) for _ in range(7))
    await insert_referrer_data(
        userid=msg.from_user.id,
        link=link_id + "_ref",
        date=datetime.now()
    )

    stats = await get_referrer_stats(msg.from_user.id)

    await msg.answer(
        text=f"""
Приглашай друзей и получай <b>+{BONUS_FOR_REF}</b> генераций за каждую оплату по твоей ссылке!

🔗 Твоя реферальная ссылка:
https://t.me/clickpick_ai_bot?start={stats['link']}

Перешло по ссылке: <b>{stats['referral']}</b>
Оплатили доступ: <b>{stats['paid']}</b>

🎁 Получено генераций за приглашения: <b>{stats['generation']}</b>
""",
        reply_markup=share_keyboard(f"https://t.me/clickpick_ai_bot?start={stats['link']}"),
        disable_web_page_preview=True,
    )


@router.message(F.text=="Модели")
async def model_management(msg: Message, state: FSMContext):
    if await check_model_exists(msg.from_user.id) == False:
        await start(msg)
        return
    await msg.answer(
        text=model_management_menu_message,
        reply_markup=model_management_menu_keyboard()
    )


@router.message(F.text=="Формат")
async def settings_menu(msg: Message, state: FSMContext):
    if await check_model_exists(msg.from_user.id) == False:
        await start(msg)
        return
    
    from bot.utils.settings import get_user_aspect_ratio
    from bot.keyboards.inline import aspect_ratio_keyboard
    from bot.message.other_msgs import aspect_ratio_message
    
    current_ratio = await get_user_aspect_ratio(msg.from_user.id)
    
    await msg.answer_photo(
        photo=FSInputFile("/home/ClickPick/image/change.png"),
        caption=aspect_ratio_message,
        reply_markup=aspect_ratio_keyboard(current_ratio)
    )


@router.message(F.text=="Креатор PRO 🆕")
async def photo_editor_redirect(msg: Message, state: FSMContext):
    """Перенаправление в Креатор PRO"""
    from config import ADMIN
    
    
    from bot.handlers.message.photo_editor import photo_editor_menu
    await photo_editor_menu(msg, state)

@router.message(F.text=="🔧 Админка")
async def admin_panel(msg: Message, state: FSMContext):
    """Обработчик кнопки админки для администраторов"""
    from config import ADMIN
    from bot.keyboards.admin_keyboard import admin_main_keyboard
    
    if msg.from_user.id not in ADMIN:
        await msg.answer("❌ У вас нет доступа к админ-панели")
        return
    
    admin_menu_text = """
🔧 <b>Админ-панель</b>

Выберите действие:
"""
    
    await msg.answer(admin_menu_text, reply_markup=admin_main_keyboard())


