from datetime import datetime
import asyncio
from aiogram import Router, F, Bot
from aiogram.types import Message, InlineKeyboardButton, CallbackQuery
from aiogram.exceptions import TelegramBadRequest
from aiogram.utils.keyboard import InlineKeyboardBuilder
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import StatesGroup, State
from aiogram.filters import BaseFilter

from bot.database.postgresql.select import (
    get_user_photos, get_user_photos_count, get_user_photo_by_number,
    check_model_exists
)
from bot.database.postgresql.insert import insert_user_photo
from bot.database.postgresql.delete import delete_user_photo, delete_all_user_photos
from bot.handlers.command.start import start
from bot.database.postgresql.update import update_balance, renumber_user_photos
from bot.database.postgresql.select import get_balance
 

router = Router()
from bot.utils.middleware import AlbumMiddleware
router.message.middleware(AlbumMiddleware())

# Персональные блокировки загрузки, чтобы избежать гонок при нескольких сообщениях подряд
_user_upload_locks: dict[int, asyncio.Lock] = {}

def _get_user_lock(user_id: int) -> asyncio.Lock:
    lock = _user_upload_locks.get(user_id)
    if lock is None:
        lock = asyncio.Lock()
        _user_upload_locks[user_id] = lock
    return lock

class IsAdminFilter(BaseFilter):
    """Фильтр для проверки, является ли пользователь администратором"""
    async def __call__(self, message: Message) -> bool:
        from config import ADMIN
        return message.from_user.id in ADMIN

class IsAdminCallbackFilter(BaseFilter):
    """Фильтр для проверки, является ли пользователь администратором в callback"""
    async def __call__(self, callback: CallbackQuery) -> bool:
        from config import ADMIN
        return callback.from_user.id in ADMIN


@router.callback_query(F.data == "restart_creator_pro")
async def restart_creator(callback: CallbackQuery, state: FSMContext):
    """Скрыть кнопку и заново открыть Креатор PRO"""
    try:
        await callback.message.delete()
    except Exception:
        pass
    # Открываем меню Креатор PRO заново
    # Создаем объект-заглушку для Message
    msg_copy = type('MockMessage', (), {
        'from_user': callback.from_user,
        'answer': callback.message.answer
    })()
    await photo_editor_menu(msg_copy, state)

class PhotoEditorState(StatesGroup):
    waiting_for_input = State()


def _validate_prompt(prompt: str) -> tuple:
    """Простая валидация промпта."""
    if not prompt or not isinstance(prompt, str):
        return False, "Промпт не может быть пустым."
    prompt = prompt.strip()
    if not prompt:
        return False, "Промпт не может быть пустым."
    if len(prompt) > 2000:
        return False, "Промпт слишком длинный (максимум 2000 символов)."
    if len(prompt) > 10 and len(set(prompt)) < 3:
        return False, "Слишком много повторяющихся символов в промпте."
    return True, ""

@router.message(F.text=="Креатор PRO 🆕")
async def photo_editor_menu(msg: Message, state: FSMContext):
    """Главное меню редактора фото"""
    
    if await check_model_exists(msg.from_user.id) == False:
        await start(msg)
        return
    
    # Автоматически очищаем старые фото при входе в редактор
    old_photos = await get_user_photos(msg.from_user.id)
    if old_photos:
        await delete_all_user_photos(msg.from_user.id)
    
    # Сразу переходим в режим ожидания фото
    await state.set_state(PhotoEditorState.waiting_for_input)
    
    message_text = f"""
🎨 Добро пожаловать в Креатор PRO!

Здесь ты можешь легко редактировать свои фото с помощью ИИ:

<i>📸 Загрузи от 1 до 4 фотографий</i>  
<i>✍️ Опиши что нужно сделать</i>  
<i>⚡️ Получи результат за секунды</i>

🔥 Примеры возможностей:
• Объединить фото в коллаж
• Убрать/заменить фон  
• Изменить стиль на винтажный/современный
• Добавить эффекты и фильтры
• Улучшить качество изображения

💕 Парные фото и семейные снимки:
• Загрузи фото с любимым → "Перенесите нас в Париж"
• "Поставьте нашу семью на фон океана"
• "Сделайте романтический закат за нами"
• "Превратите в винтажную открытку"

🏠 Дизайн интерьера:
• Сфотай комнату → "Покажи современный дизайн"
• "Как будет смотреться в стиле лофт?"
• "Добавь растения и декор"

👤 Портреты и селфи:
• "Сделай профессиональное фото"
• "Измени прическу и макияж"
• "Добавь красивый фон"

🎨 Креативные эксперименты:
• "Сделай в стиле картины/мультика"
• "Добавь магические эффекты"
• "Преврати в постер фильма"

<blockquote>🤖💙 Наш ИИ-художник очень застенчивый и ранимый!
Он откажется работать, если увидит:
• Откровенные фото или намёки 🙈
• Детей без одежды (даже купальники)
• Агрессивный или неприятный контент</blockquote>

Но зато он обожает творить красоту и помогать воплощать самые смелые идеи! 🌟

Просто загружай до 4 фото и описывай свою идею — наш добрый волшебник ИИ воплотит её в жизнь! ✨🚀
"""
    
    await msg.answer(message_text, parse_mode="HTML")



