import asyncio
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
import uvicorn

from bot.admin import create_ad_link, add_advertisement, broadcast, upd_gen, reset_user
from bot.admin import admin_callbacks, test_support

from bot.handlers.callback import styles_menu, manual, gender_for_model, buy_generation, create_payment, choose_model, add_new_model, random_creation, broadcast_btn
from bot.handlers.command import start, create_model, donate
from bot.handlers.command.open_main_menu import router as open_main_menu
from bot.handlers.message import main_menu, god_mode, model_name
from bot.handlers.message.photo_editor import router as photo_editor

from bot.utils.scheduler import scheduler
from bot_settings import bot, dp

from webhook import yookassa_webhook, replicate_webhook, lavatop_webhook
from api import redirect_tg

from bot.handlers.callback.payment_choice import router as payment_choice
from bot.handlers.callback.settings import router as settings
from bot.handlers.callback.admin_callbacks import router as admin_callbacks_new

# Инициализация FastAPI приложения
app = FastAPI()

# Добавляем CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # Разрешаем все origins для webhook'ов
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/")
async def root():
    return {"message": "Bot API is running"}


@app.get("/test")
async def test_endpoint():
    return {"message": "Test endpoint is working"}


@app.post("/test")
async def test_post_endpoint(request: Request):
    """Тестовый POST endpoint для проверки"""
    import logging
    logger = logging.getLogger(__name__)
    
    body = await request.body()
    logger.info(f"Тестовый POST получен: {body[:200]}...")
    
    return {"message": "Test POST endpoint is working", "body_length": len(body)}


@app.middleware("http")
async def log_requests(request: Request, call_next):
    """Middleware для логирования всех запросов"""
    import logging
    logger = logging.getLogger(__name__)
    
    response = await call_next(request)
    
    return response


app.include_router(yookassa_webhook, prefix="/api/yookassa")
app.include_router(lavatop_webhook, prefix="/api/lava")
app.include_router(replicate_webhook)
app.include_router(redirect_tg)

async def run_bot():

    dp.include_routers(
        open_main_menu,
        start,
        admin_callbacks_new,  # Переместили выше, чтобы FSM обработчики регистрировались раньше
        add_advertisement,
        create_ad_link,
        broadcast, 
        upd_gen,
        reset_user,
        test_support,
        broadcast_btn,
        random_creation,
        model_name,
        add_new_model,
        choose_model,
        styles_menu,
        create_model,
        manual,
        gender_for_model,
        buy_generation,
        donate,
        create_payment,
        payment_choice,
        photo_editor,  # Добавляем роутер редактора фото
        god_mode,  # Переместили выше admin_callbacks
        admin_callbacks,  # Теперь после god_mode
        settings,
        main_menu,
    )
    if not scheduler.running:
        scheduler.start()
    
    await dp.start_polling(bot)

async def run_api():
    config = uvicorn.Config(
        app,
        host="0.0.0.0",
        port=8000,
        loop="asyncio",
        access_log=False
    )
    server = uvicorn.Server(config)
    await server.serve()

async def main():
    await asyncio.gather(
        run_api(),
        run_bot()
    )

if __name__ == "__main__":
    asyncio.run(main())
