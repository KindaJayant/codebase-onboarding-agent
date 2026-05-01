# 🕵️‍♂️ Codebase Onboarding Agent

![Hero Image](static/assets/hero.png)

> **Unlock the secrets of any codebase in seconds.** The Codebase Onboarding Agent is a high-fidelity, autonomous intelligence engine designed to transform massive, complex GitHub repositories into structured, senior-developer-level onboarding reports.

[![FastAPI](https://img.shields.io/badge/FastAPI-005571?style=for-the-badge&logo=fastapi)](https://fastapi.tiangolo.com/)
[![LangGraph](https://img.shields.io/badge/LangGraph-2D3748?style=for-the-badge&logo=langchain)](https://langchain-ai.github.io/langgraph/)
[![Gemini](https://img.shields.io/badge/Gemini-2.5_Flash_Lite-4285F4?style=for-the-badge)](https://ai.google.dev/)
[![ChromaDB](https://img.shields.io/badge/ChromaDB-522D80?style=for-the-badge)](https://www.trychroma.com/)
[![Tailwind CSS](https://img.shields.io/badge/Tailwind_CSS-38B2AC?style=for-the-badge&logo=tailwind-css&logoColor=white)](https://tailwindcss.com/)

---

## ✨ Key Features

- 🧠 **Autonomous DAG Orchestration**: Powered by **LangGraph**, the agent executes a sophisticated, multi-stage Directed Acyclic Graph (DAG) to decompose codebases logically.
- 🌳 **Polyglot AST Extraction**: Utilizes **Tree-sitter** for lazy-loading and deep structural analysis of `Python`, `JavaScript`, and `TypeScript`.
- 🔍 **Local Semantic Memory**: Implements **ChromaDB** with **local ONNX-backed embeddings** (`all-MiniLM-L6-v2`) for instant, private, and free semantic code search.
- ⚡ **Real-time Pipeline Streaming**: A modern **FastAPI** backend streams live analysis progress directly to the UI via **WebSockets**.
- 💅 **High-Fidelity Dashboard**: A gorgeous, dark-mode SPA built with **Tailwind CSS**, featuring dynamic metrics, interactive module maps, and architecture visualizations.
- 🤖 **Gemini-Powered Analysis**: Uses **Gemini 2.5 Flash-Lite** by default, with automatic fallback support for a second Gemini model when quotas get tight.

---

## 🏗️ System Architecture

The agent operates through a strictly ordered execution pipeline, ensuring information scales from raw structural data to high-level architectural insights.

```mermaid
graph TD
    A[User Inputs GitHub URL] -->|WebSocket| B(FastAPI Server)
    B --> C{LangGraph Workflow}
    
    subgraph "Agent DAG Sequence"
    C --> D[parse_structure]
    D --> E[identify_tech_stack]
    E --> F[find_entry_points]
    F --> G[summarize_modules]
    G --> H[trace_data_flow]
    H --> I[extract_caveats]
    I --> J[compile_report]
    end
    
    J -->|JSON State| K["Tailwind Dashboard"]
    D -.->|Sync| L[("ChromaDB Vector Store")]
    L -.->|REST| M["/api/search"]
```

---

## 🚀 Quick Start

### Prerequisites
- **Python 3.10+** (Required for LangGraph and Async FastAPI)
- **Node.js / NPM** (Required for Tailwind CSS compilation)
- **Git** (Installed on system PATH)

### 1. Installation
```bash
git clone https://github.com/KindaJayant/codebase-onboarding-agent.git
cd codebase-onboarding-agent
pip install -r requirements.txt
```

### 2. Configure Environment
Create a `.env` file in the root directory:
```env
# Copy from .env.example and fill your key
GEMINI_API_KEY=your_gemini_api_key_here
GEMINI_MODEL=gemini-2.5-flash-lite
GEMINI_FALLBACK_MODELS=gemini-2.5-flash
```

### 3. Build Styles & Launch
```bash
# Build Tailwind CSS (v3)
npx tailwindcss -i ./static/input.css -o ./static/output.css

# Launch the Backend Engine
uvicorn main:app --reload
```

Visit **`http://localhost:8000`** and begin your first analysis.

### 4. Optional health check
The app exposes a lightweight Render-friendly health check at:

```bash
curl http://localhost:8000/healthz
```

---

## 📂 Project Structure

- `main.py`: The central FastAPI gateway handling HTTP, WebSockets, and environment orchestration.
- `agent/`:
    - `graph.py`: Defines the LangGraph topology and workflow orchestration.
    - `nodes.py`: The implementation layer for each LLM-backed analysis stage.
    - `state.py`: Defines the strictly typed LangGraph state schema.
    - `prompts.py`: Highly-tuned system instructions for senior developer personas.
- `utils/`:
    - `repo.py`: Robust Git management and local OS temp buffering logic.
    - `parser.py`: Multi-language Tree-sitter AST extraction utilities.
    - `vectorstore.py`: Local ChromaDB indexing and ONNX embedding logic.
- `static/`: The Vanilla JavaScript SPA, including Tailwind source and compiled outputs.
- `db/`: Locally persistent vector index directory.

---

## 🛠️ Technical Deep Dive

### Embedding Strategy
By default, this agent uses **`all-MiniLM-L6-v2`** via the `chromadb` default embedding function. This runs completely on your CPU, ensuring that your codebase structure is never sent to a cloud embedding API, preserving your privacy and Gemini quotas.

### Rate Limit Resilience
The `nodes.py` engine features a short **retry/backoff loop** and a **model fallback path**. If the default Gemini model is under quota pressure, the agent will retry gracefully and can fall through to a configured secondary model.

### Free-tier deployment note
On Render's free instance size, local ChromaDB indexing can exceed the 512 MB memory limit for larger repositories. The included free Blueprint therefore disables semantic indexing by default so the main onboarding report remains stable. If you move to a larger instance, you can enable it again with:

```env
ENABLE_VECTOR_INDEX=true
```

## 🚀 Free deployment

This repo includes a [render.yaml](D:\projects\langchain-project\render.yaml) Blueprint for free Render deployment, which is a better fit than Vercel for this app because the analysis stream is delivered over a real WebSocket connection.

[![Deploy to Render](https://render.com/images/deploy-to-render-button.svg)](https://render.com/deploy?repo=https://github.com/KindaJayant/codebase-onboarding-agent/tree/fix/ui-and-api-error)

---

## 🛡️ License

MIT License. See [LICENSE](LICENSE) for details. Developed with ❤️ for the global open-source community.
