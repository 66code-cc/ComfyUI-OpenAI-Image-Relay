import base64
import io
import unittest
from types import SimpleNamespace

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
        tensor, revised = node.generate(
            prompt="minimal ceramic mug on warm wood table",
            model="gpt-image-2.6-lite",
            size="1024x1024",
            n=2,
            base_url="https://api.66code.cc",
            api_key="sk-unit-test",
            http_post=fake_post,
        )

        self.assertEqual(captured["url"], "https://api.66code.cc/v1/images/generations")
        self.assertEqual(captured["json"]["model"], "gpt-image-2.6-lite")
        self.assertEqual(captured["auth"], "Bearer sk-unit-test")
        self.assertEqual(tuple(tensor.shape), (2, 6, 8, 3))
        self.assertEqual(revised, "p1\np2")

    def test_edit_node_sends_multipart_with_mask_and_downloads_url(self):
        out_png = _make_png_bytes(8, 8, (10, 200, 30))
        captured = {}

        def fake_post(url, headers=None, data=None, files=None, timeout=None):
            captured["url"] = url
            captured["data"] = data
            captured["files"] = set(files.keys())
            return SimpleNamespace(
                status_code=200,
                json=lambda: {"data": [{"url": "https://cdn.example.test/out.png"}]},
            )

        def fake_get(url, headers=None, timeout=None):
            captured["download_url"] = url
            return SimpleNamespace(status_code=200, content=out_png)

        src_image = np.zeros((1, 8, 8, 3), dtype=np.float32)
        src_mask = np.ones((1, 8, 8), dtype=np.float32)

        node = nodes.OpenAIImageRelayEdit()
        tensor, _ = node.edit(
            image=src_image,
            prompt="replace background with dark marble",
            model="gpt-image-2.6",
            size="1024x1024",
            n=1,
            base_url="https://api.66code.cc/v1",
            api_key="sk-unit-test",
            mask=src_mask,
            http_post=fake_post,
            http_get=fake_get,
        )

        self.assertEqual(captured["url"], "https://api.66code.cc/v1/images/edits")
        self.assertEqual(captured["files"], {"image", "mask"})
        self.assertEqual(captured["download_url"], "https://cdn.example.test/out.png")
        self.assertEqual(tuple(tensor.shape), (1, 8, 8, 3))


if __name__ == "__main__":
    unittest.main()