@router.callback_query(F.data == "back_to_editor")
async def back_to_editor_menu(callback: CallbackQuery, state: FSMContext):
    """Возврат в главное меню редактора"""
    
    await state.clear()
    # Создаем новое сообщение вместо редактирования
    await callback.message.delete()
    
    # Создаем объект-заглушку для Message
    msg_copy = type('MockMessage', (), {
        'from_user': callback.from_user,
        'answer': callback.message.answer
    })()
    await photo_editor_menu(msg_copy, state)

@router.callback_query(F.data.startswith("delete_photo_"))
async def delete_single_photo(callback: CallbackQuery, state: FSMContext):
    """Удаление одного фото"""
    
    photo_number = int(callback.data.split("_")[-1])
    # Получаем данные фото ДО удаления, чтобы знать file_id
    current_photo = await get_user_photo_by_number(callback.from_user.id, photo_number)
    if not current_photo:
        await callback.answer("❌ Фото не найдено", show_alert=True)
        return
    file_id = current_photo.get("file_id")
    
    success = await delete_user_photo(callback.from_user.id, photo_number)
    
    if success:
        await callback.answer("✅ Фото удалено", show_alert=False)
        # Удаляем служебное сообщение бота с кнопкой
        try:
            await callback.message.delete()
        except Exception:
            pass
        # Удаляем исходное сообщение пользователя и confirm-сообщение только для ЭТОГО фото
        try:
            from bot_settings import bot as _bot
            data = await state.get_data()
            orig_map_by_file = dict(data.get("original_photo_msg_ids_by_file", {}))
            confirm_by_file = dict(data.get("confirm_msg_ids_by_file", {}))
            # Удаляем исходное сообщение пользователя
            orig_msg_id = orig_map_by_file.pop(file_id, None)
            if orig_msg_id:
                try:
                    await _bot.delete_message(chat_id=callback.message.chat.id, message_id=orig_msg_id)
                except Exception:
                    pass
            # Удаляем confirm-сообщение
            confirm_msg_id = confirm_by_file.pop(file_id, None)
            if confirm_msg_id:
                try:
                    await _bot.delete_message(chat_id=callback.message.chat.id, message_id=confirm_msg_id)
                except Exception:
                    pass
            await state.update_data(original_photo_msg_ids_by_file=orig_map_by_file, confirm_msg_ids_by_file=confirm_by_file)
        except Exception:
            pass
        # Пере-нумерация фото в БД и обновление локальной карты
        try:
            await renumber_user_photos(callback.from_user.id)
            # Обновляем подписи оставшихся confirm-сообщений в соответствии с новыми номерами
            from bot.database.postgresql.select import get_user_photos
            new_photos = await get_user_photos(callback.from_user.id)  # уже отсортированы
            # строим карту file_id -> новый номер
            new_number_by_file = {p["file_id"]: int(p["photo_number"]) for p in new_photos if isinstance(p, dict)}
            data = await state.get_data()
            confirm_by_file = dict(data.get("confirm_msg_ids_by_file", {}))
            from bot_settings import bot as _bot
            for f_id, mid in list(confirm_by_file.items()):
                new_num = new_number_by_file.get(f_id)
                if not new_num:
                    # это сообщение больше не актуально
                    try:
                        await _bot.delete_message(chat_id=callback.message.chat.id, message_id=mid)
                    except Exception:
                        pass
                    confirm_by_file.pop(f_id, None)
                    continue
                # обновляем текст и кнопку на новый номер
                try:
                    kb = InlineKeyboardBuilder()
                    kb.add(InlineKeyboardButton(text=f"🗑 Удалить фото {new_num}", callback_data=f"delete_photo_{new_num}"))
                    kb.adjust(1)
                    await _bot.edit_message_text(chat_id=callback.message.chat.id, message_id=mid, text=f"✅ Фото {new_num} загружено", reply_markup=kb.as_markup())
                except Exception:
                    pass
            await state.update_data(confirm_msg_ids_by_file=confirm_by_file)
        except Exception:
            pass
        # Обновляем статусное сообщение количества загруженных фото
        try:
            current_photos = await get_user_photos(callback.from_user.id)
            total_count = len(current_photos) if isinstance(current_photos, list) else 0
            status_text = f"✅ <b>{total_count} фото загружено</b>\n\n" + ("💡 Добавьте ещё фото или напишите промпт." if total_count < 4 else "💡 Теперь напишите промпт для обработки.")
            data = await state.get_data()
            status_id = data.get("upload_status_msg_id")
            from bot_settings import bot as _bot
            if status_id:
                try:
                    await _bot.delete_message(chat_id=callback.message.chat.id, message_id=status_id)
                except Exception:
                    pass
            new_status = await callback.message.answer(status_text)
            await state.update_data(upload_status_msg_id=new_status.message_id)
        except Exception:
            pass
    else:
        await callback.answer("❌ Ошибка при удалении", show_alert=True)

@router.callback_query(F.data == "delete_all_photos")
async def delete_all_photos(callback: CallbackQuery, state: FSMContext):
    """Удаление всех фото"""
    
    deleted_count = await delete_all_user_photos(callback.from_user.id)
    
    if deleted_count > 0:
        await callback.answer(f"✅ Удалено {deleted_count} фото", show_alert=True)
        await callback.message.delete()
    else:
        await callback.answer("❌ Нет фото для удаления", show_alert=True)

