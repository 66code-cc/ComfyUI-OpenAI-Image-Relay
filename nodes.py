"""
ComfyUI custom nodes for OpenAI-compatible /v1/images/generations and /v1/images/edits gateways.
Works with official OpenAI, self-hosted New API / Sub2API, and OpenAI-compatible relays such as 66code.
"""

from __future__ import annotations

import base64
import io
import os
from typing import Any, Callable, Dict, List, Optional, Tuple
from urllib.parse import urlparse

try:
    import numpy as np
except ImportError:  # pragma: no cover
    np = None  # type: ignore

try:
    from PIL import Image
except ImportError:  # pragma: no cover
    Image = None  # type: ignore

try:
    import requests
except ImportError:  # pragma: no cover
    requests = None  # type: ignore

try:
    import torch
except ImportError:  # pragma: no cover
    torch = None  # type: ignore


DEFAULT_USER_AGENT = "ComfyUI-OpenAI-Image-Relay/0.1.0 (Python; OpenAI-compatible)"

DEFAULT_BASE_URL = "https://api.66code.cc/v1"

PRESET_MODELS = [
    "gpt-image-2.6-lite",
    "gpt-image-2.6-flare-lite",
    "gpt-image-2.6-sunburst-lite",
    "gpt-image-2.5-lite",
    "gpt-image-2-lite",
    "gpt-image-2.6",
    "gpt-image-2.5",
    "gpt-image-2.0",
    "gpt-image-1",
    "FLUX.2-Pro",
    "Seedream-5.0-Pro",
]

PRESET_SIZES = [
    "1024x1024",
    "1536x1024",
    "1024x1536",
    "2048x2048",
    "auto",
]

_B64_KEYS = ("b64_json", "b64", "base64", "image_base64", "imageBase64")
_URL_KEYS = ("url", "image_url", "imageUrl", "image")
_REVISED_KEYS = ("revised_prompt", "revisedPrompt")


def normalize_base_url(raw_url: str) -> str:
    cleaned = (raw_url or DEFAULT_BASE_URL).strip().rstrip("/")
    parsed = urlparse(cleaned)
    if (
        parsed.scheme != "https"
        or not parsed.hostname
        or parsed.username
        or parsed.password
        or parsed.query
        or parsed.fragment
    ):
        raise ValueError(
            "Operator base URL must be a valid https:// URL without embedded credentials, query, or fragment."
        )
    if cleaned.lower().endswith("/v1"):
        return cleaned
    return f"{cleaned}/v1"


def resolve_base_url() -> Tuple[str, bool]:
    """Resolve API root strictly from operator environment (never an untrusted workflow widget).

    Returns (api_root, is_openai_base_url_explicit). OPENAI_API_KEY is only permitted
    when the operator explicitly configures OPENAI_BASE_URL so an official OpenAI key is
    never sent to the default 66code relay.
    """
    openai_base = os.environ.get("OPENAI_BASE_URL", "").strip()
    if openai_base:
        return normalize_base_url(openai_base), True
    relay_base = os.environ.get("SIXSIXCODE_BASE_URL", "").strip()
    if relay_base:
        return normalize_base_url(relay_base), False
    return normalize_base_url(DEFAULT_BASE_URL), False


def _validate_same_host_image_url(url: str, allowed_host: str, allowed_port: int = 443) -> None:
    parsed = urlparse(url)
    if parsed.scheme != "https" or not parsed.hostname or parsed.username or parsed.password:
        raise ValueError("Refusing non-HTTPS or credentialed image URL.")
    port = parsed.port or 443
    if parsed.hostname.lower() != allowed_host.lower() or port != allowed_port:
        raise ValueError(
            f"Refusing image download from unexpected origin '{parsed.hostname}:{port}' "
            f"(allowed: '{allowed_host}:{allowed_port}')."
        )


def resolve_api_key(explicit_key: str, allow_openai_env: bool = False) -> str:
    key = (explicit_key or "").strip()
    if key:
        return key
    relay_key = os.environ.get("SIXSIXCODE_API_KEY", "").strip()
    if relay_key and not allow_openai_env:
        return relay_key
    if allow_openai_env:
        openai_key = os.environ.get("OPENAI_API_KEY", "").strip()
        if openai_key:
            return openai_key
        if relay_key:
            return relay_key
        raise ValueError(
            "Missing API key. Pass api_key in the node or set OPENAI_API_KEY (for OPENAI_BASE_URL)."
        )
    raise ValueError(
        "Missing API key. Pass api_key in the node or set SIXSIXCODE_API_KEY. "
        "(OPENAI_API_KEY is only used when OPENAI_BASE_URL is explicitly set.)"
    )


def _pick_str(record: Dict[str, Any], keys: Tuple[str, ...]) -> str:
    for key in keys:
        val = record.get(key)
        if isinstance(val, str) and val.strip():
            return val.strip()
    return ""


