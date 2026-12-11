import os, json, hmac, urllib.request, urllib.parse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

def request(url, data=None, headers=None):
    req = urllib.request.Request(url, data=data, headers=headers or {})
    with urllib.request.urlopen(req, timeout=20) as response:
        return json.load(response)

class Handler(BaseHTTPRequestHandler):
    def reply(self, status, data):
        body = json.dumps(data, ensure_ascii=False).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)
    def do_GET(self):
        if self.path == "/health":
            return self.reply(200, {"ok": True})
        if self.path != "/items":
            return self.reply(404, {"error": "not found"})
        secret = os.environ.get("SERVICE_TOKEN", "")
        if not secret or not hmac.compare_digest(self.headers.get("Authorization", "").encode(), ("Bearer " + secret).encode()):
            return self.reply(401, {"error": "unauthorized"})
        try:
            form = urllib.parse.urlencode({"grant_type":"client_credentials","client_id":os.environ["AVITO_CLIENT_ID"],"client_secret":os.environ["AVITO_CLIENT_SECRET"]}).encode()
            token = request("https://api.avito.ru/token", form, {"Content-Type":"application/x-www-form-urlencoded"})["access_token"]
            result = request("https://api.avito.ru/core/v1/items?per_page=100&page=1", headers={"Authorization":"Bearer "+token})
            self.reply(200, result)
        except Exception:
            self.reply(502, {"error":"Avito request failed or credentials missing"})
    def log_message(self, format, *args):
        pass

def startup_check():
    try:
        form = urllib.parse.urlencode({"grant_type":"client_credentials","client_id":os.environ["AVITO_CLIENT_ID"],"client_secret":os.environ["AVITO_CLIENT_SECRET"]}).encode()
        token = request("https://api.avito.ru/token", form, {"Content-Type":"application/x-www-form-urlencoded"})["access_token"]
        print("AVITO_AUTH_OK", flush=True)
        result = request("https://api.avito.ru/core/v1/items?per_page=100&page=1", headers={"Authorization":"Bearer "+token})
        print("AVITO_ITEMS_OK count="+str(len(result.get("resources", []))), flush=True)
    except urllib.error.HTTPError as e:
        print("AVITO_CHECK_HTTP_ERROR "+str(e.code), flush=True)
    except Exception as e:
        print("AVITO_CHECK_ERROR "+type(e).__name__, flush=True)

import threading
import urllib.error
threading.Thread(target=startup_check, daemon=True).start()

ThreadingHTTPServer(("0.0.0.0", int(os.environ.get("PORT","10000"))), Handler).serve_forever()
