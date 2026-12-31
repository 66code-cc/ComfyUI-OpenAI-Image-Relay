# ComfyUI-OpenAI-Image-Relay（通用 OpenAI 兼容生图/改图节点）

> **语言 / Language**：[English](./README.md) | **简体中文**

[![Open In Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/66code-cc/ComfyUI-OpenAI-Image-Relay/blob/main/notebooks/66code_5li_draft_plus_colab_upscale.ipynb)

面向**任意 OpenAI 兼容 `/v1/images/generations` 与 `/v1/images/edits` 网关**的轻量 ComfyUI 自定义节点。支持通过环境变量 `OPENAI_BASE_URL` / `SIXSIXCODE_BASE_URL` 配置网关地址、自动兼容 `b64_json` / 同源 HTTPS 图片 URL / 嵌套结构返回、批量张量输出，以及接 ComfyUI `IMAGE` 与 `MASK` 完成图生图和蒙版局部重绘。

> **免本地安装 · 30 秒云端试玩**：点击上方 **Open In Colab** 即可运行「5 厘 1K API 批量抽构图 + Colab GPU Real-ESRGAN 精选图超分」混合工作流笔记本。

---

## 包含节点

| 节点显示名 | 接口路径 | 核心特性 |
|---|---|---|
| **OpenAI Compatible Image Generate (Relay)** | `POST /v1/images/generations` | 环境变量配置网关地址、内置预设 + `custom_model` 覆盖、`n=1..8` 批量张量输出、支持 `seed` 触发重新抽卡 |
| **OpenAI Compatible Image Edit (Relay)** | `POST /v1/images/edits` | 直连 ComfyUI `IMAGE` 与可选 `MASK` 输入，支持换背景、风格重绘与局部 Inpainting |

---

## 安装方式

### 方式一：通过 ComfyUI Manager 安装
1. 打开 **ComfyUI Manager → Install via Git URL**。
2. 粘贴仓库地址 `https://github.com/66code-cc/ComfyUI-OpenAI-Image-Relay` 并重启 ComfyUI。

### 方式二：手动克隆
```bash
cd ComfyUI/custom_nodes
git clone https://github.com/66code-cc/ComfyUI-OpenAI-Image-Relay.git
cd ComfyUI-OpenAI-Image-Relay
pip install -r requirements.txt
```

---

## 配置说明

默认使用 66code 网关（`https://api.66code.cc/v1`）时，请通过环境变量 `SIXSIXCODE_API_KEY` 注入密钥（或在节点面板填写 `api_key`）。出于安全考虑，**仅当显式设置了 `OPENAI_BASE_URL` 时才会读取 `OPENAI_API_KEY`**，避免官方 OpenAI 密钥被意外发送到默认中转站。

如需切换其他 OpenAI 兼容网关（如 OpenAI 官方），请在启动 ComfyUI 前设置 **`OPENAI_BASE_URL`**（配合 `OPENAI_API_KEY`）或 **`SIXSIXCODE_BASE_URL`**（配合 `SIXSIXCODE_API_KEY`）。节点不将 `base_url` 暴露为工作流字段，且仅允许 `https://` 与同域名同端口的图片 URL 下载（禁用重定向）。

### 已验证网关示例：66code

本节点由 [66code](https://66code.cc) 维护，兼容任意 OpenAI 协议网关：

- **Base URL**：`https://api.66code.cc/v1`（默认值；可通过 `OPENAI_BASE_URL` / `SIXSIXCODE_BASE_URL` 覆盖）
- **1K 轻享预设（`-lite`）**：7 个精确 SKU（`gpt-image-2-lite`、`gpt-image-2.5-lite`、`gpt-image-2.5-flare-lite`、`gpt-image-2.5-sunburst-lite`、`gpt-image-2.6-lite`、`gpt-image-2.6-flare-lite`、`gpt-image-2.6-sunburst-lite`），**¥0.005 / 张**（1K 规格；实时价目见 `GET https://api.66code.cc/api/v1/pricing/models`）
- **企业档（`-ent`）与其他生图模型**：`gpt-image-*-ent` 为 **¥0.20 / 张**，`nano-banana-3` 为 **¥0.12 / 张**，早期 `nano-banana*` 为 **¥0.10 / 张**（实时价目覆盖全部 149 个模型）
- **体验额度**：新账号含 ¥0.80 体验金（约合 1K `-lite` 档 160 张）
- **地区合规说明**：网关服务可用地区遵循上游厂商支持范围（中国大陆不在支持地区列表内）。

如需接 OpenAI 官方或其他 HTTPS OpenAI 兼容网关，在启动 ComfyUI 前设置 `OPENAI_BASE_URL`（如 `https://api.openai.com/v1`）并在 `custom_model` 中填入对应模型 ID 即可。

---

## 66code-cc 相关开源项目

- [`66code-cc/66code-examples`](https://github.com/66code-cc/66code-examples/blob/main/README.zh-CN.md) — GPT-6.3 Astra / Claude Fable 5.2 / 生图零依赖示例代码与客户端配置手册
- [`66code-cc/mcp-openai-image`](https://github.com/66code-cc/mcp-openai-image/blob/main/README.zh-CN.md) — Claude Code / Cursor / Cline / Cherry Studio 零依赖 MCP 生图改图服务
- [`66code-cc/llm-downgrade-check`](https://github.com/66code-cc/llm-downgrade-check/blob/main/README.zh-CN.md) — 零依赖命令行中转站降智自测工具

## 单元测试与开源协议

```bash
python -m unittest discover -s tests -v
```

MIT License
