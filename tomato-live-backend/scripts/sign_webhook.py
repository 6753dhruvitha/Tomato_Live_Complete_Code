import time, json, hmac, hashlib, requests, sys
order_id=sys.argv[1]
amount=int(sys.argv[2])
body=json.dumps({"id":"evt_local_"+str(int(time.time())),"type":"payment.succeeded",
                 "data":{"order_id":order_id,"amount":amount}},separators=(",",":"))
ts=str(int(time.time()))
signature=hmac.new(b"whsec_aiopen_r2_test",(ts+"."+body).encode(),hashlib.sha256).hexdigest()
r=requests.post("http://localhost:8000/api/payments/webhook",data=body,
                headers={"Content-Type":"application/json","X-Signature":f"t={ts},v1={signature}"})
print(r.status_code,r.text)
