from aiogram.filters.callback_data import CallbackData


class BuyPhoto(CallbackData, prefix="buy_photo"):
    action: str  
    value: int  


class StyleMenuCallback(CallbackData, prefix="style_menu"):
    action: str  
    value: str | int | None = None 


class SettingsCallback(CallbackData, prefix="settings"):
    action: str  # "open", "select_ratio"
    value: str | None = None  # aspect_ratio value (безопасные символы)


class ListModelsCallback(CallbackData, prefix="model"):
    action: str        # "select" | "page"
    value: int         # индекс элемента или страницы
    page: int | None = None