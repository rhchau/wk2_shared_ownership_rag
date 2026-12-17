"""Run a small, synthetic OpenRouter integration check from the project root."""

import math
from openai import OpenAIError

from shared_ownership import provider


def check_embeddings(client, model):
    response = client.embeddings.create(
        model=model,
        input=["Utility bills include electricity.", "What is a utility bill?"],
        encoding_format="float",
    )
    vectors = [item.embedding for item in response.data or []]
    if len(vectors) != 2 or not all(vectors) or len(vectors[0]) != len(vectors[1]):
        raise ValueError("Expected two nonempty embeddings with matching dimensions.")
    if any(not all(map(math.isfinite, v)) or not any(v) for v in vectors):
        raise ValueError("Invalid embedding values.")
    return f"document and query each have {len(vectors[0])} dimensions"


def check_chat(client, model):
    response = client.chat.completions.create(
        model=model,
        messages=[{"role": "user", "content": "Reply with exactly OK"}],
        max_tokens=12,
    )
    if not response.choices or (response.choices[0].message.content or "").strip() != "OK":
        raise ValueError("Expected the reply OK.")
    return "received OK"


def main():
    try:
        embedding, chat = provider.settings()
        connection = provider.connect()
    except ValueError as exc:
        print(exc)
        return 1
    failed = False
    with connection as client:
        for check, model in (
            (check_embeddings, embedding),
            (check_chat, chat),
        ):
            try:
                result = check(client, model)
            except OpenAIError as exc:
                failed = True
                result = provider.provider_error(exc)
            except (ValueError, TypeError, AttributeError):
                failed = True
                result = "Unexpected provider response."
            print(model, result)
    return int(failed)


if __name__ == "__main__":
    raise SystemExit(main())
