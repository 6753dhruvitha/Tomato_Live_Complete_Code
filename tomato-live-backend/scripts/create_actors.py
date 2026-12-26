import requests
r=requests.post("http://localhost:8000/api/eval/actors",json={
 "riders":5,"restaurants":1,"customers":1,
 "near":{"lat":17.385,"lng":78.4867},"rider_capacity":2})
r.raise_for_status()
print(r.json())
