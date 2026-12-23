"""RSS에서 AI 뉴스 제목과 링크를 모아 글 하나를 만듭니다. (파이썬 기본 기능만 사용)"""
import json
import re
import sys
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime
from pathlib import Path

# (출처 이름, RSS 주소, AI 관련 제목만 고를지)
FEEDS = [
    ("AI타임스", "https://www.aitimes.com/rss/allArticle.xml", False),
    ("GeekNews", "https://feeds.feedburner.com/geeknews-feed", True),
    ("OpenAI", "https://openai.com/news/rss.xml", False),
    ("Hugging Face", "https://huggingface.co/blog/feed.xml", False),
]
KEYWORDS = re.compile(
    r"\b(AI|LLM|GPT|Claude|Gemini|OpenAI|Anthropic|RAG|MCP)|인공지능|머신러닝|딥러닝|에이전트|언어 ?모델",
    re.IGNORECASE,
)
PER_FEED = 4  # 출처마다 최대 몇 개
HOURS = 26  # 최근 몇 시간 안의 뉴스 (실행이 늦어질 때를 위한 여유 2시간 포함)

KST = timezone(timedelta(hours=9))
POSTS = Path("src/content/docs/posts")
AUTHOR = "뉴스봇"


def parse_date(text):
    text = (text or "").strip()
    try:
        date = datetime.fromisoformat(text)
    except ValueError:
        try:
            date = parsedate_to_datetime(text)
        except (TypeError, ValueError):
            return None
    # 시간대가 없으면(AI타임스) 한국 시각으로 봅니다.
    return date if date.tzinfo else date.replace(tzinfo=KST)


def read_feed(url):
    request = urllib.request.Request(url, headers={"User-Agent": "knowledge-commit-newsbot"})
    with urllib.request.urlopen(request, timeout=30) as response:
        root = ET.fromstring(response.read())
    for item in root.iter():
        if item.tag.split("}")[-1] not in ("item", "entry"):
            continue
        data = {}
        for child in item:
            tag = child.tag.split("}")[-1]
            value = child.text or ""
            if tag == "link" and child.get("href"):
                if child.get("rel", "alternate") != "alternate":
                    continue
                value = child.get("href")
            data.setdefault(tag, value.strip())
        date = data.get("pubDate") or data.get("published") or data.get("updated")
        yield " ".join(data.get("title", "").split()), data.get("link", ""), parse_date(date)


def escape(title):
    return re.sub(r"([\\`*_\[\]<>&|~])", r"\\\1", title)


def main():
    now = datetime.now(timezone.utc)
    posted = "".join(p.read_text(encoding="utf-8") for p in POSTS.glob("*.md"))
    sections, failed = [], 0
    for name, url, only_ai in FEEDS:
        try:
            items = list(read_feed(url))
        except Exception as error:  # 한 곳이 실패해도 나머지는 계속합니다.
            print(f"::warning::{name} 읽기 실패: {error}")
            failed += 1
            continue
        lines = []
        for title, link, date in items:
            if not title or not date or not re.fullmatch(r"https?://[^\s<>]+", link):
                continue
            if now - date > timedelta(hours=HOURS) or f"<{link}>" in posted:
                continue
            if only_ai and not KEYWORDS.search(title):
                continue
            lines.append(f"- [{escape(title)}](<{link}>)")
            if len(lines) == PER_FEED:
                break
        print(f"{name}: {len(lines)}개")
        if lines:
            sections.append(f"## {name}\n\n" + "\n".join(lines))

    if failed == len(FEEDS):
        sys.exit("모든 피드를 읽지 못했습니다.")
    if not sections:
        print("새 뉴스가 없어 글을 만들지 않습니다.")
        return

    topics = [t["name"] for t in json.loads(Path("src/data/topics.json").read_text(encoding="utf-8"))]
    topic = next((t for t in topics if "AI" in t.upper()), "")
    today = now.astimezone(KST)
    title = f"AI 뉴스 모음 {today.month}월 {today.day}일"
    post = (
        f"---\ntitle: {json.dumps(title, ensure_ascii=False)}\n"
        f"topic: {json.dumps(topic, ensure_ascii=False)}\nauthor: {AUTHOR}\n---\n\n"
        "자동으로 모은 소식입니다. 제목을 누르면 원문으로 이동합니다.\n\n" + "\n\n".join(sections) + "\n"
    )
    POSTS.mkdir(parents=True, exist_ok=True)
    path = POSTS / f"{now:%Y-%m-%d-%H%M%S}.md"
    path.write_text(post, encoding="utf-8")
    print(f"작성: {path}")


if __name__ == "__main__":
    main()
