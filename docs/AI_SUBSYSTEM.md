# AI subsystem (v0.4.0)

## Architecture
```
Prompt -> AIRouter -> OfflinePlanner (default) ----+
                   -> GeminiAdapter (optional) -----+-> validated Plan JSON
                   -> LocalModelAdapter (future) ---+        |
                                              plan_adapter -> procedural
                                              clips / baked keyframes ->
                                              timeline -> preview/export
```
Core animation never depends on AI, network, or API keys.

## Offline planner (default)
Deterministic keyword rules -> sequential actions (idle, walk, run,
jump, wave, fall, land, punch, point, sit), direction/intensity/color
hints, safe default (idle+wave) for unknown prompts. Runs instantly on
a background thread in the UI; no model download.

## Plan contract
Versioned JSON (ai/plan_schema.py, JSON Schema included) with a strict
validator (ai/plan_validator.py): supported actions, character IDs,
normalized coordinates, fps whitelist, duration/count/size limits,
color format, unknown-field rejection. Plans are data only.

## Gemini (optional)
- Model: `gemini-2.5-flash` (configurable), REST
  `POST generativelanguage.googleapis.com/v1beta/models/{model}:generateContent`
  with `x-goog-api-key` header, JSON response mode, 20s timeout,
  2048-token output cap, 64KB response cap. Verified against official
  Gemini API documentation (ai.google.dev) at implementation time.
- Free-tier quotas change and are not guaranteed. HTTP 429, timeouts,
  network and invalid-JSON errors are surfaced; with fallback enabled
  the router uses the offline planner and **says so** — fallback output
  is never presented as Gemini output.
- The model returns plan JSON only, never code; output is validated.

## API-key security
- Preferred production design: a small backend proxy holds the key,
  enforces size/rate limits and auth; the app calls the proxy
  (`proxy_url` setting / POCKET_AI_PROXY_URL). No key in the APK.
- Local development: `GEMINI_API_KEY` env var or the app-private
  `ai_config.json` (chmod 600 where supported). `.env.example` has
  placeholders only; `.env`/`ai_config.json` are gitignored.
- User-supplied key in the app: possible, but a key inside an APK can
  be extracted — treat it as a personal, revocable, quota-limited key.
- Keys are never logged and never placed in URLs.

## Local model (future, NOT implemented)
Adapter interface exists (`LocalModelAdapter.plan/status/is_configured`)
and reports "not configured". Candidate: Qwen2.5-0.5B-Instruct GGUF
Q4_K_M (~400MB optional download, not bundled) via llama.cpp Android
NDK integration (arm64-v8a). No claim of local inference until runtime,
memory, latency and quality are measured on a real device. The model
must never load at startup; only on explicit user enable.

## Performance
Prompt cap 500 chars, plan caps (<=4 characters, <=24 actions, <=720
frames), planning on a background thread, no startup model loading,
offline path is pure Python rules (milliseconds).

## Setup
- Offline: nothing. Type a prompt in the AI panel, tap Generate.
- Gemini dev: set GEMINI_API_KEY or edit ai_config.json in the app data
  dir: {"mode":"gemini","gemini_api_key":"...","fallback_to_offline":true}
- Headless: `python main.py --prompt "run then jump and wave" --export out.mp4`