def normalize_image_entry(entry: Any) -> Optional[Dict[str, str]]:
    if isinstance(entry, str):
        val = entry.strip()
        if not val:
            return None
        if val.startswith(("http://", "https://")):
            return {"url": val}
        if val.startswith("data:") and "," in val:
            b64 = val.split(",", 1)[1].strip()
            return {"b64": b64} if b64 else None
        return {"b64": val}

    if not isinstance(entry, dict):
        return None

    b64 = _pick_str(entry, _B64_KEYS)
    url = _pick_str(entry, _URL_KEYS)
    revised = _pick_str(entry, _REVISED_KEYS)

    if not b64 and not url and isinstance(entry.get("image"), dict):
        nested = entry["image"]
        b64 = _pick_str(nested, _B64_KEYS)
        url = _pick_str(nested, _URL_KEYS)

    if not b64 and not url:
        return None

    out: Dict[str, str] = {}
    if b64:
        out["b64"] = b64
    if url:
        out["url"] = url
    if revised:
        out["revised_prompt"] = revised
    return out


def normalize_gateway_image_response(payload: Any) -> List[Dict[str, str]]:
    if not isinstance(payload, dict):
        item = normalize_image_entry(payload)
        return [item] if item else []

    buckets = [
        payload.get("data"),
        payload.get("images"),
        payload.get("output"),
        payload.get("results"),
        payload.get("artifacts"),
        payload.get("result"),
    ]
    for bucket in buckets:
        entries: List[Any] = []
        if isinstance(bucket, list):
            entries = bucket
        elif isinstance(bucket, dict):
            for key in ("data", "images", "items", "output", "results"):
                candidate = bucket.get(key)
                if isinstance(candidate, list):
                    entries = candidate
                    break
        if entries:
            normalized = [normalize_image_entry(e) for e in entries]
            items = [i for i in normalized if i is not None]
            if items:
                return items

    single = normalize_image_entry(payload)
    return [single] if single else []


def extract_error_message(response: Any) -> str:
    try:
        data = response.json()
        if isinstance(data, dict):
            err = data.get("error")
            if isinstance(err, dict) and err.get("message"):
                return str(err["message"])
            for k in ("message", "detail"):
                if data.get(k):
                    return str(data[k])
    except Exception:
        pass
    text = getattr(response, "text", "") or ""
    return text[:300] or f"HTTP {getattr(response, 'status_code', 'unknown')}"


def resolve_item_bytes(
    item: Dict[str, str],
    allowed_host: str,
    allowed_port: int = 443,
    http_get: Optional[Callable[..., Any]] = None,
    timeout: int = 120,
) -> bytes:
    if "b64" in item:
        raw = item["b64"]
        if raw.startswith("data:") and "," in raw:
            raw = raw.split(",", 1)[1]
        return base64.b64decode(raw)
    if "url" in item:
        _validate_same_host_image_url(item["url"], allowed_host, allowed_port)
        getter = http_get or (requests.get if requests else None)
        if getter is None:
            raise RuntimeError("requests is required to download remote image URLs.")
        res = getter(
            item["url"],
            headers={"User-Agent": DEFAULT_USER_AGENT},
            timeout=timeout,
            allow_redirects=False,
        )
        if 300 <= res.status_code < 400:
            raise RuntimeError(f"Refusing redirect ({res.status_code}) while downloading image URL.")
        if res.status_code >= 400:
            raise RuntimeError(f"Failed to download image URL ({res.status_code}).")
        return res.content
    raise ValueError("Image item contains neither 'b64' nor 'url'.")


def pil_images_to_comfy_batch(pil_images: List[Any]) -> Any:
    """Convert a list of PIL RGB images to ComfyUI IMAGE tensor [B, H, W, 3] float32 in [0, 1]."""
    if np is None:
        raise RuntimeError("numpy is required to construct ComfyUI image tensors.")
    if not pil_images:
        raise ValueError("No images decoded from gateway response.")

    base_w, base_h = pil_images[0].size
    arrays = []
    for img in pil_images:
        rgb = img.convert("RGB")
        if rgb.size != (base_w, base_h):
            rgb = rgb.resize((base_w, base_h), Image.Resampling.LANCZOS)
        arr = np.asarray(rgb, dtype=np.float32) / 255.0
        arrays.append(arr)

    stacked = np.stack(arrays, axis=0)
    if torch is not None:
        return torch.from_numpy(stacked)
    return stacked