@router.callback_query(F.data == "process_photos")
async def start_photo_processing(callback: CallbackQuery, state: FSMContext):
    """Начинаем процесс обработки фото"""
    
    user_photos = await get_user_photos(callback.from_user.id)
    
    if not user_photos:
        await callback.answer("❌ Нет загруженных фото", show_alert=True)
        return
    
    await state.set_state(PhotoEditorState.waiting_for_input)
    
    # Кнопка "Назад"
    builder = InlineKeyboardBuilder()
    builder.add(InlineKeyboardButton(
        text="◀️ Назад в меню",
        callback_data="back_to_editor"
    ))
    await callback.message.edit_text(
        f"""
✨ <b>Обработка {len(user_photos)} фото</b>

💬 <b>Введите промпт для обработки:</b>

💡 Опишите подробно, что вы хотите изменить в ваших фотографиях.
""",
        reply_markup=builder.as_markup()
    )

# Обработчик быстрых промптов удалён по просьбе — оставляем только свободный ввод

@router.message(PhotoEditorState.waiting_for_input, ~F.media_group_id)
async def handle_input(msg: Message, state: FSMContext):
    """Обработка входящих сообщений (фото или промпт)"""
    
    if getattr(msg, 'media_group_id', None):
        # Если это альбом, ждём, что мидлварь соберёт его и вызовет групповой обработчик
        return
    
    # Проверяем, является ли сообщение пересланным
    if msg.forward_from or msg.forward_from_chat or msg.forward_sender_name:
        # Если это пересланное сообщение с фото, уведомляем пользователя
        if msg.photo:
            await msg.reply("""
📸 <b>Не пересылайте фото!</b>

Для загрузки фотографий в Креатор PRO:

✅ <b>Правильно:</b>
• Загрузите фото из галереи (до 4 штук)
• Или выберите несколько фото и отправьте альбомом

❌ <b>Неправильно:</b>
• Пересылка сообщений с фото
• Копирование фото из других чатов

💡 <b>Совет:</b> Откройте галерею и выберите нужные фото, затем отправьте их в этот чат.
""")
            return
    
    # Если нажаты кнопки главного меню — выходим из редактора и переключаемся
    main_menu_buttons = [
        "Стили", "Генерации", "Поддержка", "Настройки", "Модели", 
        "Пригласить друга 🎁", "Бесплатные генерации 🎁", "🔧 Админка",
        "Режим творца", "Формат", "Креатор PRO 🆕"
    ]
    if msg.text and msg.text in main_menu_buttons:
        await state.clear()
        # Переходим в соответствующий раздел
        if msg.text == "Стили":
            from bot.handlers.message.main_menu import styles
            await styles(msg, state)
            return
        if msg.text == "Генерации":
            from bot.handlers.message.main_menu import generations
            await generations(msg, state)
            return
        if msg.text == "Поддержка":
            from bot.handlers.message.main_menu import support
            await support(msg, state)
            return
        if msg.text == "Настройки":
            from bot.handlers.message.main_menu import settings_menu
            await settings_menu(msg, state)
            return
        if msg.text == "Модели":
            from bot.handlers.message.main_menu import model_management
            await model_management(msg, state)
            return
        if msg.text == "Пригласить друга 🎁":
            from bot.handlers.message.main_menu import referrer_stats
            await referrer_stats(msg, state)
            return
        if msg.text == "Бесплатные генерации 🎁":
            from bot.handlers.message.main_menu import referrer_stats
            await referrer_stats(msg, state)
            return
        if msg.text == "🔧 Админка":
            from bot.handlers.message.main_menu import admin_panel
            await admin_panel(msg, state)
            return
        if msg.text == "Режим творца":
            from bot.handlers.message.god_mode import god_mode_start
            await god_mode_start(msg, state)
            return
        if msg.text == "Формат":
            from bot.handlers.message.main_menu import settings_menu
            await settings_menu(msg, state)
            return
        if msg.text == "Креатор PRO 🆕":
            # Остаемся в редакторе, но перезапускаем его
            await photo_editor_menu(msg, state)
            return
    
    if msg.photo:
        # Обработка одиночного фото
        await handle_photo_upload(msg, state)
    elif msg.text:
        # Обработка введенного промпта
        await handle_prompt_input(msg, state)
    else:
        await msg.answer("❌ Пожалуйста, отправьте фотографию или введите промпт")

