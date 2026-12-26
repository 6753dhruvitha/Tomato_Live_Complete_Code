from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from app.database import get_db
from app.models import Order, OrderEvent
from app.schemas import SupportAsk
from app.security import require_roles

router=APIRouter(prefix="/api/support",tags=["AI support"])

@router.post("/ask")
def ask(body: SupportAsk, actor=Depends(require_roles("customer","admin")), db: Session=Depends(get_db)):
    order=db.get(Order,body.order_id)
    if not order: raise HTTPException(404,"Order not found")
    if actor["role"]=="customer" and order.customer_id!=actor["id"]: raise HTTPException(403,"Not your order")
    events=db.query(OrderEvent).filter(OrderEvent.order_id==order.id).order_by(OrderEvent.created_at.desc()).all()
    q=body.question.lower()
    if "late" in q or "delay" in q:
        reason="Insufficient event data to determine the delay reason."
        if order.status=="READY" and not order.assigned_rider_id: reason="No rider has been assigned yet."
        answer=f"Your order is currently {order.status}. Delay assessment: {reason}"
        classification=reason
    else:
        answer=f"Your order status is {order.status}. Payment status: {order.payment_status}."
        classification=None
    return {"answer":answer,"order_id":order.id,"status":order.status,"delay_reason":classification,
            "evidence_events":[e.event_type for e in events[:5]]}
