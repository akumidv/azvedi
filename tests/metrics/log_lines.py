"""Made-up lines of harness logs."""


def claude_line(
    message: str, model: str, usage: tuple[int, int, int, int], at: str = "2026-03-02T10:00:00.000Z"
) -> dict:
    """One `assistant` line of a Claude Code log."""
    names = ("input_tokens", "cache_read_input_tokens", "cache_creation_input_tokens", "output_tokens")
    return {
        "type": "assistant",
        "timestamp": at,
        "message": {"id": message, "model": model, "usage": dict(zip(names, usage, strict=True)), "content": "secret"},
    }


def qwen_answer(
    uuid: str, usage: tuple[int, int, int], at: str = "2026-03-02T10:00:00.000Z", session: str = "q1"
) -> dict:
    """One `assistant` record of a Qwen Code log."""
    names = ("promptTokenCount", "candidatesTokenCount", "cachedContentTokenCount")
    return {
        "type": "assistant",
        "uuid": uuid,
        "sessionId": session,
        "model": "tiny-7b",
        "timestamp": at,
        "usageMetadata": dict(zip(names, usage, strict=True)),
    }


def qwen_event(response: str, usage: tuple[int, int, int], session: str = "q1", **extra: str) -> dict:
    """One telemetry event of a Qwen Code log."""
    names = ("input_token_count", "output_token_count", "cached_content_token_count")
    event = {"event.name": "qwen-code.api_response", "response_id": response, "model": "tiny-7b", **extra}
    event |= dict(zip(names, usage, strict=True))
    return {
        "type": "system",
        "sessionId": session,
        "timestamp": "2026-03-02T10:00:05.000Z",
        "systemPayload": {"uiEvent": event},
    }
