from aiogram import Router
from aiogram.types import Message
from aiogram.fsm.context import FSMContext

from bot.message.models_msgs import choose_gender_for_new_model
from bot.database.redis.redis_storage import set_user_data
from bot.keyboards.inline import choice_gender_for_model

from bot.utils.states import ModelName

router = Router()


@router.message(ModelName.name)
async def process_model_name(msg: Message, state: FSMContext):
    model_name: str = msg.text.strip()
    if len(model_name) > 42:
        await msg.answer("Имя модели должно быть не длиннее 42 символов")
        await state.set_state(ModelName.name)
        return
    
    await set_user_data(
        key=msg.from_user.id,
        field="model_name",
        value=model_name,
        ex=None
    )

    await msg.answer(
        text=choose_gender_for_new_model,
        reply_markup=choice_gender_for_model()
    )

    await state.clear()