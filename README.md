# fitness-log-agent

在本機執行的 Discord bot：讀取指定頻道裡的身體組成報告照片（例如 InBody），用 `claude -p` 讀出體重、體脂率、肌肉量，記錄到 Excel，並回覆跟這個人上一筆的增減。

## 功能

- **讀取身體組成照片**：在指定頻道傳身體組成報告照片（例如 InBody），用 `claude -p` 讀出體重、體脂率、肌肉量，記錄到 Excel，照片另存。不是身體組成報告的照片會回覆「這不是身體組成報告，是○○」，不記錄。
- **跟自己上一筆比較增減**：回覆讀到的數字，以及跟自己上一筆的變化（例如 體重 -0.5kg、體脂率 -0.8%）；第一筆會回「這是你的第一筆紀錄」。
- **用 user id 分人**：用 Discord user id 區分每個人的紀錄，每個人只跟自己比較。
- **`!紀錄` 查詢最近 5 筆**：列出自己最近 5 筆紀錄，新的在上面。
- **`!說明`**：列出用法。

只記錄數字，不提供健康建議。

## 安裝與執行

1. 複製 `.env.example` 為 `.env`，填入 `DISCORD_TOKEN`、`CHANNEL_ID`、`CLAUDE_MODEL`、`DATA_DIR`
2. Discord Developer Portal 打開 **Message Content Intent**
3. 安裝：`uv sync`
4. 執行：`uv run python bot.py`
5. 測試：`uv run pytest`

設計與安全防護說明見 `docs/architecture.md`，需求見 `docs/requirements.md`。
