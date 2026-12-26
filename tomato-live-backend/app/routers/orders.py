from fastapi import APIRouter, Depends, Header, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session
from app.database import get_db
from app.models import Order, Restaurant, OrderEvent, Rider
from app.schemas import OrderCreate, StatusUpdate
from app.security import require_roles
from app.services import enqueue_dispatch

router = APIRouter(prefix="/api", tags=["orders"])
ALLOWED = {
    "PLACED": {"ACCEPTED", "CANCELLED"},
    "ACCEPTED": {"READY", "CANCELLED"},
    "READY": {"PICKED_UP", "CANCELLED"},
    "PICKED_UP": {"DELIVERED"},
    "DELIVERED": set(), "CANCELLED": set()
}

def view(o):
    return {"id": o.id, "status": o.status, "total": o.total,
            "payment_status": o.payment_status, "assigned_rider_id": o.assigned_rider_id}

@router.post("/orders")
def create_order(body: OrderCreate, idempotency_key: str = Header(alias="Idempotency-Key"),
                 actor=Depends(require_roles("customer")), db: Session = Depends(get_db)):
    old = db.execute(select(Order).where(Order.customer_id == actor["id"],
                    Order.idempotency_key == idempotency_key)).scalar_one_or_none()
    if old:
        return view(old)
    if not db.get(Restaurant, body.restaurant_id):
        raise HTTPException(404, "Restaurant not found")
    order = Order(customer_id=actor["id"], restaurant_id=body.restaurant_id,
                  total=body.total, idempotency_key=idempotency_key)
    db.add(order)
    try:
        db.commit()
    except Exception:
        db.rollback()
        old = db.execute(select(Order).where(Order.customer_id == actor["id"],
                        Order.idempotency_key == idempotency_key)).scalar_one_or_none()
        if old:
            return view(old)
        raise
    db.refresh(order)
    return view(order)

@router.post("/orders/{order_id}/status")
def update_status(order_id: str, body: StatusUpdate,
                  actor=Depends(require_roles("restaurant", "admin", "rider")),
                  db: Session = Depends(get_db)):
    order = db.get(Order, order_id)
    if not order:
        raise HTTPException(404, "Order not found")
    if actor["role"] == "restaurant":
        restaurant = db.execute(select(Restaurant).where(
            Restaurant.id == order.restaurant_id, Restaurant.user_id == actor["id"]
        )).scalar_one_or_none()
        if not restaurant:
            raise HTTPException(403, "This order does not belong to your restaurant")
    if actor["role"] == "rider":
        rider = db.execute(select(Rider).where(Rider.user_id == actor["id"])).scalar_one_or_none()
        if not rider or order.assigned_rider_id != rider.id:
            raise HTTPException(403, "Order is not assigned to this rider")
        if body.status not in {"PICKED_UP", "DELIVERED"}:
            raise HTTPException(403, "Riders can only pick up or deliver assigned orders")
    if body.status not in ALLOWED[order.status]:
        raise HTTPException(409, f"Illegal transition {order.status} -> {body.status}")
    if body.status == "ACCEPTED" and order.payment_status != "SUCCEEDED":
        raise HTTPException(409, "Payment must succeed before order acceptance")
    order.status = body.status
    if body.status in {"DELIVERED", "CANCELLED"} and order.assigned_rider_id:
        rider = db.execute(select(Rider).where(Rider.id == order.assigned_rider_id).with_for_update()).scalar_one()
        rider.active_load = max(0, rider.active_load - 1)
    db.add(OrderEvent(order_id=order.id, event_type=body.status, payload="{}"))
    db.commit()
    if body.status == "READY":
        enqueue_dispatch(order.id)
    return view(order)

@router.get("/orders/{order_id}")
def get_order(order_id: str, actor=Depends(require_roles("customer", "restaurant", "rider", "admin")),
              db: Session = Depends(get_db)):
    order = db.get(Order, order_id)
    if not order:
        raise HTTPException(404, "Order not found")
    if actor["role"] == "customer" and order.customer_id != actor["id"]:
        raise HTTPException(403, "Not your order")
    if actor["role"] == "rider":
        rider = db.execute(select(Rider).where(Rider.user_id == actor["id"])).scalar_one_or_none()
        if not rider or order.assigned_rider_id != rider.id:
            raise HTTPException(403, "Order not assigned to you")
    if actor["role"] == "restaurant":
        restaurant = db.execute(select(Restaurant).where(
            Restaurant.id == order.restaurant_id, Restaurant.user_id == actor["id"]
        )).scalar_one_or_none()
        if not restaurant:
            raise HTTPException(403, "Not your restaurant order")
    return view(order)
