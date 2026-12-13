import asyncio
import logging
import os
import re
import time
from urllib.parse import urlparse

import httpx

logger = logging.getLogger(__name__)
TEMPORARY = {429, 500, 502, 503, 504}
UNAVAILABLE = "Сейчас не получается ответить. Попробуй чуть позже. Игровые команды работают."


class MistralClient:
    """Original bot interface with an optional Cloudflare text provider."""

    def __init__(self, api_key: str):
        self.mistral_key = api_key if api_key and api_key != "disabled" else ""
        account = os.getenv("CLOUDFLARE_ACCOUNT_ID", "")
        token = os.getenv("CLOUDFLARE_AI_TOKEN", "")
        self.cloudflare = bool(token and re.fullmatch(r"[a-fA-F0-9]{32}", account))
        self.error_until = 0.0
        if self.cloudflare:
            self.url = f"https://api.cloudflare.com/client/v4/accounts/{account}/ai/v1/chat/completions"
            self.model = "@cf/google/gemma-4-26b-a4b-it"
            key = token
        else:
            self.url = "https://api.mistral.ai/v1/chat/completions"
            self.model = "mistral-small-latest"
            key = self.mistral_key
        self.headers = {"Authorization": f"Bearer {key}"}
        self.enabled = bool(key)
        self.client = httpx.AsyncClient(timeout=22.0)
        logger.info("Oyama text provider: %s", "Workers AI" if self.cloudflare else ("Mistral" if self.enabled else "disabled"))

    async def generate_response(self, prompt: str, system_prompt: str, history: list = None) -> str:
        if not self.enabled or time.monotonic() < self.error_until:
            return UNAVAILABLE
        messages = [{"role": "system", "content": system_prompt[:7000]}]
        for msg in (history or [])[-8:]:
            if msg.get("role") in {"user", "assistant"} and isinstance(msg.get("content"), str):
                messages.append({"role": msg["role"], "content": msg["content"][:1000]})
        messages.append({"role": "user", "content": prompt[:2500]})
        data = {"model": self.model, "messages": messages, "max_tokens": 420}
        for attempt in range(2):
            try:
                res = await self.client.post(self.url, headers=self.headers, json=data)
                if res.status_code >= 400:
                    logger.warning("Oyama provider rejected a request (HTTP %s)", res.status_code)
                    if res.status_code in {401, 402, 403}:
                        self.error_until = time.monotonic() + 300
                    if res.status_code not in TEMPORARY or res.status_code == 429:
                        break
                else:
                    content = res.json()["choices"][0]["message"]["content"]
                    if isinstance(content, str) and content.strip():
                        clean = re.sub(r"<think>.*?</think>", "", content, flags=re.S).strip()
                        if clean and "<think>" not in clean:
                            return clean
                    break
            except httpx.TransportError as err:
                logger.warning("Oyama provider connection issue: %s", type(err).__name__)
            except (ValueError, TypeError, KeyError, IndexError):
                logger.warning("Oyama provider returned an unexpected format")
                break
            if attempt == 0:
                await asyncio.sleep(1)
        return UNAVAILABLE

    async def analyze_image(self, image_url: str) -> str:
        # Avoid disclosing the Telegram bot token embedded in private file URLs.
        url = urlparse(image_url)
        if self.cloudflare or not self.mistral_key or url.scheme != "https" or url.hostname in {"api.telegram.org", "telegram.org"}:
            return "анализ фото сейчас недоступен"
        try:
            data = {"model": "pixtral-12b-2409", "messages": [{"role": "user", "content": [
                {"type": "text", "text": "Describe this image in one sentence."},
                {"type": "image_url", "image_url": image_url},
            ]}]}
            res = await self.client.post("https://api.mistral.ai/v1/chat/completions",
                                         headers={"Authorization": f"Bearer {self.mistral_key}"}, json=data)
            res.raise_for_status()
            return res.json()["choices"][0]["message"]["content"]
        except (httpx.HTTPError, ValueError, TypeError, KeyError, IndexError):
            return "анализ фото сейчас недоступен"

    async def close(self):
        await self.client.aclose()
