import base64
import io
import os
import unittest
from types import SimpleNamespace
from unittest.mock import patch

import numpy as np
from PIL import Image

import nodes


def _make_png_bytes(width: int = 8, height: int = 6, color=(20, 120, 220)) -> bytes:
    buf = io.BytesIO()
    Image.new("RGB", (width, height), color).save(buf, format="PNG")
    return buf.getvalue()


class TestOpenAIImageRelayNodes(unittest.TestCase):
    def test_normalize_base_url(self):
        self.assertEqual(nodes.normalize_base_url("https://api.66code.cc"), "https://api.66code.cc/v1")
        self.assertEqual(nodes.normalize_base_url("https://api.66code.cc/v1/"), "https://api.66code.cc/v1")

    def test_resolve_base_url_env_and_rejects_unsafe_urls(self):
        with patch.dict(os.environ, {}, clear=True):
            self.assertEqual(nodes.resolve_base_url(), ("https://api.66code.cc/v1", False))

        with patch.dict(os.environ, {"OPENAI_BASE_URL": "https://api.openai.com"}, clear=True):
            self.assertEqual(nodes.resolve_base_url(), ("https://api.openai.com/v1", True))

        with patch.dict(os.environ, {"SIXSIXCODE_BASE_URL": "https://relay.example.test/v1/"}, clear=True):
            self.assertEqual(nodes.resolve_base_url(), ("https://relay.example.test/v1", False))

        for bad_url in (
            "http://127.0.0.1:8188/v1",
            "http://api.66code.cc/v1",
            "file:///etc/passwd",
            "https://user:pass@api.66code.cc/v1",
            "https://api.66code.cc/v1?x=1",
            "https://api.66code.cc/v1#frag",
        ):
            with self.assertRaises(ValueError, msg=bad_url):
                nodes.normalize_base_url(bad_url)

    def test_openai_api_key_not_sent_to_default_relay(self):
        # Default 66code relay: OPENAI_API_KEY must be ignored (raise if SIXSIXCODE_API_KEY unset)
        with patch.dict(os.environ, {"OPENAI_API_KEY": "sk-official-openai"}, clear=True):
            api_root, allow_openai = nodes.resolve_base_url()
            self.assertEqual(api_root, "https://api.66code.cc/v1")
            self.assertFalse(allow_openai)
            with self.assertRaises(ValueError):
                nodes.resolve_api_key("", allow_openai_env=allow_openai)

        # Default 66code relay with SIXSIXCODE_API_KEY + OPENAI_API_KEY: must pick SIXSIXCODE_API_KEY only
        with patch.dict(
            os.environ,
            {"OPENAI_API_KEY": "sk-official-openai", "SIXSIXCODE_API_KEY": "sk-66code-relay"},
            clear=True,
        ):
            _, allow_openai = nodes.resolve_base_url()
            self.assertEqual(nodes.resolve_api_key("", allow_openai_env=allow_openai), "sk-66code-relay")

        # Explicit SIXSIXCODE_BASE_URL without OPENAI_BASE_URL: still must NOT send OPENAI_API_KEY
        with patch.dict(
            os.environ,
            {"SIXSIXCODE_BASE_URL": "https://relay.example.test/v1", "OPENAI_API_KEY": "sk-official-openai"},
            clear=True,
        ):
            _, allow_openai = nodes.resolve_base_url()
            self.assertFalse(allow_openai)
            with self.assertRaises(ValueError):
                nodes.resolve_api_key("", allow_openai_env=allow_openai)

        # Explicit OPENAI_BASE_URL: permits OPENAI_API_KEY
        with patch.dict(
            os.environ,
            {"OPENAI_BASE_URL": "https://api.openai.com/v1", "OPENAI_API_KEY": "sk-official-openai"},
            clear=True,
        ):
            _, allow_openai = nodes.resolve_base_url()
            self.assertTrue(allow_openai)
            self.assertEqual(nodes.resolve_api_key("", allow_openai_env=allow_openai), "sk-official-openai")

    def test_input_types_do_not_expose_base_url_widget(self):
        for cls in (nodes.OpenAIImageRelayGenerate, nodes.OpenAIImageRelayEdit):
            schema = cls.INPUT_TYPES()
            self.assertNotIn("base_url", schema.get("required", {}))
            self.assertNotIn("base_url", schema.get("optional", {}))

    def test_resolve_item_bytes_enforces_same_host_https_and_no_redirects(self):
        png = _make_png_bytes()
        calls = []

        def ok_get(url, headers=None, timeout=None, allow_redirects=True):
            calls.append((url, allow_redirects))
            return SimpleNamespace(status_code=200, content=png)

        data = nodes.resolve_item_bytes(
            {"url": "https://api.66code.cc/files/out.png"},
            allowed_host="api.66code.cc",
            allowed_port=443,
            http_get=ok_get,
        )
        self.assertEqual(data, png)
        self.assertEqual(calls, [("https://api.66code.cc/files/out.png", False)])

        for bad_img_url in (
            "http://api.66code.cc/files/out.png",
            "https://127.0.0.1:8188/view",
            "https://169.254.169.254/latest/meta-data/",
            "https://cdn.other-host.test/out.png",
            "https://api.66code.cc:8443/files/out.png",
            "https://user:pass@api.66code.cc/files/out.png",
        ):
            with self.assertRaises(ValueError, msg=bad_img_url):
                nodes.resolve_item_bytes(
                    {"url": bad_img_url},
                    allowed_host="api.66code.cc",
                    allowed_port=443,
                    http_get=ok_get,
                )

        def redirect_get(url, headers=None, timeout=None, allow_redirects=True):
            self.assertFalse(allow_redirects)
            return SimpleNamespace(status_code=302, content=b"")

        with self.assertRaises(RuntimeError):
            nodes.resolve_item_bytes(
                {"url": "https://api.66code.cc/files/redirect.png"},
                allowed_host="api.66code.cc",
                allowed_port=443,
                http_get=redirect_get,
            )

    def test_normalize_response_variants(self):
        b64 = base64.b64encode(_make_png_bytes()).decode("ascii")
        items_a = nodes.normalize_gateway_image_response(
            {"data": [{"b64_json": b64, "revised_prompt": "studio light"}]}
        )
        self.assertEqual(len(items_a), 1)
        self.assertEqual(items_a[0]["revised_prompt"], "studio light")

        items_b = nodes.normalize_gateway_image_response(
            {"output": {"images": [f"data:image/png;base64,{b64}"]}}
        )
        self.assertEqual(len(items_b), 1)
        self.assertEqual(items_b[0]["b64"], b64)

    def test_generate_node_returns_batch_tensor(self):
        png_a = base64.b64encode(_make_png_bytes(8, 6, (255, 0, 0))).decode("ascii")
        png_b = base64.b64encode(_make_png_bytes(16, 12, (0, 255, 0))).decode("ascii")
        captured = {}

        def fake_post(url, headers=None, json=None, timeout=None):
            captured["url"] = url
            captured["json"] = json
            captured["auth"] = headers["Authorization"]
            return SimpleNamespace(
                status_code=200,
                json=lambda: {
                    "data": [
                        {"b64_json": png_a, "revised_prompt": "p1"},
                        {"b64_json": png_b, "revised_prompt": "p2"},
                    ]
                },
            )

        node = nodes.OpenAIImageRelayGenerate()
        with patch.dict(os.environ, {"OPENAI_BASE_URL": "https://api.66code.cc"}, clear=True):
            tensor, revised = node.generate(
                prompt="minimal ceramic mug on warm wood table",
                model="gpt-image-2.6-lite",
                size="1024x1024",
                n=2,
                api_key="sk-unit-test",
                http_post=fake_post,
            )

        self.assertEqual(captured["url"], "https://api.66code.cc/v1/images/generations")
        self.assertEqual(captured["json"]["model"], "gpt-image-2.6-lite")
        self.assertEqual(captured["auth"], "Bearer sk-unit-test")
        self.assertEqual(tuple(tensor.shape), (2, 6, 8, 3))
        self.assertEqual(revised, "p1\np2")

    def test_edit_node_sends_multipart_with_mask_and_downloads_same_host_url(self):
        out_png = _make_png_bytes(8, 8, (10, 200, 30))
        captured = {}

        def fake_post(url, headers=None, data=None, files=None, timeout=None):
            captured["url"] = url
            captured["data"] = data
            captured["files"] = set(files.keys())
            return SimpleNamespace(
                status_code=200,
                json=lambda: {"data": [{"url": "https://api.66code.cc/files/out.png"}]},
            )

        def fake_get(url, headers=None, timeout=None, allow_redirects=True):
            captured["download_url"] = url
            captured["allow_redirects"] = allow_redirects
            return SimpleNamespace(status_code=200, content=out_png)

        src_image = np.zeros((1, 8, 8, 3), dtype=np.float32)
        src_mask = np.ones((1, 8, 8), dtype=np.float32)

        node = nodes.OpenAIImageRelayEdit()
        with patch.dict(os.environ, {"SIXSIXCODE_BASE_URL": "https://api.66code.cc/v1"}, clear=True):
            tensor, _ = node.edit(
                image=src_image,
                prompt="replace background with dark marble",
                model="gpt-image-2.6",
                size="1024x1024",
                n=1,
                api_key="sk-unit-test",
                mask=src_mask,
                http_post=fake_post,
                http_get=fake_get,
            )

        self.assertEqual(captured["url"], "https://api.66code.cc/v1/images/edits")
        self.assertEqual(captured["files"], {"image", "mask"})
        self.assertEqual(captured["download_url"], "https://api.66code.cc/files/out.png")
        self.assertFalse(captured["allow_redirects"])
        self.assertEqual(tuple(tensor.shape), (1, 8, 8, 3))


if __name__ == "__main__":
    unittest.main()
