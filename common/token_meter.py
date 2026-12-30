"""Rough token count for live runs (status: demo, 21.12.2026).

Counts the usage that api.openai.com reports in each response, by wrapping the send of httpx and httpx2 (newer openai packages) in the running process (our run scripts
only; no file of a framework is changed). Writes tokens.json at exit: calls, input, output, reasoning tokens. Rough: streamed
responses and retries are counted as they come.
"""
import atexit, importlib, json, pathlib, threading

_tot = {"calls": 0, "input_tokens": 0, "output_tokens": 0, "reasoning_tokens": 0, "models": {}}
_lock = threading.Lock()


def _add(resp):
    try:
        if resp.request.url.host != "api.openai.com" or resp.status_code != 200:
            return
        u = resp.json().get("usage") or {}
        model = resp.json().get("model", "?")
    except Exception:
        return
    with _lock:
        _tot["calls"] += 1
        _tot["input_tokens"] += u.get("prompt_tokens", u.get("input_tokens", 0)) or 0
        _tot["output_tokens"] += u.get("completion_tokens", u.get("output_tokens", 0)) or 0
        d = u.get("completion_tokens_details") or u.get("output_tokens_details") or {}
        _tot["reasoning_tokens"] += d.get("reasoning_tokens", 0) or 0
        _tot["models"][model] = _tot["models"].get(model, 0) + 1


def _wrap(mod):
    s, a = mod.Client.send, mod.AsyncClient.send

    def send(self, request, **kw):
        r = s(self, request, **kw)
        if request.url.host == "api.openai.com" and not kw.get("stream"):
            r.read(); _add(r)
        return r

    async def asend(self, request, **kw):
        r = await a(self, request, **kw)
        if request.url.host == "api.openai.com" and not kw.get("stream"):
            await r.aread(); _add(r)
        return r

    mod.Client.send, mod.AsyncClient.send = send, asend


def start(out_dir):
    out = pathlib.Path(out_dir)
    for name in ("httpx", "httpx2"):
        try:
            _wrap(importlib.import_module(name))
        except ImportError:
            pass
    atexit.register(lambda: (out.mkdir(parents=True, exist_ok=True),
                             (out / "tokens.json").write_text(json.dumps(_tot, indent=1), encoding="utf-8")))
