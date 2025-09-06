import logging
import sys
from fastapi import APIRouter, Request
from fastapi.responses import RedirectResponse



logger = logging.getLogger("redirect_tg")
logger.setLevel(logging.INFO)                    
if not logger.handlers:                          
    _h = logging.StreamHandler(stream=sys.stdout)
    _h.setFormatter(logging.Formatter(
        "[%(asctime)s] [%(levelname)s] %(message)s"))
    logger.addHandler(_h)


router = APIRouter()


@router.get("/tt_redirect")
async def tt_redirect(request: Request):
    ttclid = request.query_params.get("ttclid", "")
    tt_test_id = request.query_params.get("tt_test_id", "")
    if ttclid:
        deeplink = f"tg://resolve?domain=clickpick_ai_bot&start=ttclid_{ttclid}"
    elif tt_test_id:
        deeplink = f"tg://resolve?domain=clickpick_ai_bot&start=tt_test_id_{tt_test_id}"
    else:
        deeplink = "tg://resolve?domain=clickpick_ai_bot"
    logger.info(f"Перенаправление на {deeplink}")
    return RedirectResponse(url=deeplink)

