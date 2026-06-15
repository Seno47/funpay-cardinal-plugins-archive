# FunPay Cardinal Plugins Archive

Archive of Python plugins and companion tools I built for FunPay Cardinal, marketplace order automation and game-service delivery flows.

These projects are published as a public-safe portfolio archive. They show the product logic, automation scenarios and integrations, but they are not guaranteed to work with current versions of FunPay Cardinal, FunPay, Telegram or external APIs without review and updates.

## Author

Built by Alexander / Ivagakura.

- Website: [ivagakura.com](https://ivagakura.com)
- Telegram: [@Ivagakura](https://t.me/Ivagakura)
- Telegram channel: [Ivagakura Projects](https://t.me/ivagakura_projects)
- GitHub: [Seno47](https://github.com/Seno47)

## Archive Status

> [!IMPORTANT]
> This repository contains old versions. Before real use, review the code, update dependencies, check current platform APIs and test everything in a separate environment.

No private tokens, cookies, API keys or production configuration files are included. Runtime secrets should be configured only locally and never committed to Git.

## What's Inside

| Folder | Type | Description |
| --- | --- | --- |
| `plugins/gpt-auto-sells` | FunPay Cardinal plugin | Sells GPT request balance, tracks buyer credits and sends prompts to an OpenAI-compatible API. |
| `plugins/durak-funpay-transfer` | FunPay Cardinal plugin | Automates Durak Online credit transfer orders through buyer chat instructions and room flows. |
| `plugins/steam-auto-points` | FunPay Cardinal plugin | Collects a Steam profile link from the buyer and sends an order to an external Steam points API. |
| `plugins/auto-robux` | FunPay Cardinal plugin | Automates Roblox Robux delivery through the GamePass purchase flow. |
| `tools/durak-token-manager` | Standalone Telegram bot/tool | Manages Durak Online token pools and credit movement between accounts. |

## General Setup

For Cardinal plugins:

1. Install and configure FunPay Cardinal.
2. Copy the selected plugin file from `plugins/*/` into the Cardinal plugins directory.
3. Start Cardinal.
4. Open the plugin menu in the Telegram control panel.
5. Fill local settings: API keys, tokens, cookies, proxies, limits and message templates.
6. Test the flow with safe values before using it with real orders.

For `tools/durak-token-manager`:

1. Install the Python dependencies used by the script.
2. Create a Telegram bot and configure its token locally.
3. Fill the local token/account groups.
4. Run it in a separate test environment first.

## Notes

- The original project shape is preserved where possible.
- Public copies are cleaned from private credentials and private endpoints.
- Some APIs, category IDs, marketplace behavior and Cardinal internals may have changed.
- Use automation responsibly and only where you are allowed to automate the relevant flow.

## Русский

Это архив старых версий моих плагинов и инструментов для FunPay Cardinal и похожих сценариев автоматизации заказов.

Код опубликован как часть портфолио: можно посмотреть архитектуру, логику сценариев, работу с заказами, Telegram-управление и интеграции. Перед реальным использованием код нужно проверить, обновить под актуальные API и протестировать отдельно.

Автор: Александр / Ivagakura.

- Сайт: [ivagakura.com](https://ivagakura.com)
- Telegram: [@Ivagakura](https://t.me/Ivagakura)
- Канал с проектами: [Ivagakura Projects](https://t.me/ivagakura_projects)
- GitHub: [Seno47](https://github.com/Seno47)
