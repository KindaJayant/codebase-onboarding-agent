# Codebase onboarding agent

Start with a public GitHub URL and follow the analysis over a WebSocket. Inspect the suggested entry points, then use semantic search to check the report against source snippets.

**Data boundary.** The server clones the repository. Tree-sitter extracts symbols and Chroma stores an index locally under db/. The embedding model runs locally. Report generation sends the file tree, selected file contents and symbols to Google Gemini or to OpenRouter and its model provider. Only use public, secret-free projects you have permission to share. The consent check cannot establish repository visibility or detect secrets.

## Run locally

Use Python 3.11, Git and a virtual environment. Set GEMINI_API_KEY in an untracked .env file for direct Google Gemini access. GEMINI_MODEL defaults to gemini-3.1-flash-lite. If no Gemini key is set, configure OPENROUTER_API_KEY instead.

```sh
pip install -r requirements.txt
uvicorn main:app --host 127.0.0.1
```

Visit http://127.0.0.1:8000 and try https://github.com/expressjs/express. Review the disclosure for each run. WebSocket clients send a JSON object with repo_url and the boolean allow_remote set to true. The first index can require a model download. Provider requests may incur charges.

The compiled stylesheet is checked in. To rebuild it run npm ci followed by npx tailwindcss -i ./static/input.css -o ./static/output.css. Run npm test for offline consent and JavaScript syntax checks.

## Limits

Keep this single-user service on loopback. There is no user isolation, provider budget enforcement or guaranteed cleanup. Repositories with the same name can collide. Use a disposable directory for each project. Treat generated reports as hypotheses and check the actual source before following instructions.

## Model choice

When using OpenRouter, the default openrouter/free router selects an available free model. Provider selection can differ across requests and generated reports may vary. To pin a provider model, set OPENROUTER_MODEL in .env before starting. Check pricing and repository disclosure rules before running a paid model. An API key and internet access are required.