def comfy_image_to_png_bytes(image_tensor: Any) -> bytes:
    """Convert the first frame of a ComfyUI IMAGE tensor [B, H, W, C] or [H, W, C] into PNG bytes."""
    if np is None or Image is None:
        raise RuntimeError("numpy and Pillow are required to encode ComfyUI images.")
    arr = image_tensor.detach().cpu().numpy() if hasattr(image_tensor, "detach") else np.asarray(image_tensor)
    if arr.ndim == 4:
        arr = arr[0]
    arr = np.clip(arr * 255.0, 0, 255).astype(np.uint8)
    pil_img = Image.fromarray(arr)
    buf = io.BytesIO()
    pil_img.save(buf, format="PNG")
    return buf.getvalue()


def comfy_mask_to_png_bytes(mask_tensor: Any) -> bytes:
    """Convert a ComfyUI MASK tensor [B, H, W] or [H, W] to RGBA PNG where mask>0.5 is transparent (OpenAI edit spec)."""
    if np is None or Image is None:
        raise RuntimeError("numpy and Pillow are required to encode ComfyUI masks.")
    arr = mask_tensor.detach().cpu().numpy() if hasattr(mask_tensor, "detach") else np.asarray(mask_tensor)
    if arr.ndim == 3:
        arr = arr[0]
    h, w = arr.shape
    rgba = np.zeros((h, w, 4), dtype=np.uint8)
    # OpenAI /v1/images/edits treats alpha == 0 as editable region
    alpha = np.where(arr > 0.5, 0, 255).astype(np.uint8)
    rgba[..., 3] = alpha
    pil_img = Image.fromarray(rgba, mode="RGBA")
    buf = io.BytesIO()
    pil_img.save(buf, format="PNG")
    return buf.getvalue()


def _decode_items_to_tensor(
    items: List[Dict[str, str]],
    allowed_host: str,
    allowed_port: int = 443,
    http_get: Optional[Callable[..., Any]] = None,
    timeout: int = 120,
) -> Tuple[Any, str]:
    if Image is None:
        raise RuntimeError("Pillow is required to decode image responses.")
    pil_images = []
    revised_prompts = []
    for item in items:
        raw_bytes = resolve_item_bytes(
            item,
            allowed_host=allowed_host,
            allowed_port=allowed_port,
            http_get=http_get,
            timeout=timeout,
        )
        pil_images.append(Image.open(io.BytesIO(raw_bytes)))
        if item.get("revised_prompt"):
            revised_prompts.append(item["revised_prompt"])
    tensor = pil_images_to_comfy_batch(pil_images)
    return tensor, "\n".join(revised_prompts)


class OpenAIImageRelayGenerate:
    """Text-to-image node for an operator-configured OpenAI-compatible /v1/images/generations endpoint."""

    @classmethod
    def INPUT_TYPES(cls) -> Dict[str, Any]:
        return {
            "required": {
                "prompt": ("STRING", {"multiline": True, "default": ""}),
                "model": (PRESET_MODELS, {"default": "gpt-image-2.6-lite"}),
                "size": (PRESET_SIZES, {"default": "1024x1024"}),
                "n": ("INT", {"default": 1, "min": 1, "max": 8, "step": 1}),
                "api_key": ("STRING", {"default": "", "placeholder": "sk-... (or set SIXSIXCODE_API_KEY)"}),
            },
            "optional": {
                "custom_model": ("STRING", {"default": "", "placeholder": "Overrides model dropdown when set"}),
                "quality": (["default", "low", "medium", "high", "standard", "hd"], {"default": "default"}),
                "seed": ("INT", {"default": 0, "min": 0, "max": 0xFFFFFFFFFFFFFFFF}),
                "timeout_sec": ("INT", {"default": 180, "min": 15, "max": 600}),
            },
        }

    RETURN_TYPES = ("IMAGE", "STRING")
    RETURN_NAMES = ("image", "revised_prompt")
    FUNCTION = "generate"
    CATEGORY = "API/OpenAI Image Relay"

    def generate(
        self,
        prompt: str,
        model: str,
        size: str,
        n: int,
        api_key: str,
        custom_model: str = "",
        quality: str = "default",
        seed: int = 0,
        timeout_sec: int = 180,
        http_post: Optional[Callable[..., Any]] = None,
        http_get: Optional[Callable[..., Any]] = None,
    ) -> Tuple[Any, str]:
        del seed  # Used by ComfyUI cache invalidation when re-rolling prompts
        if not prompt.strip():
            raise ValueError("Prompt must not be empty.")
        api_root, allow_openai_env = resolve_base_url()
        token = resolve_api_key(api_key, allow_openai_env=allow_openai_env)
        parsed_root = urlparse(api_root)
        allowed_host = parsed_root.hostname or ""
        allowed_port = parsed_root.port or 443
        endpoint = f"{api_root}/images/generations"
        chosen_model = custom_model.strip() or model

        payload: Dict[str, Any] = {
            "model": chosen_model,
            "prompt": prompt,
            "n": int(n),
        }
        if size and size != "auto":
            payload["size"] = size
        if quality and quality != "default":
            payload["quality"] = quality

        poster = http_post or (requests.post if requests else None)
        if poster is None:
            raise RuntimeError("requests is required to call the image API.")

        response = poster(
            endpoint,
            headers={
                "Authorization": f"Bearer {token}",
                "Content-Type": "application/json",
                "User-Agent": DEFAULT_USER_AGENT,
            },
            json=payload,
            timeout=timeout_sec,
        )
        if response.status_code >= 400:
            raise RuntimeError(
                f"Gateway error ({response.status_code}) at {endpoint}: {extract_error_message(response)}"
            )

        items = normalize_gateway_image_response(response.json())
        if not items:
            raise RuntimeError(f"No images returned by {endpoint}")
        return _decode_items_to_tensor(
            items,
            allowed_host=allowed_host,
            allowed_port=allowed_port,
            http_get=http_get,
            timeout=timeout_sec,
        )


