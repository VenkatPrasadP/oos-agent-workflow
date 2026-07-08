"""Local MAF client used when Azure OpenAI credentials are unavailable."""

from collections.abc import Mapping, Sequence
from typing import Any

from agent_framework import BaseChatClient, ChatResponse, ChatResponseUpdate, Message, ResponseStream


class LocalGroundedChatClient(BaseChatClient[dict[str, Any]]):
    """Local MAF chat client for offline reviewer mode.

    Production uses `agent_framework_openai.OpenAIChatClient` with Azure OpenAI
    settings. This client keeps tests and local demos runnable without cloud keys
    while still exercising MAF Agent primitives.
    """

    async def _inner_get_response(
        self,
        *,
        messages: Sequence[Message],
        stream: bool,
        options: Mapping[str, Any],
        **kwargs: Any,
    ) -> ChatResponse | ResponseStream[ChatResponseUpdate, ChatResponse]:
        text = messages[-1].text if messages else ""
        marker = "LOCAL_GROUNDED_ANSWER:"
        answer = text.split(marker, 1)[-1].strip() if marker in text else text
        return ChatResponse(
            messages=[Message("assistant", [answer])],
            model="local-grounded-maf-client",
            finish_reason="stop",
        )
