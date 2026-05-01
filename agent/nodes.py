"""
LangGraph node functions.

Each node:
  - receives the full AgentState
  - returns a partial dict of only the keys it updates
  - never mutates the incoming state in-place
"""
import json
import os
import tempfile
import time
import traceback
from collections import Counter
from typing import Iterable

import google.genai as genai

from . import prompts
from utils import parser as parser_utils
from utils import repo as repo_utils

DEFAULT_GEMINI_MODEL = "gemini-2.5-flash-lite"
DEFAULT_FALLBACK_MODELS = ("gemini-2.5-flash",)


def _candidate_models() -> list[str]:
    primary = os.getenv("GEMINI_MODEL", DEFAULT_GEMINI_MODEL).strip()
    fallback_env = os.getenv("GEMINI_FALLBACK_MODELS", ",".join(DEFAULT_FALLBACK_MODELS))
    fallback_models = [model.strip() for model in fallback_env.split(",") if model.strip()]
    ordered = [primary, *fallback_models]
    return list(dict.fromkeys(model for model in ordered if model))


def _is_retryable_error(exc: Exception) -> bool:
    message = str(exc).lower()
    return any(
        marker in message
        for marker in (
            "429",
            "resource exhausted",
            "quota",
            "rate limit",
            "temporarily unavailable",
            "503",
            "500",
            "deadline exceeded",
            "internal",
        )
    )


def _format_gemini_error(exc: Exception, models: Iterable[str]) -> RuntimeError:
    message = str(exc)
    lowered = message.lower()
    model_text = ", ".join(models)
    if "resource exhausted" in lowered or "quota" in lowered or "rate limit" in lowered:
        return RuntimeError(
            f"Gemini quota is currently exhausted for configured models ({model_text}). "
            "Try again in a bit or switch the configured model."
        )
    return RuntimeError(f"Gemini request failed for models ({model_text}): {message}")


def _call_gemini(api_key: str, prompt: str) -> str:
    """Send a single prompt to Gemini and return the text response."""
    client = genai.Client(api_key=api_key)
    candidate_models = _candidate_models()
    max_retries = 4
    last_error: Exception | None = None

    for attempt in range(max_retries):
        for model_name in candidate_models:
            try:
                response = client.models.generate_content(
                    model=model_name,
                    contents=prompt,
                )
                if not response.text:
                    raise RuntimeError(f"Gemini returned an empty response for model {model_name}.")
                return response.text
            except Exception as exc:
                last_error = exc
                if not _is_retryable_error(exc):
                    raise _format_gemini_error(exc, candidate_models) from exc

        if attempt < max_retries - 1 and last_error is not None:
            wait_time = min(20, 3 * (attempt + 1))
            print(
                f"Gemini quota or transient error hit across configured models. "
                f"Retrying in {wait_time}s... ({attempt + 1}/{max_retries})"
            )
            time.sleep(wait_time)

    if last_error is not None:
        raise _format_gemini_error(last_error, candidate_models) from last_error
    raise RuntimeError("Gemini request failed before any model attempt completed.")


def _extract_json(text: str) -> dict:
    """Best-effort JSON extraction from LLM output."""
    if "```json" in text:
        text = text.split("```json", 1)[1].split("```", 1)[0]
    elif "```" in text:
        text = text.split("```", 1)[1].split("```", 1)[0]
    text = text.strip()
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        return {"raw": text}


def _collect_code_info(repo_path: str) -> str:
    """Run tree-sitter over the repo and return a summarised string."""
    summaries = []
    for root, dirs, files in os.walk(repo_path):
        dirs[:] = [d for d in dirs if d not in repo_utils.EXCLUDE_DIRS]
        for fname in files:
            _, ext = os.path.splitext(fname)
            if ext not in (".py", ".js", ".jsx", ".ts", ".tsx"):
                continue
            fpath = os.path.join(root, fname)
            info = parser_utils.extract_code_info(fpath)
            if info is None:
                continue
            rel = os.path.relpath(fpath, repo_path)
            parts = []
            if info["classes"]:
                parts.append(f"  classes: {', '.join(info['classes'])}")
            if info["functions"]:
                parts.append(f"  functions: {', '.join(info['functions'][:20])}")
            if info["imports"]:
                parts.append(f"  imports: {', '.join(info['imports'][:10])}")
            if parts:
                summaries.append(f"File: {rel}\n" + "\n".join(parts))

            if len("\n".join(summaries)) > 20000:
                summaries.append(
                    "\n--- [TRUNCATED: Repository too large. Preserving API limits.] ---"
                )
                return "\n\n".join(summaries)

    return "\n\n".join(summaries) if summaries else "(tree-sitter analysis unavailable)"