class OpenAIImageRelayEdit:
    """Image-to-image / masked edit node for an operator-configured OpenAI-compatible /v1/images/edits endpoint."""

    @classmethod
    def INPUT_TYPES(cls) -> Dict[str, Any]:
        return {
            "required": {
                "image": ("IMAGE",),
                "prompt": ("STRING", {"multiline": True, "default": ""}),
                "model": (PRESET_MODELS, {"default": "gpt-image-2.6-lite"}),
                "size": (PRESET_SIZES, {"default": "1024x1024"}),
                "n": ("INT", {"default": 1, "min": 1, "max": 4, "step": 1}),
                "api_key": ("STRING", {"default": "", "placeholder": "sk-... (or set SIXSIXCODE_API_KEY)"}),
            },
            "optional": {
                "mask": ("MASK",),
                "custom_model": ("STRING", {"default": ""}),
                "seed": ("INT", {"default": 0, "min": 0, "max": 0xFFFFFFFFFFFFFFFF}),
                "timeout_sec": ("INT", {"default": 180, "min": 15, "max": 600}),
            },
        }

    RETURN_TYPES = ("IMAGE", "STRING")
    RETURN_NAMES = ("image", "revised_prompt")
    FUNCTION = "edit"
    CATEGORY = "API/OpenAI Image Relay"

    def edit(
        self,
        image: Any,
        prompt: str,
        model: str,
        size: str,
        n: int,
        api_key: str,
        mask: Any = None,
        custom_model: str = "",
        seed: int = 0,
        timeout_sec: int = 180,
        http_post: Optional[Callable[..., Any]] = None,
        http_get: Optional[Callable[..., Any]] = None,
    ) -> Tuple[Any, str]:
        del seed
        if not prompt.strip():
            raise ValueError("Prompt must not be empty.")
        api_root, allow_openai_env = resolve_base_url()
        token = resolve_api_key(api_key, allow_openai_env=allow_openai_env)
        parsed_root = urlparse(api_root)
        allowed_host = parsed_root.hostname or ""
        allowed_port = parsed_root.port or 443
        endpoint = f"{api_root}/images/edits"
        chosen_model = custom_model.strip() or model

        files: Dict[str, Tuple[str, bytes, str]] = {
            "image": ("input.png", comfy_image_to_png_bytes(image), "image/png"),
        }
        if mask is not None:
            files["mask"] = ("mask.png", comfy_mask_to_png_bytes(mask), "image/png")

        form_data: Dict[str, str] = {
            "model": chosen_model,
            "prompt": prompt,
            "n": str(int(n)),
        }
        if size and size != "auto":
            form_data["size"] = size

        poster = http_post or (requests.post if requests else None)
        if poster is None:
            raise RuntimeError("requests is required to call the image API.")

        response = poster(
            endpoint,
            headers={
                "Authorization": f"Bearer {token}",
                "User-Agent": DEFAULT_USER_AGENT,
            },
            data=form_data,
            files=files,
            timeout=timeout_sec,
        )
        if response.status_code >= 400:
            raise RuntimeError(
                f"Gateway error ({response.status_code}) at {endpoint}: {extract_error_message(response)}"
            )

        items = normalize_gateway_image_response(response.json())
        if not items:
            raise RuntimeError(f"No edited images returned by {endpoint}")
        return _decode_items_to_tensor(
            items,
            allowed_host=allowed_host,
            allowed_port=allowed_port,
            http_get=http_get,
            timeout=timeout_sec,
        )


NODE_CLASS_MAPPINGS = {
    "OpenAIImageRelayGenerate": OpenAIImageRelayGenerate,
    "OpenAIImageRelayEdit": OpenAIImageRelayEdit,
}

NODE_DISPLAY_NAME_MAPPINGS = {
    "OpenAIImageRelayGenerate": "OpenAI Compatible Image Generate (Relay)",
    "OpenAIImageRelayEdit": "OpenAI Compatible Image Edit (Relay)",
}
