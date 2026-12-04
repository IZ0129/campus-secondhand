"""时间工具：全库统一的时间字符串格式。"""
from datetime import datetime, timedelta

FMT = "%Y-%m-%d %H:%M:%S"


def now_str() -> str:
    return datetime.now().strftime(FMT)


def now() -> datetime:
    return datetime.now()


def parse(value: str | None) -> datetime | None:
    if not value:
        return None
    try:
        return datetime.strptime(value, FMT)
    except ValueError:
        return None


def hours_before(hours: int) -> str:
    return (datetime.now() - timedelta(hours=hours)).strftime(FMT)


def humanize(value: str | None) -> str:
    """把时间转成「3 分钟前」这类可读文案，列表页使用。"""
    moment = parse(value)
    if moment is None:
        return ""
    delta = datetime.now() - moment
    seconds = int(delta.total_seconds())
    if seconds < 60:
        return "刚刚"
    if seconds < 3600:
        return f"{seconds // 60} 分钟前"
    if seconds < 86400:
        return f"{seconds // 3600} 小时前"
    if seconds < 86400 * 7:
        return f"{seconds // 86400} 天前"
    return moment.strftime("%Y-%m-%d")
