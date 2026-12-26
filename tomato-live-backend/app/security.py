from datetime import datetime, timedelta, timezone
import jwt
from pwdlib import PasswordHash
from fastapi import Depends, HTTPException
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from app.config import settings

password_hash = PasswordHash.recommended()
bearer = HTTPBearer(auto_error=False)

def hash_password(password: str) -> str:
    return password_hash.hash(password)

def create_token(user_id: str, role: str) -> str:
    now = datetime.now(timezone.utc)
    return jwt.encode({"sub": user_id, "role": role, "iat": now,
                       "exp": now + timedelta(hours=8)},
                      settings.app_secret_key, algorithm="HS256")

def current_actor(creds: HTTPAuthorizationCredentials | None = Depends(bearer)):
    if not creds:
        raise HTTPException(401, "Bearer token required")
    try:
        data = jwt.decode(creds.credentials, settings.app_secret_key, algorithms=["HS256"])
        return {"id": data["sub"], "role": data["role"]}
    except Exception:
        raise HTTPException(401, "Invalid or expired token")

def require_roles(*roles):
    def dependency(actor=Depends(current_actor)):
        if actor["role"] not in roles:
            raise HTTPException(403, "Insufficient role")
        return actor
    return dependency
