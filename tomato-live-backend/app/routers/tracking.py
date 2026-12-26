import asyncio, json, time
from datetime import datetime, timezone
from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session
from app.database import get_db
from app.models import Order, Rider
from app.security import require_roles
from app.services import redis, distance_m

router=APIRouter(prefix="/api/orders",tags=["tracking"])

@router.get("/{order_id}/track")
async def track(order_id: str, actor=Depends(require_roles("customer","admin")), db: Session=Depends(get_db)):
    order=db.get(Order,order_id)
    if not order: raise HTTPException(404,"Order not found")
    if actor["role"]=="customer" and order.customer_id!=actor["id"]: raise HTTPException(403,"Not your order")
    async def stream():
        last=None
        while True:
            db.expire_all()
            o=db.get(Order,order_id)
            payload={"order_id":o.id,"status":o.status,"rider_location":None,"eta_minutes":None}
            if o.assigned_rider_id:
                rider=db.get(Rider,o.assigned_rider_id)
                if rider and rider.lat is not None:
                    payload["rider_location"]={"lat":rider.lat,"lng":rider.lng}
                    rest=__import__("app.models",fromlist=["Restaurant"]).Restaurant
                    restaurant=db.get(rest,o.restaurant_id)
                    if restaurant:
                        dist=distance_m(rider.lat,rider.lng,restaurant.lat,restaurant.lng)
                        payload["eta_minutes"]=max(1,round(dist/300))
            serialized=json.dumps(payload)
            if serialized!=last:
                yield f"event: tracking\ndata: {serialized}\n\n"; last=serialized
            else:
                yield ": heartbeat\n\n"
            await asyncio.sleep(5)
    return StreamingResponse(stream(),media_type="text/event-stream",headers={"Cache-Control":"no-cache","X-Accel-Buffering":"no"})
