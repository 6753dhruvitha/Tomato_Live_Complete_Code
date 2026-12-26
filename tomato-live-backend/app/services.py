import math, time
from datetime import datetime, timezone, timedelta
from sqlalchemy import select
from redis import Redis
from rq import Queue
from app.config import settings
from app.database import SessionLocal
from app.models import Order, Rider, Restaurant, Offer

redis = Redis.from_url(settings.redis_url, decode_responses=True)
queue = Queue("dispatch", connection=redis)

def enqueue_dispatch(order_id: str):
    queue.enqueue("app.services.dispatch_order", order_id, job_timeout=120)

def save_location(rider_id: str, lat: float, lng: float):
    # Redis GEO argument order is longitude, latitude, member.
    redis.geoadd("riders:geo", [(lng, lat, rider_id)])
    redis.set(f"rider:{rider_id}:last_seen", int(time.time()), ex=180)

def distance_m(lat1, lng1, lat2, lng2):
    radius = 6371000
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp, dl = math.radians(lat2-lat1), math.radians(lng2-lng1)
    a = math.sin(dp/2)**2 + math.cos(p1)*math.cos(p2)*math.sin(dl/2)**2
    return 2*radius*math.asin(math.sqrt(a))

def _utc(dt):
    return dt.replace(tzinfo=timezone.utc) if dt.tzinfo is None else dt.astimezone(timezone.utc)

def dispatch_order(order_id: str):
    # PostgreSQL row lock serializes dispatch attempts for one order.
    db = SessionLocal()
    try:
        order = db.execute(select(Order).where(Order.id == order_id).with_for_update()).scalar_one_or_none()
        if not order or order.status != "READY" or order.assigned_rider_id:
            db.rollback()
            return
        restaurant = db.get(Restaurant, order.restaurant_id)
        candidates = redis.geosearch(
            "riders:geo", longitude=restaurant.lng, latitude=restaurant.lat,
            radius=settings.dispatch_radius_meters, unit="m", sort="ASC", count=100
        )
        previously_offered = set(db.execute(
            select(Offer.rider_id).where(Offer.order_id == order_id)
        ).scalars().all())
        for rider_id in candidates:
            if rider_id in previously_offered:
                continue
            rider = db.execute(select(Rider).where(Rider.id == rider_id).with_for_update()).scalar_one_or_none()
            if not rider or not rider.is_online or not rider.last_seen_at:
                continue
            if (datetime.now(timezone.utc) - _utc(rider.last_seen_at)).total_seconds() > settings.rider_offline_seconds:
                continue
            if rider.active_load >= rider.capacity:
                continue
            offer = Offer(
                order_id=order_id, rider_id=rider_id, status="PENDING",
                expires_at=datetime.now(timezone.utc) + timedelta(seconds=settings.offer_ttl_seconds)
            )
            db.add(offer)
            db.commit()
            queue.enqueue_in(
                timedelta(seconds=settings.offer_ttl_seconds),
                "app.services.expire_offer", offer.id, job_timeout=60
            )
            return
        db.rollback()
    finally:
        db.close()

def expire_offer(offer_id: str):
    db = SessionLocal()
    order_id = None
    try:
        offer = db.execute(select(Offer).where(Offer.id == offer_id).with_for_update()).scalar_one_or_none()
        if not offer or offer.status != "PENDING":
            return
        if _utc(offer.expires_at) > datetime.now(timezone.utc):
            return
        offer.status = "EXPIRED"
        order_id = offer.order_id
        db.commit()
    finally:
        db.close()
    if order_id:
        dispatch_order(order_id)
