from aiogram.fsm.state import StatesGroup, State

class PhotoUploadState(StatesGroup):
    waiting_for_photos = State()
    training_in_progress = State()


class GodModeState(StatesGroup):
    waiting_for_prompt = State()


class ModelSelection(StatesGroup):
    choosing = State()


class ModelName(StatesGroup):
    name = State()