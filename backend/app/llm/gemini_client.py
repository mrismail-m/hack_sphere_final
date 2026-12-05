"""Gemini async structured generation for text and inline media."""

import asyncio
from typing import Any

import httpx

from backend.app.llm.result import ModelReply, from_sdk_error


class GeminiClient:
    def __init__(self, api_key: str, timeout: float, temperature: float = 0.1) -> None:
        from google import genai
        from google.genai import types

        self.types = types
        self.temperature = temperature
        self.timeout = timeout
        self.sdk = genai.Client(
            api_key=api_key,
            http_options=types.HttpOptions(
                retry_options=types.HttpRetryOptions(attempts=1),
            ),
        ).aio

    async def generate(
        self,
        model: str,
        instructions: str,
        prompt: str,
        schema: dict[str, Any],
        media: tuple[bytes, str] | None = None,
    ) -> ModelReply:
        from google.genai import errors

        contents = [self.types.Part.from_text(text=prompt)]
        if media is not None:
            contents.append(self.types.Part.from_bytes(data=media[0], mime_type=media[1]))
        try:
            # The SDK turns its HTTP timeout into a server deadline. Gemini rejects
            # short deadlines, so enforce the app's reply budget locally.
            async with asyncio.timeout(self.timeout):
                response = await self.sdk.models.generate_content(
                    model=model,
                    contents=contents,
                    config=self.types.GenerateContentConfig(
                        system_instruction=instructions,
                        temperature=self.temperature,
                        response_mime_type="application/json",
                        response_json_schema=schema,
                        automatic_continuation=False,
                    ),
                )
        except (errors.APIError, httpx.TransportError, TimeoutError, ConnectionError) as exc:
            raise from_sdk_error(exc) from None

        metadata = response.usage_metadata
        raw = metadata.model_dump(mode="json", exclude_unset=True) if metadata else None
        usage = raw or {}
        return ModelReply(
            text=response.text or "",
            usage=raw,
            input_tokens=usage.get("prompt_token_count"),
            output_tokens=usage.get("candidates_token_count"),
            thinking_tokens=usage.get("thoughts_token_count"),
            cached_tokens=usage.get("cached_content_token_count"),
        )

    async def close(self) -> None:
        await self.sdk.aclose()
