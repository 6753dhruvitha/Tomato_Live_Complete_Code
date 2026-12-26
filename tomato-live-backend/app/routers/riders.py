from datetime import datetime, timezone
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session
from app.database import get_db
from app.models import Rider, Offer, Order, OrderEvent
from app.schemas import LocationPing
from app.security import require_roles
from app.services import save_location

router = APIRouter(prefix="/api/riders", tags=["riders"])

def utc(dt):
    return dt.replace(tzinfo=timezone.utc) if dt.tzinfo is None else dt.astimezone(timezone.utc)

@router.post("/{rider_id}/location")
def location(rider_id: str, body: LocationPing, actor=Depends(require_roles("rider")), db: Session=Depends(get_db)):
    rider = db.get(Rider, rider_id)
    if not rider or rider.user_id != actor["id"]:
        raise HTTPException(404, "Rider not found")
    rider.lat, rider.lng = body.lat, body.lng
    rider.is_online = True
    rider.last_seen_at = datetime.now(timezone.utc)
    db.commit()
    save_location(rider_id, body.lat, body.lng)
    return {"ok": True}

@router.get("/{rider_id}/offers")
def offers(rider_id: str, actor=Depends(require_roles("rider")), db: Session=Depends(get_db)):
    rider = db.get(Rider, rider_id)
    if not rider or rider.user_id != actor["id"]:
        raise HTTPException(404, "Rider not found")
    now = datetime.now(timezone.utc)
    rows = db.execute(select(Offer).where(Offer.rider_id == rider_id, Offer.status == "PENDING")).scalars().all()
    return {"offers": [{"offer_id": x.id, "order_id": x.order_id} for x in rows if utc(x.expires_at) > now]}

@router.post("/{rider_id}/offers/{offer_id}/accept")
def accept(rider_id: str, offer_id: str, actor=Depends(require_roles("rider")), db: Session=Depends(get_db)):
    rider = db.execute(select(Rider).where(Rider.id == rider_id).with_for_update()).scalar_one_or_none()
    if not rider or rider.user_id != actor["id"]:
        raise HTTPException(404, "Rider not found")
    offer = db.execute(select(Offer).where(Offer.id == offer_id).with_for_update()).scalar_one_or_none()
    if not offer or offer.rider_id != rider_id:
        raise HTTPException(404, "Offer not found")
    order = db.execute(select(Order).where(Order.id == offer.order_id).with_for_update()).scalar_one_or_none()
    now = datetime.now(timezone.utc)
    if offer.status != "PENDING" or utc(offer.expires_at) <= now:
        raise HTTPException(409, "Offer expired or no longer pending")
    if not order or order.status != "READY" or order.assigned_rider_id:
        raise HTTPException(409, "Order no longer available")
    if rider.active_load >= rider.capacity:
        raise HTTPException(409, "Rider capacity reached")
    rider.active_load += 1
    order.assigned_rider_id = rider_id
    offer.status = "ACCEPTED"
    db.add(OrderEvent(order_id=order.id, event_type="RIDER_ASSIGNED", payload='{"rider_id":"' + rider_id + '"}'))
    db.commit()
    return {"accepted": True, "order_id": order.id, "rider_id": rider_id}