async def handle_photo_upload(msg: Message, state: FSMContext):
    """Обработка загруженных фото"""
    async with _get_user_lock(msg.from_user.id):
        # Получаем текущее количество загруженных фото
        photos_count = await get_user_photos_count(msg.from_user.id)
        
        if photos_count >= 4:
            # Удаляем старое статусное сообщение и отправляем новое, чтобы было внизу (без кнопок)
            try:
                from bot_settings import bot as _bot
                data = await state.get_data()
                status_id = data.get("upload_status_msg_id")
                if status_id:
                    try:
                        await _bot.delete_message(chat_id=msg.chat.id, message_id=status_id)
                    except Exception:
                        pass
                new_status = await msg.answer(
                    "❌ <b>Уже загружено 4 фото</b>\n\nУдалите ненужные фото или напишите промпт для обработки."
                )
                await state.update_data(upload_status_msg_id=new_status.message_id)
            except Exception:
                pass
            return
        
        # Получаем наибольшее качество фото
        photo = msg.photo[-1]
        
        # Проверяем, не загружено ли уже это фото
        try:
            existing_photos = await get_user_photos(msg.from_user.id)
            if isinstance(existing_photos, list) and any(p.get("photo_id") == photo.file_unique_id for p in existing_photos if isinstance(p, dict)):
                # Уже есть такое фото - просто обновляем статус
                total_count = await get_user_photos_count(msg.from_user.id)
                status_text = f"✅ <b>{total_count} фото загружено</b>\n\n" + ("💡 Добавьте ещё фото или напишите промпт." if total_count < 4 else "💡 Теперь напишите промпт для обработки.")
                from bot_settings import bot as _bot
                data = await state.get_data()
                status_id = data.get("upload_status_msg_id")
                if status_id:
                    try:
                        await _bot.delete_message(chat_id=msg.chat.id, message_id=status_id)
                    except Exception:
                        pass
                new_status = await msg.reply(status_text)
                await state.update_data(upload_status_msg_id=new_status.message_id)
                return
        except Exception:
            pass
        
        # Дополнительная защита: проверяем, не обрабатывается ли это фото прямо сейчас
        data = await state.get_data()
        processing_photos = set(data.get("processing_photos", []))
        if photo.file_unique_id in processing_photos:
            return
        
        # Проверяем, не было ли уже создано сообщение с кнопкой удаления для этого фото
        confirm_by_file = dict(data.get("confirm_msg_ids_by_file", {}))
        if photo.file_id in confirm_by_file:
            return
        
        # Добавляем фото в список обрабатываемых
        processing_photos.add(photo.file_unique_id)
        await state.update_data(processing_photos=list(processing_photos))
        
        # Сохраняем фото в базу данных с защитой от гонок нумерации (до 3 попыток)
        insert_ok = False
        photo_number = None
        for attempt in range(3):
            existing_photos = await get_user_photos(msg.from_user.id)
            used_numbers = set()
            if isinstance(existing_photos, list):
                for p in existing_photos:
                    if isinstance(p, dict) and 'photo_number' in p:
                        try:
                            used_numbers.add(int(p['photo_number']))
                        except Exception:
                            pass
            candidate = next((n for n in range(1, 5) if n not in used_numbers), (len(used_numbers) + 1))
            try:
                await insert_user_photo(
                    userid=msg.from_user.id,
                    photo_id=photo.file_unique_id,
                    file_id=photo.file_id,
                    photo_number=candidate,
                    date=datetime.now()
                )
                photo_number = candidate
                insert_ok = True
                # Проверяем количество фото после вставки
                new_count = await get_user_photos_count(msg.from_user.id)
                break
            except Exception as e:
                await asyncio.sleep(0.1)
                continue
        if not insert_ok:
            await msg.answer("❌ Не удалось сохранить фото. Попробуйте ещё раз.")
            return
        
        # Отправляем короткое сообщение о загрузке с кнопкой удаления (ответом на исходное фото)
        try:
            builder = InlineKeyboardBuilder()
            builder.add(InlineKeyboardButton(
                text=f"🗑 Удалить фото {photo_number}",
                callback_data=f"delete_photo_{photo_number}"
            ))
            builder.adjust(1)
            sent_msg = await msg.reply(
                text=f"✅ Фото {photo_number} загружено",
                reply_markup=builder.as_markup()
            )
            # Сохраняем id отправленного сообщения для последующего удаления при старте обработки
            data = await state.get_data()
            uploaded_ids = list(data.get("uploaded_msg_ids", []))
            uploaded_ids.append(sent_msg.message_id)
            # Привязываем confirm message к file_id и отмечаем уникальный id в сессии
            confirm_by_file = dict(data.get("confirm_msg_ids_by_file", {}))
            confirm_by_file[photo.file_id] = sent_msg.message_id
            session_uids = set(data.get("session_file_uids", []))
            session_uids.add(photo.file_unique_id)
            await state.update_data(uploaded_msg_ids=uploaded_ids, confirm_msg_ids_by_file=confirm_by_file, session_file_uids=list(session_uids))
        except Exception:
            pass
        
        # Перенумеровываем фото и обновляем тексты confirm-сообщений (на случай одновременных загрузок)
        try:
            await renumber_user_photos(msg.from_user.id)
            # Получаем новые номера по file_id
            current_photos = await get_user_photos(msg.from_user.id)
            new_number_by_file = {p["file_id"]: int(p["photo_number"]) for p in current_photos if isinstance(p, dict)}
            data = await state.get_data()
            confirm_by_file = dict(data.get("confirm_msg_ids_by_file", {}))
            from bot_settings import bot as _bot
            for f_id, mid in list(confirm_by_file.items()):
                new_num = new_number_by_file.get(f_id)
                if not new_num:
                    # Фото нет — сообщение больше не актуально
                    try:
                        await _bot.delete_message(chat_id=msg.chat.id, message_id=mid)
                    except Exception:
                        pass
                    confirm_by_file.pop(f_id, None)
                    continue
                # Обновляем текст и кнопку
                try:
                    kb = InlineKeyboardBuilder()
                    kb.add(InlineKeyboardButton(text=f"🗑 Удалить фото {new_num}", callback_data=f"delete_photo_{new_num}"))
                    kb.adjust(1)
                    await _bot.edit_message_text(chat_id=msg.chat.id, message_id=mid, text=f"✅ Фото {new_num} загружено", reply_markup=kb.as_markup())
                except Exception:
                    pass
            await state.update_data(confirm_msg_ids_by_file=confirm_by_file)
        except Exception:
            pass
        
        # Обновляем/создаем статусное сообщение о количестве загруженных фото (без кнопок)
        try:
            # Получаем актуальные фото и считаем
            current_photos = await get_user_photos(msg.from_user.id)
            total_count = len(current_photos) if isinstance(current_photos, list) else await get_user_photos_count(msg.from_user.id)
            status_text = f"✅ <b>{total_count} фото загружено</b>\n\n" + ("💡 Добавьте ещё фото или напишите промпт." if total_count < 4 else "💡 Теперь напишите промпт для обработки.")
            data = await state.get_data()
            status_id = data.get("upload_status_msg_id")
            # Всегда удаляем предыдущий статус и отправляем новый, чтобы он был внизу
            from bot_settings import bot as _bot
            if status_id:
                try:
                    await _bot.delete_message(chat_id=msg.chat.id, message_id=status_id)
                except Exception:
                    pass
            new_status = await msg.reply(status_text)
            await state.update_data(upload_status_msg_id=new_status.message_id)
        except Exception:
            pass
    # Получаем текущее количество загруженных фото
    photos_count = await get_user_photos_count(msg.from_user.id)
    
    if photos_count >= 4:
        # Удаляем старое статусное сообщение и отправляем новое, чтобы было внизу (без кнопок)
        try:
            from bot_settings import bot as _bot
            data = await state.get_data()
            status_id = data.get("upload_status_msg_id")
            if status_id:
                try:
                    await _bot.delete_message(chat_id=msg.chat.id, message_id=status_id)
                except Exception:
                    pass
            new_status = await msg.answer(
                "❌ <b>Уже загружено 4 фото</b>\n\nУдалите ненужные фото или напишите промпт для обработки."
            )
            await state.update_data(upload_status_msg_id=new_status.message_id)
        except Exception:
            pass
        return
    
    # Получаем наибольшее качество фото
    photo = msg.photo[-1]
    
    # Сохраняем фото в базу данных с защитой от гонок нумерации (до 3 попыток)
    insert_ok = False
    photo_number = None
    for _ in range(3):
        existing_photos = await get_user_photos(msg.from_user.id)
        used_numbers = set()
        if isinstance(existing_photos, list):
            for p in existing_photos:
                if isinstance(p, dict) and 'photo_number' in p:
                    try:
                        used_numbers.add(int(p['photo_number']))
                    except Exception:
                        pass
    # Сохраняем соответствие file_id -> исходный message_id пользователя
    try:
        data = await state.get_data()
        orig_by_file = dict(data.get("original_photo_msg_ids_by_file", {}))
        orig_by_file[photo.file_id] = msg.message_id
        await state.update_data(original_photo_msg_ids_by_file=orig_by_file)
    except Exception:
        pass
    

    # (Пере-нумерация выполняется только после удаления, чтобы не прыгали номера при добавлении)

    # Обновляем/создаем статусное сообщение о количестве загруженных фото (без кнопок)
    try:
        # Получаем актуальные фото и считаем
        current_photos = await get_user_photos(msg.from_user.id)
        total_count = len(current_photos) if isinstance(current_photos, list) else await get_user_photos_count(msg.from_user.id)
        status_text = f"✅ <b>{total_count} фото загружено</b>\n\n" + ("💡 Добавьте ещё фото или напишите промпт." if total_count < 4 else "💡 Теперь напишите промпт для обработки.")
        data = await state.get_data()
        status_id = data.get("upload_status_msg_id")
        # Всегда удаляем предыдущий статус и отправляем новый, чтобы он был внизу
        from bot_settings import bot as _bot
        if status_id:
            try:
                await _bot.delete_message(chat_id=msg.chat.id, message_id=status_id)
            except Exception:
                pass
        new_status = await msg.reply(status_text)
        await state.update_data(upload_status_msg_id=new_status.message_id)
    except Exception:
        pass
    
    # Очищаем список обрабатываемых фото
    try:
        data = await state.get_data()
        processing_photos = set(data.get("processing_photos", []))
        processing_photos.discard(photo.file_unique_id)
        await state.update_data(processing_photos=list(processing_photos))
    except Exception:
        pass

