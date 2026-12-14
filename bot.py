"""進入點：Discord 事件、佇列、worker、指令。啟動：uv run python bot.py"""
from __future__ import annotations

import asyncio
import logging
import sys
from dataclasses import dataclass
from pathlib import Path

import discord

import replies
from analyzer import AnalyzeError, InvalidResult, analyze
from config import Config, load_config
from storage import ExcelLockedError, Storage

log = logging.getLogger("bot")

MAX_BYTES = 10 * 1024 * 1024
IMAGE_EXT = (".jpg", ".jpeg", ".png", ".webp")
CMD_RECORDS = "!紀錄"
CMD_HELP = "!說明"

E_WAIT = "⏳"
E_OK = "✅"
E_FAIL = "❌"


@dataclass
class Job:
    kind: str  # "photo" | "records" | "help"
    message: discord.Message
    attachment: discord.Attachment | None = None


def _is_image(att: discord.Attachment) -> bool:
    ct = (att.content_type or "").lower()
    return ct.startswith("image/") or att.filename.lower().endswith(IMAGE_EXT)


class FitnessBot(discord.Client):
    def __init__(self, cfg: Config):
        intents = discord.Intents.default()
        intents.message_content = True
        super().__init__(intents=intents)
        self.cfg = cfg
        self.storage = Storage(cfg.data_dir)
        self.queue: asyncio.Queue[Job] = asyncio.Queue()

    async def setup_hook(self) -> None:
        self.worker_task = asyncio.create_task(self.worker())

    async def on_ready(self) -> None:
        log.info("已登入為 %s，監聽頻道 %s", self.user, self.cfg.channel_id)
        if self.get_channel(self.cfg.channel_id) is None:
            log.warning("找不到 CHANNEL_ID 對應的頻道（bot 可能沒有權限或不在該伺服器）")

    # ---------- 收訊息 ----------

    async def on_message(self, message: discord.Message) -> None:
        if message.channel.id != self.cfg.channel_id or message.author.bot:
            return

        text = message.content.strip()
        if text == CMD_RECORDS:
            job = Job("records", message)
        elif text == CMD_HELP:
            job = Job("help", message)
        else:
            att = next((a for a in message.attachments if _is_image(a)), None)
            if att is None:
                return
            job = Job("photo", message, att)

        await self._react(message, E_WAIT)
        await self.queue.put(job)

    # ---------- worker ----------

    async def worker(self) -> None:
        while True:
            job = await self.queue.get()
            try:
                if job.kind == "photo":
                    ok = await self.handle_photo(job)
                elif job.kind == "records":
                    rows = self.storage.recent(str(job.message.author.id), 5)
                    await self._reply(job.message, replies.format_recent(rows))
                    ok = True
                else:
                    await self._reply(job.message, replies.HELP_TEXT)
                    ok = True
                await self._react(job.message, E_OK if ok else E_FAIL)
            except Exception:
                log.exception("處理工作失敗（message %s）", job.message.id)
                try:
                    await self._reply(job.message, replies.ERROR)
                except Exception:
                    log.exception("回覆錯誤訊息失敗")
                await self._react(job.message, E_FAIL)
            finally:
                await self._unreact(job.message, E_WAIT)
                self.queue.task_done()

    async def handle_photo(self, job: Job) -> bool:
        msg, att = job.message, job.attachment
        assert att is not None

        if att.size > MAX_BYTES:
            await self._reply(msg, replies.TOO_BIG)
            return False

        data = await att.read()
        photo: Path | None = self.storage.save_photo(data, att.filename, msg.id, msg.created_at)
        recorded = False
        try:
            caption = msg.content.strip()
            if caption:
                log.info("照片附文（只記 log，不送給 claude）：%r", caption)

            try:
                result = await analyze(
                    photo,
                    caption,
                    data_dir=self.cfg.data_dir,
                    model=self.cfg.claude_model,
                    claude_bin=self.cfg.claude_bin,
                )
            except (AnalyzeError, InvalidResult) as e:
                log.warning("讀不出來（message %s）：%s", msg.id, e)
                await self._reply(msg, replies.UNCLEAR)
                return False

            if not result["is_body_composition"]:
                await self._reply(msg, replies.format_not_body_composition(result["description"]))
                return False

            rec = {
                "ts": msg.created_at.astimezone().strftime("%Y-%m-%d %H:%M:%S"),
                "user_id": str(msg.author.id),
                "display_name": msg.author.display_name,
                "weight_kg": result["weight_kg"],
                "body_fat_pct": result["body_fat_pct"],
                "muscle_kg": result["muscle_kg"],
                "photo": self.storage.photo_rel(photo),
            }
            try:
                prev = await self.storage.append_record(rec)
            except ExcelLockedError:
                await self._reply(msg, replies.LOCKED)
                return False
            recorded = True

            await self._reply(msg, replies.format_recorded(rec, prev))
            return True
        finally:
            if not recorded:
                self.storage.delete_photo(photo)

    # ---------- Discord 小工具 ----------

    async def _reply(self, message: discord.Message, text: str) -> None:
        await message.reply(
            text, mention_author=False, allowed_mentions=discord.AllowedMentions.none()
        )

    async def _react(self, message: discord.Message, emoji: str) -> None:
        try:
            await message.add_reaction(emoji)
        except discord.HTTPException as e:
            log.warning("加 reaction 失敗：%s", e)

    async def _unreact(self, message: discord.Message, emoji: str) -> None:
        try:
            if self.user is not None:
                await message.remove_reaction(emoji, self.user)
        except discord.HTTPException as e:
            log.warning("移除 reaction 失敗：%s", e)


def main() -> None:
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")  # type: ignore[attr-defined]
        except Exception:
            pass
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )
    cfg = load_config()
    FitnessBot(cfg).run(cfg.discord_token, log_handler=None)


if __name__ == "__main__":
    main()
