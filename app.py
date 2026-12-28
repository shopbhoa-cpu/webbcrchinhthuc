import os, threading, time
import requests
from flask import Flask, jsonify, request, send_from_directory

UPSTREAM = os.environ["UPSTREAM"]  # link API của bạn, không kèm ?token=
app = Flask(__name__, static_folder=None)
cache, hits, lock = {}, {}, threading.Lock()

def limited(ip, now):
    with lock:
        if len(hits) > 5000:
            hits.clear()
        h = [t for t in hits.get(ip, []) if now - t < 60]
        h.append(now)
        hits[ip] = h
        return len(h) > 90

@app.get("/api/bcr")
def bcr():
    token = request.headers.get("Authorization", "").removeprefix("Bearer ").strip()
    if not token or len(token) > 200:
        return jsonify(error="Thiếu token"), 401
    now = time.time()
    ip = request.headers.get("X-Forwarded-For", request.remote_addr or "").split(",")[-1].strip()
    if limited(ip, now):
        return jsonify(error="Gọi quá nhanh"), 429
    old = cache.get(token)
    if old and now - old[0] < 2:
        return jsonify(old[1]), old[2]
    try:
        r = requests.get(UPSTREAM, params={"token": token}, timeout=60)
        if r.status_code in (401, 403):
            body, code = {"error": "Token sai hoặc hết hạn"}, 401
        else:
            r.raise_for_status()
            body, code = r.json(), 200
            if not isinstance(body, list):
                body, code = {"error": "Token sai hoặc hết hạn"}, 401
    except (requests.RequestException, ValueError):
        return jsonify(error="API đang lỗi, thử lại sau"), 502
    if len(cache) > 500:
        cache.clear()
    cache[token] = (now, body, code)
    return jsonify(body), code

@app.get("/")
def home():
    return send_from_directory("static", "index.html")

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", 5000)))
