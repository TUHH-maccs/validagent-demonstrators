"""A small Concordia language model for OpenAI chat models such as gpt-5.4-mini (status: demo, 21.12.2026).

Why our own class: Concordia's contrib GPT model sends reasoning_effort='minimal' (contrib/language_models/openai/base_gpt_model.py),
which gpt-5.4-mini does not accept. This class sends only model, messages and max_completion_tokens (no temperature, no reasoning
effort: the model's defaults). It records every prompt and answer. Key from OPENAI_API_KEY (never written anywhere). No change to Concordia.
"""
from collections.abc import Collection, Sequence
from concordia.language_model import language_model


class OpenAIChatModel(language_model.LanguageModel):
    def __init__(self, model_name: str, recorder: list):
        from openai import OpenAI
        self._client = OpenAI(); self._model = model_name; self._rec = recorder

    def _call(self, prompt: str, max_tokens: int) -> str:
        r = self._client.chat.completions.create(model=self._model, messages=[{"role": "user", "content": prompt}],
                                                 max_completion_tokens=max(max_tokens, 1000))
        text = r.choices[0].message.content or ""
        self._rec.append({"call": len(self._rec), "type": "text", "prompt": prompt, "answer": text, "model_returned": r.model})
        return text

    def sample_text(self, prompt: str, *, max_tokens: int = language_model.DEFAULT_MAX_TOKENS,
                    terminators: Collection[str] = language_model.DEFAULT_TERMINATORS, temperature: float = 1.0,
                    top_p: float = language_model.DEFAULT_TOP_P, top_k: int = language_model.DEFAULT_TOP_K,
                    timeout: float = language_model.DEFAULT_TIMEOUT_SECONDS, seed: int | None = None) -> str:
        return self._call(prompt, max_tokens)

    def sample_choice(self, prompt: str, responses: Sequence[str], *, seed: int | None = None):
        q = prompt + "\nRespond EXACTLY with one of the following strings:\n" + "\n".join(responses) + "."
        for _ in range(5):
            ans = self._call(q, 200).strip().rstrip(".")
            for i, r in enumerate(responses):
                if ans == r.rstrip("."):
                    return i, responses[i], {}
        raise language_model.InvalidResponseError(f"no valid choice in 5 attempts: {ans!r}")
