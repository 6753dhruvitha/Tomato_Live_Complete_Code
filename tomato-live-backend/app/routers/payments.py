import hashlib, hmac, json, time
from fastapi import APIRouter, Request, Header, HTTPException
from sqlalchemy.orm import Session
from app.database import SessionLocal
from app.config import settings
from app.models import Order, PaymentEvent, OrderEvent

router=APIRouter(prefix="/api/payments",tags=["payments"])

@router.post("/webhook")
async def webhook(request: Request, x_signature: str | None = Header(default=None, alias="X-Signature")):
    raw=await request.body()
    if not x_signature: raise HTTPException(401,"Missing signature")
    try:
        parts=dict(x.split("=",1) for x in x_signature.split(","))
        ts=int(parts["t"]); supplied=parts["v1"]
        expected=hmac.new(settings.payment_webhook_secret.encode(),str(ts).encode()+b"."+raw,hashlib.sha256).hexdigest()
    except Exception: raise HTTPException(401,"Malformed signature")
    if abs(int(time.time())-ts)>300: raise HTTPException(401,"Stale webhook")
    if not hmac.compare_digest(expected,supplied): raise HTTPException(401,"Invalid signature")
    try: event=json.loads(raw)
    except Exception: raise HTTPException(400,"Invalid JSON")
    if event.get("type")!="payment.succeeded": raise HTTPException(400,"Unsupported event")
    data=event.get("data",{}); order_id=data.get("order_id"); amount=data.get("amount")
    db=SessionLocal()
    try:
        if db.get(PaymentEvent,event.get("id")): return {"received":True,"duplicate":True}
        order=db.get(Order,order_id)
        if not order: raise HTTPException(404,"Order not found")
        if int(amount)!=order.total: raise HTTPException(409,"Payment amount mismatch")
        db.add(PaymentEvent(id=event["id"],order_id=order.id,amount=int(amount),event_type=event["type"]))
        order.payment_status="SUCCEEDED"
        db.add(OrderEvent(order_id=order.id,event_type="PAYMENT_SUCCEEDED",payload="{}"))
        db.commit()
        return {"received":True,"duplicate":False}
    finally: db.close()
