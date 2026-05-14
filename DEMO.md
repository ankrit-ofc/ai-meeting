# Demo run sheet

## Pre-demo checklist (15 min before)

1. **Plug in the laptop.** Disable sleep/screensaver.
2. **Network:** confirm the venue Wi-Fi is reachable. The `fast` provider needs outbound HTTPS to `api.groq.com` and `api.anthropic.com`.
3. **API keys:** open `.env`, confirm `GROQ_API_KEY` and `ANTHROPIC_API_KEY` are filled and `PROVIDER=fast`.
4. **Pre-baked runs:** confirm at least one polished run already exists in `runs/`. Open the sidebar of `/app` and verify the title looks clean.
5. **Browser:** Chrome or Edge, full-screen, zoom 100%. Close other tabs. Open three tabs in this order:
   - `http://localhost:3000` (landing)
   - `http://localhost:3000/app` (upload screen)
   - `http://localhost:3000/app/run/<pre-baked-run-id>` (the wow shot)
6. **Audio output:** unmute and verify volume is reasonable. The audio player will autoplay when you click a citation.

## Launch order

```cmd
start-demo.bat
```

This opens 3 console windows (Ollama, backend, frontend). Wait until you see:

- backend: `Echo backend ready  |  provider = fast`
- frontend: `✓ Ready in <Xs>` and `http://localhost:3000`

Then click into each browser tab to warm caches.

## Demo flow (≈4 minutes)

1. **Landing (15s)** — pause on the headline. Hover the "Try the demo" CTA.
2. **Click "Try the demo" → upload screen (15s)** — show the two ingestion paths.
3. **Either** drop a tiny ~30s file *or* navigate via the sidebar to the pre-baked run. (Use pre-baked if Wi-Fi is unreliable.)
4. **Run view (90s)** — point at:
   - TL;DR card
   - Key concepts grid
   - One Mermaid diagram
   - Action items table with checkboxes
5. **Chat (60s)** — click a suggested chip ("What were the action items?"). Show streaming. Click a `[MM:SS]` citation — audio seeks and the player pulses.
6. **Global search (30s)** — sidebar → "Search across all runs". Ask one cross-session question. Point at the source links.
7. **Close**: return to landing tab. Headline + CTA. Done.

## If something breaks

| Symptom | Fix |
| --- | --- |
| Frontend won't reach backend | check that backend console says "ready"; confirm `frontend/.env.local` has `NEXT_PUBLIC_API_URL=http://localhost:8000` |
| Process job hangs at "transcribing" | Groq is rate-limited or down → in `.env` set `PROVIDER=local` and restart backend. Falls back to Whisper+Ollama, slower but works offline. |
| Mermaid diagram missing | reload the page; Mermaid renders on mount |
| Audio doesn't seek on citation click | the audio element must be in the DOM (right pane of run view); reload page |
| **Everything is on fire** | `start-fallback.bat` opens the original Gradio app on `http://localhost:7860`. Same backend, raw UI. Use this as the parachute. |

## Numbers you can quote on stage

- `whisper-large-v3` via Groq → ~real-time-x10 transcription for English audio
- `claude-haiku-4-5` for structured notes → typically <20s for a 10-min transcript
- RAG retrieval is local (sentence-transformers + Chroma) — your transcripts never leave the machine for embeddings
