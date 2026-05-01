import os
import json
import asyncio
import shutil
from urllib.parse import urlparse
from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
from pydantic import BaseModel
from dotenv import load_dotenv

from agent.graph import build_graph
from utils import vectorstore

load_dotenv()
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY") or os.getenv("GOOGLE_API_KEY")
GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-2.5-flash-lite")
ENABLE_VECTOR_INDEX = os.getenv("ENABLE_VECTOR_INDEX", "false").lower() in {"1", "true", "yes", "on"}

app = FastAPI(title="Codebase Onboarding Agent")
GRAPH = build_graph()

# Ensure static dir exists
os.makedirs("static", exist_ok=True)

# Mount static files
app.mount("/static", StaticFiles(directory="static"), name="static")

@app.get("/")
def read_root():
    return FileResponse("static/index.html")


@app.get("/healthz")
def healthz():
    return {
        "status": "ok",
        "provider": "gemini",
        "model": GEMINI_MODEL,
        "vector_indexing": ENABLE_VECTOR_INDEX,
    }


def normalize_repo_url(repo_url: str) -> str:
    parsed = urlparse(repo_url.strip())
    if parsed.scheme not in {"http", "https"}:
        raise ValueError("Repository URL must start with http:// or https://")
    if parsed.netloc.lower() not in {"github.com", "www.github.com"}:
        raise ValueError("Only public GitHub repository URLs are supported right now.")

    parts = [part for part in parsed.path.split("/") if part]
    if len(parts) < 2:
        raise ValueError("Repository URL must include both the owner and repository name.")

    owner, repo = parts[0], parts[1].replace(".git", "")
    return f"https://github.com/{owner}/{repo}.git"

@app.websocket("/ws/analyze")
async def websocket_endpoint(websocket: WebSocket):
    await websocket.accept()
    if not GEMINI_API_KEY:
        await websocket.send_json({"type": "error", "message": "No GEMINI_API_KEY found in .env file."})
        await websocket.close()
        return

    try:
        data = await websocket.receive_text()
        request_data = json.loads(data)
        raw_repo_url = request_data.get("repo_url")
        
        if not raw_repo_url:
            await websocket.send_json({"type": "error", "message": "Empty repo URL"})
            await websocket.close()
            return

        try:
            repo_url = normalize_repo_url(raw_repo_url)
        except ValueError as exc:
            await websocket.send_json({"type": "error", "message": str(exc)})
            await websocket.close()
            return

        repo_name = repo_url.rstrip("/").split("/")[-1].replace(".git", "")
        
        initial_state = {
            "repo_url": repo_url,
            "repo_name": repo_name,
            "api_key": GEMINI_API_KEY
        }
        
        final_state = {}
        async for output in GRAPH.astream(initial_state):
            for node_name, updates in output.items():
                if updates.get('error'):
                    await websocket.send_json({"type": "error", "message": updates['error']})
                    await websocket.close()
                    return
                    
                await websocket.send_json({
                    "type": "progress", 
                    "node": node_name,
                    "message": f"Completed {node_name}"
                })
                final_state.update(updates)

        # Build a JSON-safe state to send to the frontend
        # (metrics dict is always JSON-safe, but tech_stack might have issues)
        safe_state = {}
        for key in ['report', 'entry_points', 'module_summaries', 'data_flow', 'caveats', 'metrics']:
            if key in final_state:
                safe_state[key] = final_state[key]
        
        # Tech stack needs special handling
        if 'tech_stack' in final_state:
            ts = final_state['tech_stack']
            if isinstance(ts, dict):
                safe_state['tech_stack'] = ts
            else:
                safe_state['tech_stack'] = {'raw': str(ts)}
        
        # Include repo_name for search
        safe_state['repo_name'] = repo_name
        safe_state['search_enabled'] = ENABLE_VECTOR_INDEX
            
        await websocket.send_json({"type": "complete", "state": safe_state})

        if ENABLE_VECTOR_INDEX:
            await websocket.send_json({"type": "progress", "node": "vectorstore", "message": "Indexing vectorstore..."})
            try:
                await asyncio.to_thread(
                    vectorstore.initialize_vector_store,
                    final_state['repo_path'], repo_name
                )
            except Exception as e:
                print("Vectorstore error:", e)
                import traceback
                traceback.print_exc()

        await websocket.close()
        repo_path = final_state.get("repo_path")
        if repo_path and os.path.isdir(repo_path):
            shutil.rmtree(repo_path, ignore_errors=True)
        
    except WebSocketDisconnect:
        print("Client disconnected")
    except Exception as e:
        try:
            await websocket.send_json({"type": "error", "message": str(e)})
        except Exception:
            pass
        import traceback
        traceback.print_exc()

class SearchRequest(BaseModel):
    repo_name: str
    query: str

@app.post("/api/search")
def search_api(request: SearchRequest):
    if not ENABLE_VECTOR_INDEX:
        return {
            "documents": [[]],
            "metadatas": [[]],
            "error": "Semantic search is disabled on this free deployment to stay within the memory limit.",
        }
    results = vectorstore.search_codebase(
        request.repo_name,
        request.query,
    )
    return results

if __name__ == "__main__":
    import uvicorn
    uvicorn.run("main:app", host="0.0.0.0", port=8000, reload=True)
