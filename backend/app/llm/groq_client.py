"""Groq async chat client using the structured output schema."""

from typing import Any

from backend.app.llm.result import ModelReply, from_sdk_error


class GroqClient:
    def __init__(self, api_key: str, timeout: float) -> None:
        from groq import AsyncGroq

        self.sdk = AsyncGroq(api_key=api_key, timeout=timeout, max_retries=0)

    async def generate(
        self, model: str, instructions: str, prompt: str, schema: dict[str, Any]
    ) -> ModelReply:
        from groq import APIConnectionError, APIStatusError

        try:
            response = await self.sdk.chat.completions.with_raw_response.create(
                model=model,
                messages=[{"role": "user", "content": f"{instructions}\n\nInput:\n{prompt}"}],
                max_completion_tokens=1800,
                reasoning_effort="low",
                response_format={
                    "type": "json_schema",
                    "json_schema": {"name": "Extraction", "strict": True, "schema": schema},
                },
            )
        except (APIConnectionError, APIStatusError) as exc:
            error = from_sdk_error(exc)
            if isinstance(exc, APIConnectionError):
                error.transient = True
            raise error from None

        result = await response.parse()
        raw = result.usage.model_dump(mode="json", exclude_unset=True) if result.usage else None
        usage = raw or {}
        return ModelReply(
            text=(result.choices[0].message.content or "") if result.choices else "",
            usage=raw,
            input_tokens=usage.get("prompt_tokens"),
            output_tokens=usage.get("completion_tokens"),
            thinking_tokens=(usage.get("completion_tokens_details") or {}).get("reasoning_tokens"),
            cached_tokens=(usage.get("prompt_tokens_details") or {}).get("cached_tokens"),
            rate_limits={
                k.lower(): v for k, v in response.headers.items()
                if k.lower().startswith("x-ratelimit-")
            },
        )

    async def close(self) -> None:
        await self.sdk.close()
