import json
import base64
import logging
import os
import time
import httpx
from openai import OpenAI

logger = logging.getLogger(__name__)

MAX_RETRIES = 3
RETRY_DELAYS = [10, 30, 60]  # increasing delays - model may need time to reload

DEFAULT_PROMPT = """你是一个图片信息提取助手。用户会给你一张图片，你需要从中提取以下信息并以JSON格式返回：
{
  "发货日期": "",
  "收货日期": "",
  "客户名称": "",
  "条码编号": "",
  "总计": ""
}
如果某项信息在图片中找不到，对应值留空字符串。只返回JSON，不要返回其他内容。"""


def recognize_image(image_path, custom_prompt=None, config=None):
    """Send image to LLM vision API and return parsed result.
    custom_prompt: system prompt for the LLM (dynamically generated from template).
    config: dict with LLM_API_BASE, LLM_API_KEY, LLM_MODEL keys.
    """
    try:
        api_base = (config or {}).get("LLM_API_BASE", os.environ.get("LLM_API_BASE", "http://192.168.0.100:1234"))
        api_key = (config or {}).get("LLM_API_KEY", os.environ.get("LLM_API_KEY", "lm-studio"))
        model = (config or {}).get("LLM_MODEL", os.environ.get("LLM_MODEL", "default-model"))

        with open(image_path, "rb") as f:
            image_data = base64.b64encode(f.read()).decode("utf-8")

        ext = image_path.rsplit(".", 1)[-1].lower()
        mime_map = {"jpg": "jpeg", "jpeg": "jpeg", "png": "png", "gif": "gif", "bmp": "bmp", "webp": "webp"}
        mime_type = f"image/{mime_map.get(ext, 'jpeg')}"

        client = OpenAI(
            base_url=api_base + "/v1",
            api_key=api_key or "lm-studio",
            timeout=httpx.Timeout(300.0, connect=30.0),
        )

        logger.info(f"Calling LLM: base={api_base}, model={model}")

        last_error = None
        for attempt in range(1, MAX_RETRIES + 1):
            try:
                response = client.chat.completions.create(
                    model=model,
                    messages=[
                        {"role": "system", "content": custom_prompt or DEFAULT_PROMPT},
                        {
                            "role": "user",
                            "content": [
                                {"type": "image_url", "image_url": {"url": f"data:{mime_type};base64,{image_data}"}},
                                {"type": "text", "text": "请识别这张图片中的信息。"},
                            ],
                        },
                    ],
                    max_tokens=1000,
                    temperature=0.1,
                )
                break
            except Exception as e:
                last_error = e
                err_type = type(e).__name__
                err_str = str(e)
                if attempt < MAX_RETRIES:
                    delay = RETRY_DELAYS[min(attempt - 1, len(RETRY_DELAYS) - 1)]
                    if "crash" in err_str.lower() or err_type == "BadRequestError" or "no model" in err_str.lower():
                        delay = max(delay, 30)
                    logger.warning(f"LLM attempt {attempt}/{MAX_RETRIES} failed [{err_type}]: {err_str[:200]}, retrying in {delay}s...")
                    time.sleep(delay)
                else:
                    raise
        else:
            raise last_error

        content = response.choices[0].message.content.strip()
        # Handle <think/> tags from some models
        if "</think" in content:
            content = content.split("</think")[-1].strip()
        # Handle markdown code blocks
        if "```" in content:
            parts = content.split("```")
            for part in parts[1:]:
                part = part.strip()
                if part.startswith("json"):
                    part = part[4:].strip()
                if part.startswith("{"):
                    content = part
                    break

        result = json.loads(content)
        return result, None

    except json.JSONDecodeError as e:
        logger.error(f"Failed to parse LLM response as JSON: {content[:200]}")
        return None, f"LLM返回格式错误: {str(e)}"
    except Exception as e:
        err_type = type(e).__name__
        logger.error(f"LLM recognition error [{err_type}]: {str(e)[:300]}")
        return None, f"{err_type}: {str(e)[:200]}"
