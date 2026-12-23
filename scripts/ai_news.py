"""제미나이, 클로드, GPT 소식과 벤치마크 점수를 모읍니다. (파이썬 기본 기능만 사용)

1. 소식 글: RSS에서 제목과 링크를 모아 GPT, Gemini, Claude 그룹에 글을 하나씩 만들고,
   모델 이름이 없는 AI 소식은 "AI 뉴스 모음"으로 만듭니다. 같은 날 다시 실행하면
   새 글을 만들지 않고 그날 글에 이어 붙입니다.
2. 정리: 일주일이 지난 소식 글은 그룹별, 월별로 한 글에 합치고 원래 글은 지웁니다.
3. 점수 페이지: Epoch AI의 종합 점수(ECI)를 받아 ai-model-scores.md를 고칩니다.
"""
import csv
import io
import json
import re
import sys
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime
from pathlib import Path

# 하위 그룹 이름(groups.json과 같아야 함)과, 제목에서 그 모델을 찾는 단어
MODELS = {
    "Gemini": re.compile(r"제미나이|gemini|딥마인드|deepmind", re.I),
    "Claude": re.compile(r"클로드|claude|앤트로픽|anthropic", re.I),
    "GPT": re.compile(r"지피티|gpt|오픈\s?AI|openai", re.I),
}
GENERAL = re.compile(r"\b(AI|LLM|RAG|MCP)|인공지능|머신러닝|딥러닝|에이전트|언어 ?모델", re.I)
PER_SOURCE = 5  # "AI 뉴스 모음"에서 출처마다 최대 몇 개
# (출처 이름, RSS 주소, 공식 소식이면 모델 이름 / 언론이면 None)
FEEDS = [
    ("Google", "https://blog.google/products/gemini/rss/", "Gemini"),
    ("Google DeepMind", "https://deepmind.google/blog/rss.xml", "Gemini"),
    ("Claude 공식", "https://claude.com/changelog/rss.xml", "Claude"),
    ("OpenAI", "https://openai.com/news/rss.xml", "GPT"),
    ("AI타임스", "https://www.aitimes.com/rss/allArticle.xml", None),
    ("GeekNews", "https://feeds.feedburner.com/geeknews-feed", None),
]
# 위에서부터 먼저 맞는 분류로 들어갑니다.
CATEGORIES = [
    ("벤치마크·성능", re.compile(r"벤치마크|벤치 |리더보드|점수|성능|benchmark|leaderboard|\w*bench\b|ARC-AGI|LMArena", re.I)),
    ("신모델·출시", re.compile(r"출시|공개|신모델|새 모델|선보|introducing|launch|releas|available|preview", re.I)),
    ("그 밖의 소식", re.compile("")),
]
PER_CATEGORY = 4  # 분류마다 최대 몇 개
HOURS = 26  # 최근 몇 시간 안의 소식 (실행이 늦어질 때를 위한 여유 2시간 포함)

SCORES_URL = "https://epoch.ai/data/eci_scores.csv"
SCORES_PER_MODEL = 5

KST = timezone(timedelta(hours=9))
POSTS = Path("src/content/docs/posts")
SCORES_PAGE = POSTS / "ai-model-scores.md"
AUTHOR = "뉴스봇"
INTRO = "자동으로 모은 소식입니다. 제목을 누르면 원문으로 이동합니다."
KEEP_DAYS = 7  # 며칠이 지나면 월별 글로 합칠지


def fetch(url):
    request = urllib.request.Request(url, headers={"User-Agent": "knowledge-commit-newsbot"})
    with urllib.request.urlopen(request, timeout=30) as response:
        return response.read()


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
    for item in ET.fromstring(fetch(url)).iter():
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


def find_model(title):
    """제목에 가장 먼저 나오는 모델을 고릅니다."""
    found = [(m.start(), name) for name, words in MODELS.items() if (m := words.search(title))]
    return min(found)[1] if found else None


def escape(text):
    return re.sub(r"([\\`*_\[\]<>&|~])", r"\\\1", text)


