# ComfyUI-OpenAI-Image-Relay

> **Language / 语言**：**English** | [简体中文](./README.zh-CN.md)

[![Open In Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/66code-cc/ComfyUI-OpenAI-Image-Relay/blob/main/notebooks/66code_5li_draft_plus_colab_upscale.ipynb)

Clean ComfyUI custom nodes for **any OpenAI-compatible `/v1/images/generations` & `/v1/images/edits` gateway** — supporting configurable `base_url`, automatic `b64_json` / remote URL / nested response normalization, batch outputs, and image-to-image + mask editing.

> **Try it in 30 seconds (no local ComfyUI required):** Click **Open In Colab** above to run the hybrid workflow — generate 4× 1K draft compositions cheaply via API (e.g. ¥0.005/image `-lite` presets) and upscale only the winner on Colab GPU with Real-ESRGAN.

---

## Included Nodes

| Display Name | Endpoint | Highlights |
|---|---|---|
| **OpenAI Compatible Image Generate (Relay)** | `POST /v1/images/generations` | Configurable `base_url`, preset + `custom_model` override, `n=1..8` batch tensor output, `seed` for cache re-roll |
| **OpenAI Compatible Image Edit (Relay)** | `POST /v1/images/edits` | Connects directly to ComfyUI `IMAGE` and optional `MASK` inputs for background swaps, restyling, and inpainting |

---

## Installation

### Via ComfyUI Manager
1. Open **ComfyUI Manager → Install via Git URL**.
2. Paste this repository URL and restart ComfyUI.

### Manual
```bash
cd ComfyUI/custom_nodes
git clone https://github.com/66code-cc/ComfyUI-OpenAI-Image-Relay.git
cd ComfyUI-OpenAI-Image-Relay
pip install -r requirements.txt
```

---

## Configuration

Set `OPENAI_API_KEY` in your environment (recommended so workflows don't leak keys when shared), or fill `api_key` in the node.

### Tested Gateway Example: 66code

Maintained by [66code](https://66code.cc), works with any OpenAI-compatible gateway:

- **Base URL**: `https://api.66code.cc/v1`
- **Budget 1K presets (`-lite`)**: 7 exact SKUs (`gpt-image-2-lite`, `gpt-image-2.5-lite`, `gpt-image-2.5-flare-lite`, `gpt-image-2.5-sunburst-lite`, `gpt-image-2.6-lite`, `gpt-image-2.6-flare-lite`, `gpt-image-2.6-sunburst-lite`), **¥0.005 / image** (1K only, ¥5 per 1,000 images; check live pricing at `GET https://api.66code.cc/api/v1/pricing/models`)
- **Enterprise tier (`-ent`) & other image models**: `gpt-image-*-ent` at **¥0.20 / image**, `nano-banana-3` at **¥0.12 / image**, earlier `nano-banana*` SKUs at **¥0.10 / image** (always check the live public pricing API for real-time rates across all 149 models)
- **Trial credit**: New accounts receive ¥0.80 credit (≈ 160 images at the ¥0.005 1K `-lite` tier; higher tiers consume proportionally more)
- **Region notice**: Service availability follows upstream provider supported regions (mainland China is not on the supported region list).

For official OpenAI or self-hosted New API / Sub2API, simply replace `base_url` (e.g. `https://api.openai.com/v1`) and pick or type your model ID in `custom_model`.

---

## Image API Benchmarks & Troubleshooting

- **ComfyUI Hybrid Workflow Guide (English)**: [66code.cc/en/integrations/comfyui-openai-image-node.html](https://66code.cc/en/integrations/comfyui-openai-image-node.html?utm_source=github&utm_medium=readme&utm_campaign=comfyui_relay) ([中文指南](https://66code.cc/integrations/comfyui.html))
- **Commercial Image Comparison**: [Seedream 5.5 vs Nano Banana 3 vs Grok Imagine 2.0 vs GPT-Image 2.6 Lite](https://66code.cc/en/seedream-5-5-vs-nano-banana-3-vs-gpt-image-2-6.html?utm_source=github&utm_medium=readme&utm_campaign=comfyui_relay)
- **Troubleshooting**: [Fix Fake Checkerboard Transparency, White Halo & 524 Timeouts](https://66code.cc/en/troubleshooting/gpt-image-transparent-background-fix.html?utm_source=github&utm_medium=readme&utm_campaign=comfyui_relay)

## Related 66code-cc Open-Source Projects

- [`66code-cc/66code-examples`](https://github.com/66code-cc/66code-examples) — Minimal cURL, Python (streaming), Node.js & image generation examples plus Claude Code / Codex / Cursor configs
- [`66code-cc/mcp-openai-image`](https://github.com/66code-cc/mcp-openai-image) — Zero-dep MCP server for image generation & masked editing inside Claude Code, Cursor, Cline & Cherry Studio
- [`66code-cc/llm-downgrade-check`](https://github.com/66code-cc/llm-downgrade-check) — Zero-dep CLI to test OpenAI & Anthropic relays for model fidelity drift

## Tests

```bash
python -m unittest discover -s tests -v
```

## License

MIT
