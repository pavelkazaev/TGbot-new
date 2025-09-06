import json
from fastapi import APIRouter, Request, BackgroundTasks
from bot.payments.event import handle_payment_event

router = APIRouter()

@router.post("/webhook")
async def yookassa_webhook(request: Request, background_tasks: BackgroundTasks):
    body = await request.body()
    data = json.loads(body.decode())

    # Добавляем фоновую задачу
    background_tasks.add_task(handle_payment_event, data)

    # Мгновенно возвращаем 200 OK
    return {"status": "ok"}


