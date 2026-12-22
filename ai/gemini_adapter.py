"""Optional Gemini adapter (REST, stdlib urllib — no extra dependency).

Verified against official Gemini API docs (ai.google.dev):
  POST https://generativelanguage.googleapis.com/v1beta/models/
       gemini-2.5-flash:generateContent
  Header: x-goog-api-key: <key>   (never in the URL, never logged)
  Body: contents[].parts[].text + generationConfig JSON response mode.
  Response: candidates[0].content.parts[].text

Free-tier availability/quotas change over time and are NOT guaranteed;
quota (HTTP 429) and other errors are surfaced clearly. The model is
asked for plan JSON only — never executable code — and the result is
strictly validated before use.
"""
import json, socket, urllib.error, urllib.request
from .plan_validator import parse_plan_json
from .plan_schema import LIMITS

API_BASE = "https://generativelanguage.googleapis.com/v1beta"
DEFAULT_MODEL = "gemini-2.5-flash"

class GeminiError(Exception):
    def __init__(self, message, kind="error"):
        super().__init__(message)
        self.kind = kind  # quota | http | network | timeout | invalid | config

_SYSTEM = (
    "You convert a short prompt into ONE animation plan JSON object. "
    "Reply with JSON only, no markdown. Schema: {version:1, "
    "canvas:{width:720,height:1280,background:'#RRGGBB'}, fps:24, "
    "duration_frames:int<=720, characters:[{id,kind:'stickman'|'cartoon',"
    "x:0..1,y:0..1,scale:0.3..2.5}], actions:[{character_id,"
    "type:'idle'|'walk'|'run'|'jump'|'wave'|'fall'|'land'|'punch'|'point'|'sit',"
    "start_frame:int,duration_frames:int,direction:'left'|'right',"
    "intensity:0.1..1.5}], notes:string}. Actions must fit within "
    "duration_frames. No extra fields.")

class GeminiAdapter:
    name = "gemini"
    def __init__(self, api_key="", model=DEFAULT_MODEL, timeout=20,
                 proxy_url="", opener=None):
        self.api_key = api_key
        self.model = model or DEFAULT_MODEL
        self.timeout = timeout
        self.proxy_url = proxy_url
        self._opener = opener or urllib.request.urlopen
    def plan(self, prompt):
        text = (prompt or "").strip()
        if not text:
            raise GeminiError("Empty prompt", "config")
        if len(text) > LIMITS["max_prompt_chars"]:
            text = text[:LIMITS["max_prompt_chars"]]
        if self.proxy_url:
            url = self.proxy_url
            headers = {"Content-Type": "application/json"}
            body = {"prompt": text, "model": self.model}
        else:
            if not self.api_key:
                raise GeminiError(
                    "Gemini mode needs an API key (Settings) or a proxy URL. "
                    "Offline mode needs neither.", "config")
            url = f"{API_BASE}/models/{self.model}:generateContent"
            headers = {"Content-Type": "application/json",
                       "x-goog-api-key": self.api_key}
            body = {"contents": [{"parts": [{"text": _SYSTEM + "\nPrompt: " + text}]}],
                    "generationConfig": {"responseMimeType": "application/json",
                                         "maxOutputTokens": 2048,
                                         "temperature": 0.4}}
        request = urllib.request.Request(
            url, data=json.dumps(body).encode("utf-8"),
            headers=headers, method="POST")
        try:
            with self._opener(request, timeout=self.timeout) as response:
                raw = response.read(LIMITS["max_response_bytes"] + 1)
        except urllib.error.HTTPError as exc:
            if exc.code == 429:
                raise GeminiError("Gemini quota/rate limit reached (HTTP 429). "
                                  "Try later or use Offline mode.", "quota") from exc
            raise GeminiError(f"Gemini HTTP error {exc.code}.", "http") from exc
        except (socket.timeout, TimeoutError) as exc:
            raise GeminiError("Gemini request timed out.", "timeout") from exc
        except urllib.error.URLError as exc:
            raise GeminiError(f"Network error reaching Gemini: {exc.reason}",
                              "network") from exc
        if len(raw) > LIMITS["max_response_bytes"]:
            raise GeminiError("Gemini response too large.", "invalid")
        try:
            data = json.loads(raw.decode("utf-8"))
        except (ValueError, UnicodeDecodeError) as exc:
            raise GeminiError("Gemini returned non-JSON response.", "invalid") from exc
        if self.proxy_url:
            plan, errors = parse_plan_json(json.dumps(data.get("plan", data)))
        else:
            try:
                text_out = "".join(
                    part.get("text", "")
                    for part in data["candidates"][0]["content"]["parts"])
            except (KeyError, IndexError, TypeError) as exc:
                raise GeminiError("Gemini response had no plan text.",
                                  "invalid") from exc
            plan, errors = parse_plan_json(text_out)
        if errors:
            raise GeminiError("Gemini plan failed validation: "
                              + "; ".join(errors[:4]), "invalid")
        return plan
