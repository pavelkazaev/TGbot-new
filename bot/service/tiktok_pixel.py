import requests
import time
from testbot.config import TIKTOK_PIXEL_ID, TIKTOK_ACCESS_TOKEN

def send_tiktok_conversion(ttclid, event_type="CompletePayment", properties=None):
    url = "https://business-api.tiktok.com/open_api/v1.3/event/track/"
    payload = {
        "pixel_code": TIKTOK_PIXEL_ID,
        "event": event_type,
        "timestamp": int(time.time()),
        "ttclid": ttclid,
        "properties": properties or {}
    }
    headers = {
        "Access-Token": TIKTOK_ACCESS_TOKEN,
        "Content-Type": "application/json"
    }
    response = requests.post(url, json=payload, headers=headers)
    return response.json() 