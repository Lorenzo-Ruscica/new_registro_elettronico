"""
Test login genitore - Basic Auth (utente:password) + mastercom nel body JSON
"""
import requests
import json
import sys
import base64
sys.stdout.reconfigure(encoding='utf-8')

BASE = "https://mp.registroelettronico.com/api/v3"
basic = base64.b64encode(b"370706:b24vhdmjsp").decode()

app_headers = {
    "User-Agent":   "it.mastertraining.genitori.app/2.2.0 Android",
    "Accept":       "application/json",
    "Authorization": f"Basic {basic}",
}

print("=== TEST Basic Auth + mastercom nel body ===")
body_variants = [
    {"mastercom": "agnelli-to"},
    {"mastercom_id": "agnelli-to"},
    {"scuola": "agnelli-to"},
    {"mastercom": "agnelli-to", "tipo": "genitore"},
    {"mastercom": "agnelli-to", "app": "it.mastertraining.genitori.app"},
    {"mastercom": "agnelli-to", "app_name": "it.mastertraining.genitori.app", "app_version": "2.2.0"},
    {},  # solo basic auth
]

for body in body_variants:
    h = {**app_headers, "Content-Type": "application/json"}
    r = requests.post(BASE + "/", json=body, headers=h, timeout=10)
    print(f"[{r.status_code}] body={body}")
    if r.status_code == 200:
        try:
            d = r.json()
            print(f"  --> JSON: {json.dumps(d, ensure_ascii=False)[:500]}")
        except:
            print(f"  --> Text: {r.text[:300]}")
    elif r.status_code != 500:
        print(f"  --> {r.text[:200]}")

print()
print("=== GET /api/v3/ con Basic Auth + query params ===")
for qs in ["", "?mastercom=agnelli-to", "?scuola=agnelli-to"]:
    r = requests.get(BASE + "/" + qs, headers=app_headers, timeout=8)
    print(f"[{r.status_code}] GET /{qs} -> {r.text[:200]}")

print()
print("=== TEST: endpoint /api/v3/ con Content-Type: form ===")
for body in [{"mastercom": "agnelli-to"}, {}]:
    h = {**app_headers, "Content-Type": "application/x-www-form-urlencoded"}
    r = requests.post(BASE + "/", data=body, headers=h, timeout=10)
    print(f"[{r.status_code}] form body={body} -> {r.text[:200]}")

print()
print("=== TEST token-based: aggiungi mastercom come query param ===")
r = requests.get(BASE + "/?mastercom=agnelli-to", headers=app_headers, timeout=8)
print(f"[{r.status_code}] GET /?mastercom=agnelli-to -> {r.text[:300]}")

print() 
print("=== TEST: /api/v3/<mastercom>/ ===")
for path in ["/agnelli-to/", "/scuole/agnelli-to/"]:
    for method in ["GET", "POST"]:
        h = {**app_headers} 
        if method == "POST": 
            h["Content-Type"] = "application/json"
            r = requests.post(BASE + path, json={}, headers=h, timeout=8)
        else:
            r = requests.get(BASE + path, headers=h, timeout=8)
        print(f"[{r.status_code}] {method} {path} -> {r.text[:200]}")
