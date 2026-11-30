import asyncio
import re
from collections.abc import AsyncIterator
from datetime import date, timedelta

from app.ai.calendar import lookup_calendar
from app.schemas.chat import ChatTurn


DATE_PATTERN = re.compile(r"(?<!\d)(\d{4})\s*[年/-]\s*(\d{1,2})\s*[月/-]\s*(\d{1,2})(?:\s*[日号])?(?!\d)")


def _date_in(text: str) -> date | None:
    match = DATE_PATTERN.search(text)
    return date(*map(int, match.groups())) if match else None


def _calendar_target(turns: list[ChatTurn], question: str) -> date | None:
    target = _date_in(question)
    if target:
        return target

    if any(word in question for word in ("第二天", "下一天", "前一天", "后一天")):
        offset = -1 if "前一天" in question else 1
        for turn in reversed(turns):
            target = _date_in(turn.answer) or _date_in(turn.question)
            if target:
                return target + timedelta(days=offset)

    for word, offset in (("后天", 2), ("明天", 1), ("昨天", -1), ("今天", 0)):
        if word in question:
            return date.today() + timedelta(days=offset)
    return None


async def demo_events(turns: list[ChatTurn], question: str) -> AsyncIterator[tuple[str, str]]:
    try:
        target = _calendar_target(turns, question)
        if target:
            yield "tool", "search_calendar"
            answer = lookup_calendar(target.isoformat())
        else:
            answer = "本地演示支持日历查询。试试「2026 年 12 月 1 日是星期几？」，然后追问「那第二天呢？」。"
    except (ValueError, OverflowError):
        answer = "这个日期无效。请输入一个真实存在的日期，例如 2026-12-01。"

    for position in range(0, len(answer), 8):
        await asyncio.sleep(0.025)
        yield "delta", answer[position:position + 8]
