from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from app.database import Base, engine
from app.routers import orders, riders, payments, support, eval, tracking

Base.metadata.create_all(bind=engine)
app=FastAPI(title="Tomato Live Backend",version="1.0.0",
            description="Order dispatch, rider location and live tracking API.")
app.include_router(orders.router)
app.include_router(riders.router)
app.include_router(payments.router)
app.include_router(support.router)
app.include_router(eval.router)
app.include_router(tracking.router)

@app.exception_handler(Exception)
async def common_error_handler(request: Request, exc: Exception):
    return JSONResponse(status_code=500,content={"error":{"code":"INTERNAL_ERROR","message":"Unexpected server error"}})

@app.get("/health")
def health(): return {"status":"ok"}
