from aiogram import Router, F
from aiogram.types import CallbackQuery
from aiogram.fsm.context import FSMContext
from aiogram.exceptions import TelegramBadRequest

from bot.message.models_msgs import choose_model_message
from bot.database.postgresql.select import (
    get_user_models,
    get_active_model,
)
from bot.database.postgresql.update import update_model_active
from bot.keyboards.inline import list_models_keyboard
from bot.keyboards.inline_factory import ListModelsCallback


router = Router()


async def safe_edit(message, *, reply_markup):
    """Edit reply_markup ignoring «message is not modified» error."""
    try:
        await message.edit_reply_markup(reply_markup=reply_markup)
    except TelegramBadRequest as exc:  # nothing changed – игнорируем
        if "message is not modified" not in str(exc):
            raise


@router.callback_query(F.data == "choose_model")
async def choose_model(callback: CallbackQuery, state: FSMContext):
    """Открыть список моделей пользователя."""
    active_model: str | None = await get_active_model(callback.from_user.id)
    model_names, model_ids = await get_user_models(callback.from_user.id)

    await state.set_data(
        {
            "model_names": model_names,
            "model_ids": model_ids,
            "selected_model": active_model,
        }
    )

    await callback.message.answer(
        text=choose_model_message,
        reply_markup=list_models_keyboard(
            model_names,
            model_ids,
            selected_id=active_model,
        ),
    )
    await callback.answer()


@router.callback_query(ListModelsCallback.filter(F.action == "page"))
async def cb_page_models(
    callback: CallbackQuery,
    callback_data: ListModelsCallback,
    state: FSMContext,
):
    """Перелистывание страниц списка моделей."""
    data = await state.get_data()
    
    # Проверяем, есть ли необходимые данные в состоянии
    if "model_names" not in data or "model_ids" not in data:
        # Если данных нет, инициализируем состояние заново
        active_model: str | None = await get_active_model(callback.from_user.id)
        model_names, model_ids = await get_user_models(callback.from_user.id)
        
        await state.set_data(
            {
                "model_names": model_names,
                "model_ids": model_ids,
                "selected_model": active_model,
            }
        )
        data = await state.get_data()
    
    names: list[str] = data["model_names"]
    ids: list[str] = data["model_ids"]
    selected = data.get("selected_model")

    await safe_edit(
        callback.message,
        reply_markup=list_models_keyboard(
            names,
            ids,
            selected_id=selected,
            page=callback_data.value,
        ),
    )
    await callback.answer()


@router.callback_query(ListModelsCallback.filter(F.action == "select"))
async def cb_select_model(
    callback: CallbackQuery,
    callback_data: ListModelsCallback,
    state: FSMContext,
):
    """Выбор модели."""
    data = await state.get_data()
    
    # Проверяем, есть ли необходимые данные в состоянии
    if "model_names" not in data or "model_ids" not in data:
        # Если данных нет, инициализируем состояние заново
        active_model: str | None = await get_active_model(callback.from_user.id)
        model_names, model_ids = await get_user_models(callback.from_user.id)
        
        await state.set_data(
            {
                "model_names": model_names,
                "model_ids": model_ids,
                "selected_model": active_model,
            }
        )
        data = await state.get_data()
    
    names: list[str] = data["model_names"]
    ids: list[str] = data["model_ids"]
    current_id: str | None = data.get("selected_model")

    real_id: str = ids[callback_data.value]

    # если нажали на уже выбранную модель – отвечаем и выходим
    if real_id == current_id:
        await callback.answer("Эта модель уже выбрана")
        return

    # сохраняем выбор в FSM
    await state.update_data(selected_model=real_id)

    await safe_edit(
        callback.message,
        reply_markup=list_models_keyboard(
            names,
            ids,
            selected_id=real_id,
            page=callback_data.page or 0,
        ),
    )

    # обновляем статус активной модели в БД 
    await update_model_active(
        userid=callback.from_user.id, model=current_id, active=False
    )
    await update_model_active(
        userid=callback.from_user.id, model=real_id, active=True
    )

    await callback.answer("Модель выбрана ✅")
