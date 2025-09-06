import json
import logging
from fastapi import APIRouter, Request, BackgroundTasks, HTTPException
from bot.payments.event import handle_lavatop_payment_event
from bot.utils.files import log_error_to_db

router = APIRouter()
logger = logging.getLogger(__name__)

@router.post("/webhook")
async def lavatop_webhook(request: Request, background_tasks: BackgroundTasks):
    """Обработчик webhook'а от Lavatop"""
    try:
        body = await request.body()
        
        if not body:
            return {"status": "ok", "message": "Empty body received"}
        
        try:
            data = json.loads(body.decode('utf-8'))
        except UnicodeDecodeError:
            try:
                data = json.loads(body.decode('latin-1'))
            except:
                raise HTTPException(status_code=400, detail="Invalid encoding")
        except json.JSONDecodeError as e:
            raise HTTPException(status_code=400, detail="Invalid JSON")
        
        # Проверяем обязательные поля
        if not data.get("eventType"):
            raise HTTPException(status_code=400, detail="Missing eventType")
        
        if not data.get("contractId"):
            raise HTTPException(status_code=400, detail="Missing contractId")

        # Добавляем фоновую задачу
        background_tasks.add_task(handle_lavatop_payment_event, data)

        return {"status": "ok", "message": "Webhook received and queued for processing"}
        
    except HTTPException:
        raise
    except Exception as e:
        await log_error_to_db(0, f"Unexpected error processing webhook: {e}", "lavatop_webhook.py/lavatop_webhook")
        raise HTTPException(status_code=500, detail="Internal server error")

@router.get("/webhook")
async def lavatop_webhook_get(request: Request):
    """Обработчик GET запросов к webhook (для проверки доступности)"""
    logger.info(f"Received GET request to webhook: {request.url}")
    return {"status": "ok", "message": "Lavatop webhook endpoint is available"}

@router.post("/")
async def lavatop_root(request: Request):
    """Обработчик POST запросов к корню Lavatop router"""
    logger.info(f"Received POST to Lavatop root: {request.url}")
    body = await request.body()
    logger.info(f"Body: {body[:200]}...")
    return {"status": "ok", "message": "POST to root received"} 