@router.message(PhotoEditorState.waiting_for_input, F.media_group_id)
async def handle_media_group_in_editor(msg: Message, album: list[Message], state: FSMContext, bot: Bot):
    """Обработка альбома фотографий (1-4 фото) в редакторе"""
    
    # Проверяем, что это действительно альбом (больше одного фото)
    if len(album) <= 1:
        # Если это одиночное фото с media_group_id, пропускаем обработку здесь
        # Оно будет обработано в handle_input
        return
    
    # Проверяем, что это не пересланные сообщения
    is_forwarded = any(
        getattr(m, 'forward_from', None) or 
        getattr(m, 'forward_from_chat', None) or 
        getattr(m, 'forward_sender_name', None) 
        for m in album
    )
    
    if is_forwarded:
        # Если это пересланные сообщения, уведомляем пользователя
        await msg.reply("""
📸 <b>Не пересылайте фото!</b>

Для загрузки фотографий в Креатор PRO:

✅ <b>Правильно:</b>
• Загрузите фото из галереи (до 4 штук)
• Или выберите несколько фото и отправьте альбомом

❌ <b>Неправильно:</b>
• Пересылка сообщений с фото
• Копирование фото из других чатов

💡 <b>Совет:</b> Откройте галерею и выберите нужные фото, затем отправьте их в этот чат.
""")
        return
    
    # Получаем текущее количество загруженных фото
    photos_count = await get_user_photos_count(msg.from_user.id)
    remaining_slots = max(0, 4 - photos_count)
    if remaining_slots == 0:
        # Обновляем статусное сообщение, чтобы оно было внизу, и сохраняем его id (без кнопок)
        try:
            from bot_settings import bot as _bot
            data = await state.get_data()
            status_id = data.get("upload_status_msg_id")
            if status_id:
                try:
                    await _bot.delete_message(chat_id=msg.chat.id, message_id=status_id)
                except Exception:
                    pass
            new_status = await msg.answer(
                "❌ <b>Уже загружено 4 фото</b>\n\nУдалите ненужные фото или напишите промпт для обработки."
            )
            await state.update_data(upload_status_msg_id=new_status.message_id)
        except Exception:
            pass
        return
    
    # Отбираем фото из альбома с дедупликацией по file_unique_id и исключением уже сохранённых
    photos_in_album: list = []  # (message, best_photo)
    for message in album:
        if message.photo:
            photos_in_album.append((message, message.photo[-1]))
    if not photos_in_album:
        await msg.answer("❌ В альбоме нет фотографий")
        return
    
    # Ограничиваем по оставшимся слотам
    # Дедупликация: исключаем повторы внутри альбома и уже сохранённые ранее
    try:
        existing_list = await get_user_photos(msg.from_user.id)
        existing_ids = set(p.get("photo_id") for p in existing_list) if isinstance(existing_list, list) else set()
    except Exception:
        existing_ids = set()
    seen_unique: set[str] = set()
    unique_batch: list = []
    for m, ph in photos_in_album:
        uid = getattr(ph, 'file_unique_id', None)
        if not uid:
            continue
        if uid in seen_unique:
            continue
        if uid in existing_ids:
            continue
        seen_unique.add(uid)
        unique_batch.append((m, ph))
    photos_in_album = unique_batch[:remaining_slots]
    if not photos_in_album:
        # Все фото оказались дублями — просто обновим статус
        try:
            total_count = await get_user_photos_count(msg.from_user.id)
            status_text = f"✅ <b>{total_count} фото загружено</b>\n\n" + ("💡 Добавьте ещё фото или напишите промпт." if total_count < 4 else "💡 Теперь напишите промпт для обработки.")
            data = await state.get_data()
            status_id = data.get("upload_status_msg_id")
            from bot_settings import bot as _bot
            if status_id:
                try:
                    await _bot.delete_message(chat_id=msg.chat.id, message_id=status_id)
                except Exception:
                    pass
            new_status = await msg.reply(status_text)
            await state.update_data(upload_status_msg_id=new_status.message_id)
        except Exception:
            pass
        return
    
    # Определяем свободные номера
    existing_photos = await get_user_photos(msg.from_user.id)
    used_numbers = set()
    if isinstance(existing_photos, list):
        for p in existing_photos:
            if isinstance(p, dict) and 'photo_number' in p:
                try:
                    used_numbers.add(int(p['photo_number']))
                except Exception:
                    pass
    free_numbers = [n for n in range(1, 5) if n not in used_numbers]
    
    # Сохраняем каждое фото с уникальным номером и отправляем короткое сообщение с кнопкой удаления
    saved = 0
    for idx, item in enumerate(photos_in_album):
        if not free_numbers:
            break
        photo_number = free_numbers.pop(0)
        m, tg_photo = item
        await insert_user_photo(
            userid=msg.from_user.id,
            photo_id=tg_photo.file_unique_id,
            file_id=tg_photo.file_id,
            photo_number=photo_number,
            date=datetime.now()
        )
        # Сохраняем соответствие file_id -> исходный message_id пользователя
        try:
            data = await state.get_data()
            orig_by_file = dict(data.get("original_photo_msg_ids_by_file", {}))
            confirm_by_file = dict(data.get("confirm_msg_ids_by_file", {}))
            orig_by_file[tg_photo.file_id] = m.message_id
            await state.update_data(original_photo_msg_ids_by_file=orig_by_file, confirm_msg_ids_by_file=confirm_by_file)
        except Exception:
            pass
        saved += 1
        builder = InlineKeyboardBuilder()
        builder.add(InlineKeyboardButton(
            text=f"🗑 Удалить фото {photo_number}",
            callback_data=f"delete_photo_{photo_number}"
        ))
        builder.adjust(1)
        # Для каждого фото из альбома отправляем короткое сообщение с кнопкой удаления (без пересылки фото)
        try:
            sent_msg = await m.reply(
                text=f"✅ Фото {photo_number} загружено",
                reply_markup=builder.as_markup()
            )
            data = await state.get_data()
            uploaded_ids = list(data.get("uploaded_msg_ids", []))
            uploaded_ids.append(sent_msg.message_id)
            # Привязываем confirm message к file_id
            confirm_by_file = dict(data.get("confirm_msg_ids_by_file", {}))
            confirm_by_file[tg_photo.file_id] = sent_msg.message_id
            await state.update_data(uploaded_msg_ids=uploaded_ids, confirm_msg_ids_by_file=confirm_by_file)
        except Exception:
            pass

    # (Пере-нумерация выполняется только после удаления)

    # Обновляем/создаем статусное сообщение о количестве загруженных фото (без кнопок)
    try:
        current_photos = await get_user_photos(msg.from_user.id)
        total_count = len(current_photos) if isinstance(current_photos, list) else await get_user_photos_count(msg.from_user.id)
        status_text = f"✅ <b>{total_count} фото загружено</b>\n\n" + ("💡 Добавьте ещё фото или напишите промпт." if total_count < 4 else "💡 Теперь напишите промпт для обработки.")
        data = await state.get_data()
        status_id = data.get("upload_status_msg_id")
        from bot_settings import bot as _bot
        if status_id:
            try:
                await _bot.delete_message(chat_id=msg.chat.id, message_id=status_id)
            except Exception:
                pass
        new_status = await msg.reply(status_text)
        await state.update_data(upload_status_msg_id=new_status.message_id)
    except Exception:
        pass