def write_post(path, title, body, group=""):
    topics = [t["name"] for t in json.loads(Path("src/data/topics.json").read_text(encoding="utf-8"))]
    topic = next((t for t in topics if "AI" in t.upper()), "")
    POSTS.mkdir(parents=True, exist_ok=True)
    group_line = f"group: {json.dumps(group, ensure_ascii=False)}\n" if group else ""
    path.write_text(
        f"---\ntitle: {json.dumps(title, ensure_ascii=False)}\n"
        f"topic: {json.dumps(topic, ensure_ascii=False)}\n{group_line}author: {AUTHOR}\n---\n\n{body}\n",
        encoding="utf-8",
    )
    print(f"작성: {path}")


def read_field(frontmatter, key):
    match = re.search(rf"^{key}:[ \t]*(.*)$", frontmatter, re.M)
    return match[1].strip().strip("\"'") if match else ""


def archive_old_news():
    """일주일이 지난 뉴스봇 글을 월별 글에 합칩니다. 친구들이 쓴 글은 건드리지 않습니다."""
    now = datetime.now(timezone.utc)
    # 오래된 글부터 위에 쌓아서 합친 글에서도 최신 날짜가 위로 옵니다.
    for path in sorted(POSTS.glob("2*.md")):
        try:
            written = datetime.strptime(path.stem, "%Y-%m-%d-%H%M%S").replace(tzinfo=timezone.utc)
        except ValueError:
            continue
        parts = re.match(r"---\r?\n(.*?)\r?\n---\r?\n(.*)", path.read_text(encoding="utf-8"), re.S)
        if not parts or now - written < timedelta(days=KEEP_DAYS):
            continue
        frontmatter, body = parts.groups()
        # 첨부파일을 단 글은 첨부가 사라지지 않게 그대로 둡니다.
        if read_field(frontmatter, "author") != AUTHOR or re.search(r"^files:(?!\s*\[\])", frontmatter, re.M):
            continue
        group = read_field(frontmatter, "group")
        day = written.astimezone(KST)
        target = POSTS / f"archive-{day:%Y-%m}-{group.lower() or 'general'}.md"
        # 소제목을 한 단계씩 낮추고 그 위에 날짜를 붙입니다.
        body = re.sub(r"^#", "##", body.replace(INTRO, "").strip(), flags=re.M)
        block = f"## {day.month}월 {day.day}일\n\n{body}"
        old = ""
        if target.exists():
            old = target.read_text(encoding="utf-8").split("---\n", 2)[2].replace(INTRO, "").strip()
        name = f"{group} 소식" if group else "AI 뉴스"
        title = f"{name} {day.year}년 {day.month}월"
        write_post(target, title, "\n\n".join(filter(None, [INTRO, block, old])), group)
        path.unlink()
        print(f"합침: {path.name} -> {target.name}")


def find_today_post(today, group):
    """오늘(한국 날짜) 이미 만든 같은 그룹의 뉴스봇 글을 찾습니다."""
    for path in sorted(POSTS.glob("2*.md")):
        try:
            written = datetime.strptime(path.stem, "%Y-%m-%d-%H%M%S").replace(tzinfo=timezone.utc)
        except ValueError:
            continue
        if written.astimezone(KST).date() != today.date():
            continue
        parts = path.read_text(encoding="utf-8").split("---", 2)
        if len(parts) == 3 and read_field(parts[1], "author") == AUTHOR and read_field(parts[1], "group") == group:
            return path
    return None


def add_to_post(path, blocks):
    """같은 소제목이 있으면 그 아래 맨 위에, 없으면 글 끝에 새 소식을 넣습니다."""
    text = path.read_text(encoding="utf-8").rstrip()
    for head, lines in blocks.items():
        if not lines:
            continue
        new = "\n".join(lines)
        heading = re.search(rf"^## {re.escape(head)}[ \t]*\n+", text + "\n", re.M)
        if heading:
            text = f"{text[:heading.start()]}## {head}\n\n{new}\n{text[heading.end():]}"
        else:
            text += f"\n\n## {head}\n\n{new}"
    path.write_text(text.rstrip() + "\n", encoding="utf-8")
    print(f"추가: {path}")


