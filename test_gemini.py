import requests
import json
import os

api_key = "AIzaSy..." # We don't have it.
url = "https://generativelanguage.googleapis.com/v1beta/models/gemini-1.5-flash:generateContent"
headers = {"Content-Type": "application/json"}
try:
    r = requests.post(url, headers=headers)
    print(r.status_code, r.text)
except Exception as e:
    print(e)
