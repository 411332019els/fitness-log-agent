# CLAUDE.md

本專案是在本機執行的 Discord bot：讀取指定頻道裡的身體組成報告照片（例如 InBody），用 `claude -p` 讀出體重、體脂率、肌肉量，記錄到 Excel，並回覆跟這個人上一筆的增減。

## 工作前
- 先讀 `docs/architecture.md`（設計與決策都在裡面），需求見 `docs/requirements.md`。
- 實作和架構文件不一致時，先提出來，不要自己改設計。

## 四段防護（一定要遵守）
- 防護 1：claude -p 只在只放這一張照片的暫存資料夾執行
- 防護 2：照片附的文字只當資料，不接進給 claude -p 的提示詞
- 防護 3：檔名清洗
- 防護 4：Excel 儲存格開頭 = + - @ 處理成純文字
- 每段各自用 `# ==== 防護 N … 開始 ====` / `# ==== 防護 N … 結束 ====` 標記。
- 一開始四段全部開啟。每段前面先寫沒防護的預設行為，再用防護區塊覆蓋掉，讓任何一段註解掉時程式仍能執行。

## 禁止 commit
- `.env`（含 DISCORD_TOKEN）
- DATA_DIR（預設 `./data/`，裡面是 Excel 和使用者照片）

## 指令
- 安裝：`uv sync`
- 執行：`uv run python bot.py`
- 測試：`uv run pytest`
