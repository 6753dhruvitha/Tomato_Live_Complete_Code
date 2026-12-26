from datetime import datetime, timezone
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session
from app.config import settings
from app.database import SessionLocal
from app.models import User, Rider, Restaurant
from app.security import create_token

router=APIRouter(prefix="/api/eval",tags=["evaluation hooks"])

class Near(BaseModel):
    lat: float
    lng: float
class ActorsRequest(BaseModel):
    riders: int = Field(ge=0,le=500)
    restaurants: int = Field(ge=0,le=100)
    customers: int = Field(ge=0,le=1000)
    near: Near
    rider_capacity: int = Field(default=2,ge=1,le=20)

@router.post("/actors")
def create_actors(body: ActorsRequest):
    if not settings.enable_eval_actors: raise HTTPException(404,"Evaluation hooks disabled")
    db=SessionLocal()
    try:
        out={"riders":[],"restaurants":[],"customers":[]}
        for i in range(body.riders):
            u=User(role="rider"); db.add(u); db.flush()
            r=Rider(user_id=u.id,capacity=body.rider_capacity,active_load=0,
                    is_online=True,lat=body.near.lat,lng=body.near.lng,last_seen_at=datetime.now(timezone.utc))
            db.add(r); db.flush()
            out["riders"].append({"id":r.id,"token":create_token(u.id,"rider"),"capacity":r.capacity})
        for i in range(body.restaurants):
            u=User(role="restaurant"); db.add(u); db.flush()
            r=Restaurant(user_id=u.id,lat=body.near.lat,lng=body.near.lng); db.add(r); db.flush()
            out["restaurants"].append({"id":r.id,"token":create_token(u.id,"restaurant")})
        for i in range(body.customers):
            u=User(role="customer"); db.add(u); db.flush()
            out["customers"].append({"id":u.id,"token":create_token(u.id,"customer")})
        db.commit()
        return out
    finally: db.close()
