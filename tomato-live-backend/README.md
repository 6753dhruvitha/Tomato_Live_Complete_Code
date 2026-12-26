# Tomato Live — Order Dispatch and Live Tracking Backend

A FastAPI backend starter implementing JWT roles, order state transitions, idempotent order creation, signed payment webhook, Redis GEO rider location, background RQ dispatch, rider offers, SSE tracking and database-grounded support responses.

## Quick start (Windows)

1. Install Docker Desktop and Git.
2. Copy `.env.example` to `.env` in this folder. Keep the evaluator webhook secret as `whsec_aiopen_r2_test`.
3. Open a terminal in this folder and run:

```powershell
docker compose up --build
```

4. Open http://localhost:8000/docs and http://localhost:8000/health.
5. The API and worker run as separate containers. PostgreSQL and Redis are separate services.

To stop: `Ctrl+C`, then `docker compose down`. To remove local database data too: `docker compose down -v` (this deletes the database volume).

## Evaluation actors

With `ENABLE_EVAL_ACTORS=true`, call:

```http
POST /api/eval/actors
Content-Type: application/json

{"riders":2,"restaurants":1,"customers":1,"near":{"lat":17.385,"lng":78.4867},"rider_capacity":2}
```

The returned tokens are JWT Bearer tokens. Save IDs and tokens for Postman requests.

## Create order

```http
POST /api/orders
Authorization: Bearer CUSTOMER_TOKEN
Idempotency-Key: demo-order-001
Content-Type: application/json

{"restaurant_id":"RESTAURANT_ID","total":45000}
```

`total` is in paise (₹450.00 = 45000). New orders have payment_status `PENDING`.

## Sign a payment webhook (PowerShell)

The HMAC is over `timestamp + "." + exact raw JSON body`. Use a small Python helper or test code to sign it. The configured test secret is `whsec_aiopen_r2_test`.

```python
import time, json, hmac, hashlib, requests
body = json.dumps({"id":"evt_demo_1","type":"payment.succeeded","data":{"order_id":"ORDER_ID","amount":45000}}, separators=(",",":"))
ts = str(int(time.time()))
sig = hmac.new(b"whsec_aiopen_r2_test", (ts+"."+body).encode(), hashlib.sha256).hexdigest()
requests.post("http://localhost:8000/api/payments/webhook",
    data=body, headers={"Content-Type":"application/json","X-Signature":f"t={ts},v1={sig}"})
```

After payment succeeds, restaurant can transition PLACED -> ACCEPTED -> READY. READY enqueues a dispatch job. Rider location should be posted first so the rider is in Redis GEO.

## Rider location

```http
POST /api/riders/RIDER_ID/location
Authorization: Bearer RIDER_TOKEN
Content-Type: application/json

{"lat":17.385,"lng":78.4867}
```

## Offers and acceptance

- `GET /api/riders/RIDER_ID/offers`
- `POST /api/riders/RIDER_ID/offers/OFFER_ID/accept`

## Tracking

`GET /api/orders/ORDER_ID/track` is an SSE stream. In browser clients, use EventSource with an authentication strategy appropriate to your client. Native EventSource cannot set arbitrary Authorization headers; use a fetch-based SSE client or a short-lived signed tracking token in production.

## Important limitations to address before production

This is a runnable assignment starter, not a certified production dispatch platform. Before production, add Alembic migrations, stronger database transaction locking/conditional updates for PostgreSQL race safety, offer expiry/retry scheduler, rider capacity decrement on delivery/cancellation, restaurant ownership checks, rate limiting, structured observability, road-network ETA, SSE broker fan-out, and load tests. The SQLite fallback is for simple local smoke tests only; use PostgreSQL for concurrency evaluation. Run the race tests against PostgreSQL.
