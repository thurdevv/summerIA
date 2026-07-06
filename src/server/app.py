from __future__ import annotations

import asyncio
from pathlib import Path

from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from src.core.runtime import PortRuntime

WEB_DIR = Path(__file__).parent / "web"

app = FastAPI(title="Summer", docs_url=None, redoc_url=None)

# Singleton: o runtime mantém histórico, persona e workdir compartilhados entre
# todas as conexões WS. O lock evita corrupção quando múltiplas mensagens
# chegam concorrentemente (asyncio.to_thread + diferentes tabs/clientes).
runtime = PortRuntime()
_runtime_lock = asyncio.Lock()


@app.get("/")
async def root() -> FileResponse:
    return FileResponse(WEB_DIR / "index.html")


app.mount("/assets", StaticFiles(directory=WEB_DIR / "assets"), name="assets")


def _short_workdir(workdir: Path) -> str:
    home = Path.home()
    try:
        if workdir == home or home in workdir.parents:
            return "~/" + str(workdir.relative_to(home)).replace("\\", "/")
    except ValueError:
        pass
    return str(workdir)


def _persona_payload(p) -> dict:
    return {
        "id": p.id,
        "name": p.name,
        "description": p.description,
        "model": p.model,
    }


@app.websocket("/ws")
async def websocket_endpoint(websocket: WebSocket) -> None:
    await websocket.accept()

    async def send(payload: dict) -> None:
        await websocket.send_json(payload)

    await send(
        {
            "kind": "state",
            "workdir": _short_workdir(runtime.workdir),
            "workdir_full": str(runtime.workdir),
            "history_len": len(runtime.history),
            "persona": _persona_payload(runtime.current_persona()),
            "personas": [_persona_payload(p) for p in runtime.available_personas()],
        }
    )

    try:
        while True:
            data = await websocket.receive_json()
            kind = data.get("kind")

            if kind == "message":
                text = (data.get("text") or "").strip()
                if not text:
                    continue
                await send({"kind": "thinking"})
                async with _runtime_lock:
                    response = await asyncio.to_thread(runtime.run, text)
                await send({"kind": "response", "text": response})

            elif kind == "reset":
                async with _runtime_lock:
                    runtime.reset_history()
                await send({"kind": "reset_done"})

            elif kind == "set_persona":
                pid = (data.get("persona_id") or "").strip()
                if not pid:
                    await send({"kind": "error", "text": "persona_id ausente"})
                    continue
                async with _runtime_lock:
                    new = runtime.set_persona(pid)
                await send({
                    "kind": "persona_changed",
                    "persona": _persona_payload(new),
                })

            elif kind == "set_workdir":
                path = (data.get("path") or "").strip()
                if not path:
                    await send({"kind": "error", "text": "caminho vazio"})
                    continue
                try:
                    async with _runtime_lock:
                        new_dir = runtime.set_workdir(path)
                    await send(
                        {
                            "kind": "workdir_changed",
                            "workdir": _short_workdir(new_dir),
                            "workdir_full": str(new_dir),
                        }
                    )
                except Exception as e:
                    await send({"kind": "error", "text": f"erro ao mudar workdir: {e}"})

    except WebSocketDisconnect:
        return