async def handle_prompt_input(msg: Message, state: FSMContext):
    """Обработка введенного промпта"""
    
    prompt = msg.text.strip()
    
    # Валидация промпта
    is_valid, error_message = _validate_prompt(prompt)
    if not is_valid:
        await msg.answer(f"❌ {error_message}")
        return
    
    user_photos = await get_user_photos(msg.from_user.id)
    
    if not user_photos:
        await msg.answer("❌ Нет загруженных фото для обработки")
        await state.clear()
        return
    
    # Проверяем структуру данных фото
    valid_photos = []
    for photo in user_photos:
        if isinstance(photo, dict) and 'file_id' in photo and 'photo_number' in photo:
            valid_photos.append(photo)
    
    if not valid_photos:
        await msg.answer("❌ Нет валидных фото для обработки")
        await state.clear()
        return
    
    # Удаляем последние сообщения с загруженными фото (превью с кнопкой)
    try:
        from bot_settings import bot as _bot
        data = await state.get_data()
        ids_to_delete = list(data.get("uploaded_msg_ids", []))
        for mid in ids_to_delete:
            try:
                await _bot.delete_message(chat_id=msg.chat.id, message_id=mid)
            except Exception as e:
                # Продолжаем удаление других сообщений, не прерываем процесс
                continue
        # НЕ удаляем оригинальные фото пользователя при генерации
        # Они остаются в чате для пользователя
        
        # Удаляем статусное сообщение о загрузке
        status_id = data.get("upload_status_msg_id")
        if status_id:
            try:
                await _bot.delete_message(chat_id=msg.chat.id, message_id=status_id)
            except Exception:
                pass
        # Очищаем сохранённые id
        await state.update_data(uploaded_msg_ids=[], upload_status_msg_id=None, original_photo_msg_ids_by_file={})
    except Exception:
        pass
    
    # Сообщаем пользователю о старте генерации и запоминаем сообщение для удаления
    progress_message_id = None
    try:
        progress_msg = await msg.answer("<i>⚡️ Генерация в работе…</i>")
        progress_message_id = progress_msg.message_id
        # Стартуем анимацию (точки)
        from bot_settings import bot as _bot
        await state.update_data(progress_stop=False)
        asyncio.create_task(animate_progress(_bot, msg.chat.id, progress_message_id, state))
    except Exception:
        progress_message_id = None
    
    # Обрабатываем фото через Nano Banana API
    await process_photos_with_nano_banana(msg.from_user.id, valid_photos, prompt, msg, progress_message_id, state)
    
    await state.clear()

