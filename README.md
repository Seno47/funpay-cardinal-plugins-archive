# FunPay Cardinal Plugins Archive

Archived Python projects for FunPay Cardinal and related game automation tools.

This repository contains old public-safe copies of plugins and utilities I built for order automation, buyer communication, API integrations and delivery flows. The code is published as an archive of my work, not as a guaranteed ready-to-run product.

> [!IMPORTANT]
> This is an archive of old versions. Before real use, review the code and update it for current Cardinal, FunPay, Telegram and external service APIs.

> [!IMPORTANT]
> Это архив старых версий. Перед реальным использованием код нужно проверить и обновить под текущие API Cardinal, FunPay, Telegram и внешних сервисов.

## Status

These versions may be outdated. Some marketplace pages, external APIs, game APIs, Telegram bot libraries or Cardinal internals could have changed after these files were written. Before real use, review the code, check current platform rules, update dependencies and test everything on a separate account/environment.

Secrets are intentionally not included. Configure tokens, cookies, API keys and proxies only in local runtime config files.

## Projects

| Folder | Type | What it does |
| --- | --- | --- |
| `plugins/gpt-auto-sells` | FunPay Cardinal plugin | Sells GPT request balance, tracks buyer credits and sends prompts to OpenAI-compatible API. |
| `plugins/durak-funpay-transfer` | FunPay Cardinal plugin | Automates Durak Online credit transfer flow from a FunPay order. |
| `plugins/steam-auto-points` | FunPay Cardinal plugin | Collects a Steam profile link from the buyer and sends an order to an external Steam points API. |
| `plugins/auto-robux` | FunPay Cardinal plugin | Automates Roblox Robux delivery through buyer GamePass purchase flow. |
| `tools/durak-token-manager` | Standalone Telegram bot/tool | Manages Durak Online token pools and credit movement between accounts. |

## General Setup

1. Install and configure FunPay Cardinal for plugin folders under `plugins/`.
2. Copy the selected plugin into Cardinal's plugin directory.
3. Start Cardinal and open the plugin settings in the Telegram control panel.
4. Fill local config values: API keys, tokens, cookies, proxies, templates and limits.
5. Test with low-risk values before enabling real orders.

The standalone `tools/durak-token-manager` script is not a Cardinal plugin. It needs its own Telegram bot token and runtime config.

## Notes

- The repository keeps the original project shape where possible, with only public-safety cleanup for secrets/endpoints.
- Runtime configuration files are ignored by git.
- No warranty is provided; use responsibly and only where you are allowed to automate the relevant flows.