def collect_news():
    """소식 글을 만들고, 읽는 데 성공한 피드 수를 돌려줍니다."""
    now = datetime.now(timezone.utc)
    seen = "".join(p.read_text(encoding="utf-8") for p in POSTS.glob("*.md"))
    news = {model: {name: [] for name, _ in CATEGORIES} for model in MODELS}
    general = {}
    succeeded = 0
    for source, url, official in FEEDS:
        try:
            items = list(read_feed(url))
        except Exception as error:  # 한 곳이 실패해도 나머지는 계속합니다.
            print(f"::warning::{source} 읽기 실패: {error}")
            continue
        succeeded += 1
        count = 0
        for title, link, date in items:
            if not title or not date or not re.fullmatch(r"https?://[^\s<>]+", link):
                continue
            if now - date > timedelta(hours=HOURS) or f"<{link}>" in seen:
                continue
            model = official or find_model(title)
            if model:
                category = next(name for name, words in CATEGORIES if words.search(title))
                lines, limit, tail = news[model][category], PER_CATEGORY, f" ({source})"
            elif GENERAL.search(title):
                lines, limit, tail = general.setdefault(source, []), PER_SOURCE, ""
            else:
                continue
            if len(lines) < limit:
                lines.append(f"- [{escape(title)}](<{link}>){tail}")
                seen += f"<{link}>"
                count += 1
        print(f"{source}: {count}개")

    today = now.astimezone(KST)
    day = f"{today.month}월 {today.day}일"
    posts = [("AI 뉴스 모음", "", general)] + [(f"{m} 소식", m, c) for m, c in news.items()]
    for order, (name, group, blocks) in enumerate(posts):
        sections = [f"## {head}\n\n" + "\n".join(lines) for head, lines in blocks.items() if lines]
        if not sections:
            print(f"{name}: 새 소식 없음")
            continue
        if path := find_today_post(today, group):
            add_to_post(path, blocks)
            continue
        # 파일 이름이 겹치지 않게 1초씩 다르게 합니다.
        path = POSTS / f"{now + timedelta(seconds=order):%Y-%m-%d-%H%M%S}.md"
        write_post(path, f"{name} {day}", "\n\n".join([INTRO, *sections]), group)
    return succeeded


def update_scores():
    """점수 페이지를 고칩니다. 점수가 그대로면 파일도 그대로라 커밋되지 않습니다."""
    # 열 순서: 모델, 표시 이름, 점수, 하한, 상한, 공개일, 회사, 국가, 이용 방식, ...
    rows = list(csv.reader(io.StringIO(fetch(SCORES_URL).decode("utf-8-sig"))))[1:]
    scores = {model: [] for model in MODELS}
    for row in rows:
        try:
            name, score, low, high = row[1], *(float(v) for v in row[2:5])
            date, access = row[5][:10], row[8]
        except (IndexError, ValueError):
            continue
        if model := find_model(name):
            scores[model].append((score, low, high, name, date, access))
    if not all(scores.values()):
        raise ValueError("점수 파일 형식이 바뀌었습니다.")

    sections = []
    for model, items in scores.items():
        table = ["| 모델 | 점수 | 오차 범위 | 공개일 |", "|---|---:|---:|---|"]
        for score, low, high, name, date, access in sorted(items, reverse=True)[:SCORES_PER_MODEL]:
            limited = " (제한 공개)" if "limited" in access.lower() else ""
            table.append(f"| {escape(name)}{limited} | {score:.0f} | {low:.0f}~{high:.0f} | {date} |")
        sections.append(f"## {model}\n\n" + "\n".join(table))
    body = "\n\n".join([
        "여러 벤치마크 결과를 하나로 합친 종합 점수(ECI)입니다. 높을수록 좋고, 오차 범위가 겹치면 "
        "실력 차이가 뚜렷하지 않다는 뜻입니다. 회사별로 점수가 높은 모델 "
        f"{SCORES_PER_MODEL}개를 보여주며, 점수가 바뀌면 자동으로 고쳐집니다.",
        *sections,
        "출처: [Epoch AI, Epoch Capabilities Index](https://epoch.ai/eci) "
        "(크리에이티브 커먼즈 저작자표시, CC BY). 표로 정리하며 점수를 반올림했습니다.",
    ])
    write_post(SCORES_PAGE, "AI 모델 점수 비교", body)


def main():
    # 하나가 실패해도 나머지는 계속합니다.
    for name, job in [("지난 소식 합치기", archive_old_news), ("점수 읽기", update_scores)]:
        try:
            job()
        except Exception as error:
            print(f"::warning::{name} 실패: {error}")
    if not collect_news():
        sys.exit("모든 피드를 읽지 못했습니다.")


if __name__ == "__main__":
    main()