async def process_photos_with_nano_banana(user_id: int, photos: list, prompt: str, msg: Message, progress_message_id: int | None = None, state: FSMContext | None = None):
    """Обработка фото через Nano Banana API"""
    import logging
    from bot.utils.nano_banana_api import NanoBananaAPI
    from bot_settings import bot
    from config import ADMIN
    
    # Создаем экземпляр API
    nano_banana = NanoBananaAPI()
    
    for i, photo in enumerate(photos):
        pass
    
    try:
        # Обрабатываем фотографии через реальный Nano Banana API
        # вызов API без лишнего логирования
        
        # Проверяем, что photos содержит правильную структуру
        for i, photo in enumerate(photos):
            if not isinstance(photo, dict):
                await msg.answer("❌ Ошибка формата данных фото")
                return
            if 'file_id' not in photo:
                await msg.answer("❌ Ошибка: фото не содержит file_id")
                return
        
        # все фото валидны — отправляем на обработку
        result_urls = await nano_banana.process_user_photos(photos, prompt, bot)
        
        if result_urls:
            # Берём только один результат вне зависимости от количества входных фото
            first_url = None
            if isinstance(result_urls, list) and len(result_urls) > 0:
                first_url = result_urls[0]
            elif isinstance(result_urls, str):
                first_url = result_urls
            if first_url:
                try:
                    # Останавливаем анимацию и удаляем сообщение о прогрессе
                    if state is not None:
                        try:
                            await state.update_data(progress_stop=True)
                        except Exception:
                            pass
                    if progress_message_id:
                        try:
                            from bot_settings import bot as _bot
                            await _bot.delete_message(chat_id=msg.chat.id, message_id=progress_message_id)
                        except Exception:
                            pass
                    await msg.answer_photo(
                        photo=first_url,
                        caption=f"📸 <a href=\"https://t.me/clickpick_ai_bot\">Сделано в КликПик</a>"
                    )
                    # Списываем 1 генерацию за успешный результат и показываем остаток
                    deducted = 0
                    try:
                        await update_balance(userid=user_id, amount=1, plus=False)
                        deducted = 1
                    except Exception:
                        deducted = 0
                    # Получаем актуальный баланс
                    try:
                        current_balance = await get_balance(user_id)
                    except Exception:
                        current_balance = None
                    # Кнопка перезапуска Креатор PRO (отправляем сообщением с инфо)
                    try:
                        info_text = "ℹ️ Списано: ⚡-{}{}.".format(
                            deducted,
                            "" if deducted in (0,1) else ""
                        )
                        if current_balance is not None:
                            info_text = f"ℹ️ Списано: ⚡-{deducted}. Остаток: ⚡{current_balance} генераций."
                        builder = InlineKeyboardBuilder()
                        builder.add(InlineKeyboardButton(
                            text="🔁 Начать заново",
                            callback_data="restart_creator_pro"
                        ))
                        builder.adjust(1)
                        await msg.answer(info_text, reply_markup=builder.as_markup())
                    except Exception:
                        pass
                except Exception as e:
                    await msg.answer("❌ Не удалось отправить результат")
                return
        else:
            # Останавливаем анимацию и удаляем сообщение о прогрессе при ошибке
            if state is not None:
                try:
                    await state.update_data(progress_stop=True)
                except Exception:
                    pass
            if progress_message_id:
                try:
                    from bot_settings import bot as _bot
                    await _bot.delete_message(chat_id=msg.chat.id, message_id=progress_message_id)
                except Exception:
                    pass
            
            # Единое сообщение об ошибке + кнопка перезапуска
            # Добавляем информацию о списании 0 и текущем остатке
            try:
                current_balance = await get_balance(user_id)
            except Exception:
                current_balance = None
            info_line = "ℹ️ Списано: ⚡0."
            if current_balance is not None:
                info_line = f"ℹ️ Списано: ⚡0. Остаток: ⚡{current_balance} генераций."
            text = f"❌ Не удалось обработать. Переформулируйте промпт (возможна цензура) или попробуйте другое фото.\n\n{info_line}"
            builder = InlineKeyboardBuilder()
            builder.add(InlineKeyboardButton(
                text="🔁 Начать заново",
                callback_data="restart_creator_pro"
            ))
            builder.adjust(1)
            await msg.answer(text, reply_markup=builder.as_markup())
            
    except Exception as e:
        import logging
        logger = logging.getLogger(__name__)
        logger.error(f"Ошибка при обработке фото: {e}")
        
        # Определяем тип ошибки для пользователя
        error_message = "❌ Произошла ошибка при обработке. Попробуйте позже."
        
        error_str = str(e).lower()
        if "timeout" in error_str or "timed out" in error_str:
            error_message = "❌ Превышено время ожидания. Попробуйте позже или используйте более простой промпт."
        elif "rate limit" in error_str or "quota" in error_str:
            error_message = "❌ Превышен лимит запросов. Попробуйте через несколько минут."
        elif "invalid" in error_str or "bad request" in error_str:
            error_message = "❌ Неверный запрос. Проверьте промпт и изображения. Попробуйте более простой промпт."
        elif "authentication" in error_str or "unauthorized" in error_str:
            error_message = "❌ Ошибка авторизации. Обратитесь в поддержку."
        elif "no image content found" in error_str:
            error_message = "❌ Запрос отклонён политикой безопасности. Переформулируйте промпт без запрещённых слов."
        elif "base64" in error_str:
            error_message = "❌ Проблема с загрузкой изображения. Попробуйте другое фото или повторите попытку позже."
        elif "replicate" in error_str:
            error_message = "❌ Ошибка API Replicate. Попробуйте позже."
        elif "nano" in error_str or "banana" in error_str:
            error_message = "❌ Ошибка Nano Banana API. Попробуйте позже."
        elif "prompt" in error_str and ("too long" in error_str or "length" in error_str):
            error_message = "❌ Промпт слишком длинный. Попробуйте более короткий и конкретный промпт."
        elif "image" in error_str and ("size" in error_str or "large" in error_str):
            error_message = "❌ Изображение слишком большое. Попробуйте загрузить фото меньшего размера."
        elif "unsupported" in error_str or "format" in error_str:
            error_message = "❌ Неподдерживаемый формат изображения. Попробуйте загрузить фото в формате JPG или PNG."
        
        # Останавливаем анимацию и удаляем сообщение о прогрессе при исключении
        if state is not None:
            try:
                await state.update_data(progress_stop=True)
            except Exception:
                pass
        if progress_message_id:
            try:
                from bot_settings import bot as _bot
                await _bot.delete_message(chat_id=msg.chat.id, message_id=progress_message_id)
            except Exception:
                pass
        # Единое сообщение об ошибке + кнопка перезапуска
        # Добавляем информацию о списании 0 и текущем остатке
        try:
            current_balance = await get_balance(user_id)
        except Exception:
            current_balance = None
        info_line = "ℹ️ Списано: ⚡0."
        if current_balance is not None:
            info_line = f"ℹ️ Списано: ⚡0. Остаток: ⚡{current_balance} генераций."
        text = f"{error_message}\n\n{info_line}"
        builder = InlineKeyboardBuilder()
        builder.add(InlineKeyboardButton(
            text="🔁 Начать заново",
            callback_data="restart_creator_pro"
        ))
        builder.adjust(1)
        await msg.answer(text, reply_markup=builder.as_markup())


async def animate_progress(bot: Bot, chat_id: int, message_id: int, state: FSMContext):
    """Анимирует сообщение прогресса: добавляет/убавляет точки."""
    frames = [
        "<i>⚡️ Генерация в работе…</i>",
        "<i>⚡️ Генерация в работе.</i>",
        "<i>⚡️ Генерация в работе..</i>",
        "<i>⚡️ Генерация в работе...</i>",
    ]
    idx = 0
    while True:
        try:
            data = await state.get_data()
            if data.get("progress_stop"):
                break
            text = frames[idx % len(frames)]
            try:
                await bot.edit_message_text(chat_id=chat_id, message_id=message_id, text=text)
            except TelegramBadRequest as exc:
                # Игнорируем «message is not modified» и заканчиваем при удалении
                if "message to edit not found" in str(exc).lower():
                    break
            except Exception:
                break
            idx += 1
            await asyncio.sleep(1.4)
        except Exception:
            break