def _compute_metrics(repo_path: str) -> dict:
    """Compute real repository metrics: file count, languages, LOC, dependencies."""
    total_files = 0
    ext_counter = Counter()
    total_loc = 0
    dep_count = 0

    for root, dirs, files in os.walk(repo_path):
        dirs[:] = [d for d in dirs if d not in repo_utils.EXCLUDE_DIRS]
        for fname in files:
            total_files += 1
            _, ext = os.path.splitext(fname)
            if ext:
                ext_counter[ext] += 1

            fpath = os.path.join(root, fname)
            if ext in (
                ".py",
                ".js",
                ".ts",
                ".tsx",
                ".jsx",
                ".java",
                ".go",
                ".rs",
                ".rb",
                ".css",
                ".html",
                ".md",
            ):
                try:
                    with open(fpath, "r", encoding="utf-8", errors="replace") as fh:
                        total_loc += sum(1 for _ in fh)
                except Exception:
                    pass

            if fname == "requirements.txt":
                try:
                    with open(fpath, "r", encoding="utf-8", errors="replace") as fh:
                        dep_count += sum(
                            1 for line in fh if line.strip() and not line.startswith("#")
                        )
                except Exception:
                    pass
            elif fname == "package.json":
                try:
                    with open(fpath, "r", encoding="utf-8", errors="replace") as fh:
                        pkg = json.loads(fh.read())
                        dep_count += len(pkg.get("dependencies", {}))
                        dep_count += len(pkg.get("devDependencies", {}))
                except Exception:
                    pass

    ext_to_lang = {
        ".py": "Python",
        ".js": "JavaScript",
        ".ts": "TypeScript",
        ".tsx": "TSX",
        ".jsx": "JSX",
        ".java": "Java",
        ".go": "Go",
        ".rs": "Rust",
        ".rb": "Ruby",
        ".css": "CSS",
        ".html": "HTML",
        ".md": "Markdown",
        ".json": "JSON",
        ".yaml": "YAML",
        ".yml": "YAML",
        ".toml": "TOML",
        ".sql": "SQL",
        ".sh": "Shell",
        ".c": "C",
        ".cpp": "C++",
    }

    code_exts = {k: v for k, v in ext_counter.items() if k in ext_to_lang}
    total_code_files = sum(code_exts.values()) or 1
    top_langs = sorted(code_exts.items(), key=lambda x: x[1], reverse=True)[:4]

    lang_breakdown = []
    for ext, count in top_langs:
        pct = round(count / total_code_files * 100)
        lang_breakdown.append(f"{ext_to_lang.get(ext, ext)} ({pct}%)")

    unique_langs = len(set(ext_to_lang.get(ext, ext) for ext in code_exts.keys()))

    return {
        "total_files": total_files,
        "languages": unique_langs,
        "lang_breakdown": ", ".join(lang_breakdown) if lang_breakdown else "N/A",
        "loc": total_loc,
        "dependencies": dep_count,
    }


def parse_structure(state: dict) -> dict:
    """Clone the repo, generate the file tree, read key files, run tree-sitter, compute metrics."""
    try:
        repo_name = state["repo_name"]
        repo_url = state["repo_url"]

        temp_dir = tempfile.mkdtemp(prefix="codebase_agent_")
        repo_path = os.path.abspath(os.path.join(temp_dir, repo_name))

        repo_utils.clone_repo(repo_url, repo_path)

        structure = repo_utils.get_file_tree(repo_path)
        key_files_content = repo_utils.read_key_files(repo_path)
        code_info = _collect_code_info(repo_path)
        metrics = _compute_metrics(repo_path)

        return {
            "repo_path": repo_path,
            "structure": structure,
            "key_files_content": key_files_content,
            "code_info": code_info,
            "metrics": metrics,
        }
    except Exception as e:
        return {"error": f"Clone/parse failed: {e}\n{traceback.format_exc()}"}


def identify_tech_stack(state: dict) -> dict:
    """Ask Gemini to identify the tech stack and return parsed JSON."""
    if state.get("error"):
        return {}
    prompt = prompts.TECH_STACK_PROMPT.format(
        structure=state["structure"],
        key_files_content=state["key_files_content"],
    )
    raw = _call_gemini(state["api_key"], prompt)
    return {"tech_stack": _extract_json(raw)}


def find_entry_points(state: dict) -> dict:
    if state.get("error"):
        return {}
    prompt = prompts.ENTRY_POINTS_PROMPT.format(
        structure=state["structure"],
        key_files_content=state["key_files_content"],
        code_info=state.get("code_info", ""),
    )
    return {"entry_points": _call_gemini(state["api_key"], prompt)}


def summarize_modules(state: dict) -> dict:
    if state.get("error"):
        return {}
    prompt = prompts.MODULE_SUMMARIES_PROMPT.format(
        structure=state["structure"],
        key_files_content=state["key_files_content"],
    )
    return {"module_summaries": _call_gemini(state["api_key"], prompt)}


def trace_data_flow(state: dict) -> dict:
    if state.get("error"):
        return {}
    prompt = prompts.DATA_FLOW_PROMPT.format(
        tech_stack=json.dumps(state.get("tech_stack", {}), indent=2),
        entry_points=state.get("entry_points", ""),
        module_summaries=state.get("module_summaries", ""),
        structure=state["structure"],
    )
    return {"data_flow": _call_gemini(state["api_key"], prompt)}


def extract_caveats(state: dict) -> dict:
    if state.get("error"):
        return {}
    prompt = prompts.CAVEATS_PROMPT.format(
        structure=state["structure"],
        tech_stack=json.dumps(state.get("tech_stack", {}), indent=2),
        key_files_content=state["key_files_content"],
    )
    return {"caveats": _call_gemini(state["api_key"], prompt)}


def compile_report(state: dict) -> dict:
    """Feed all gathered analysis into the final report prompt."""
    if state.get("error"):
        return {"report": f"Analysis failed:\n```\n{state['error']}\n```"}
    prompt = prompts.COMPILE_REPORT_PROMPT.format(
        tech_stack=json.dumps(state.get("tech_stack", {}), indent=2),
        entry_points=state.get("entry_points", ""),
        module_summaries=state.get("module_summaries", ""),
        data_flow=state.get("data_flow", ""),
        caveats=state.get("caveats", ""),
        structure=state["structure"],
    )
    return {"report": _call_gemini(state["api_key"], prompt)}
