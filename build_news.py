"""통신사 RSS를 모아 site/index.html 한 장을 만든다. (표준 라이브러리만 사용)"""
import html
import re
import sys
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime
from pathlib import Path

KST = timezone(timedelta(hours=9))
CATEGORIES = [("politics", "정치"), ("economy", "경제"), ("society", "사회"), ("sports", "스포츠")]
SOURCES = {
    "연합뉴스": "https://www.yna.co.kr/rss/{}.xml",
    "뉴시스": "https://www.newsis.com/RSS/{}.xml",
}
HOURS = 24          # 최근 몇 시간 기사를 볼지
TOP_N = 10          # 분야별 표시 개수
SIMILARITY = 0.45   # 제목이 이 이상 비슷하면 같은 사건으로 묶음
# 의견 기사, 단순 공지 등은 제외
SKIP = re.compile(r"[\[<【(](사설|칼럼|기고|시론|기자수첩|데스크|인사|부고|부음|동정|게시판|포토|사진|화보|영상|날씨|오늘의 ?(일정|운세))")


def fetch(url):
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (personal-rss-reader)"})
    with urllib.request.urlopen(req, timeout=20) as res:
        return res.read()


def parse_date(text):
    if not text:
        return None
    try:
        d = parsedate_to_datetime(text.strip())
    except (TypeError, ValueError):
        try:
            d = datetime.fromisoformat(text.strip())
        except ValueError:
            return None
    return d if d.tzinfo else d.replace(tzinfo=KST)


def parse_feed(data, source):
    items = []
    for node in ET.fromstring(data).iter("item"):
        title = html.unescape((node.findtext("title") or "").strip())
        link = (node.findtext("link") or "").strip()
        date = parse_date(node.findtext("pubDate") or node.findtext("{http://purl.org/dc/elements/1.1/}date"))
        if title and link.startswith(("http://", "https://")) and not SKIP.search(title):
            items.append({"title": title, "link": link, "date": date, "source": source})
    return items


def bigrams(title):
    t = re.sub(r"\[[^\]]*\]|<[^>]*>|[^0-9A-Za-z가-힣一-龥]", "", title)
    return {t[i:i + 2] for i in range(len(t) - 1)}


def similar(a, b):
    if not a or not b:
        return 0.0
    return 2 * len(a & b) / (len(a) + len(b))


def rank(items):
    """비슷한 제목끼리 묶고, 여러 곳에서 많이 다룬 순으로 정렬."""
    oldest = datetime.min.replace(tzinfo=KST)
    items = sorted(items, key=lambda x: x["date"] or oldest, reverse=True)
    groups = []
    for item in items:
        grams = bigrams(item["title"])
        for g in groups:
            if similar(grams, g["grams"]) >= SIMILARITY:
                g["items"].append(item)
                break
        else:
            groups.append({"grams": grams, "items": [item]})

    def score(g):
        sources = {i["source"] for i in g["items"]}
        head = g["items"][0]
        breaking = any("속보" in i["title"] for i in g["items"])
        return (len(sources) * 3 + len(g["items"]) + breaking, head["date"] or oldest)

    return sorted(groups, key=score, reverse=True)[:TOP_N]


def collect(key, now):
    items, errors = [], []
    for source, pattern in SOURCES.items():
        url = pattern.format(key)
        try:
            found = parse_feed(fetch(url), source)
            found = [i for i in found if not i["date"] or now - i["date"] <= timedelta(hours=HOURS)]
            print(f"{source} {key}: {len(found)}건")
            items += found
            if not found:
                errors.append(source)
        except Exception as e:  # 한 곳이 실패해도 나머지는 계속
            print(f"{source} {key}: 실패 - {e}", file=sys.stderr)
            errors.append(source)
    return items, errors


def render(sections, now):
    esc = html.escape
    tabs, panels = [], []
    for n, (key, name, groups, errors) in enumerate(sections):
        tabs.append(f'<button data-k="{key}" class="{"on" if n == 0 else ""}">{name}</button>')
        rows = []
        for g in groups:
            head = g["items"][0]
            meta = [" · ".join(sorted({i["source"] for i in g["items"]}))]
            if head["date"]:
                meta.append(head["date"].astimezone(KST).strftime("%m/%d %H:%M"))
            if len(g["items"]) > 1:
                meta.append(f'관련 {len(g["items"])}건')
            rows.append(f'<li><a href="{esc(head["link"])}" target="_blank" rel="noopener">{esc(head["title"])}</a>'
                        f'<small>{esc(" | ".join(meta))}</small></li>')
        note = f'<p class="warn">가져오지 못한 곳: {esc(", ".join(errors))}</p>' if errors else ""
        body = f'<ol>{"".join(rows)}</ol>' if rows else "<p>표시할 기사가 없습니다.</p>"
        panels.append(f'<section id="{key}" class="{"on" if n == 0 else ""}">{note}{body}</section>')

    return f"""<!DOCTYPE html>
<html lang="ko"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="robots" content="noindex">
<title>아침 뉴스</title>
<style>
:root{{color-scheme:light dark}}
body{{font-family:system-ui,sans-serif;margin:0 auto;max-width:640px;line-height:1.45}}
header{{position:sticky;top:0;background:Canvas;padding:12px 16px 0;border-bottom:1px solid #8884}}
h1{{font-size:20px;margin:0}} small{{display:block;opacity:.6;font-size:12px;margin-top:4px}}
nav{{display:flex;margin-top:8px}}
nav button{{flex:1;background:none;border:0;border-bottom:3px solid transparent;padding:10px;font-size:16px;color:inherit}}
nav button.on{{border-color:#2f6fed;font-weight:700}}
section{{display:none;padding:0 16px}} section.on{{display:block}}
ol{{padding-left:22px}} li{{padding:10px 0;border-bottom:1px solid #8882}}
a{{color:inherit;text-decoration:none;font-size:17px}} a:visited{{opacity:.55}}
.warn{{font-size:13px;color:#c60}}
</style></head><body>
<header><h1>아침 뉴스</h1><small>{now.strftime("%Y-%m-%d %H:%M")} 갱신</small><nav>{"".join(tabs)}</nav></header>
{"".join(panels)}
<script>
document.querySelectorAll("nav button").forEach(function(b){{
  b.onclick=function(){{
    document.querySelectorAll("nav button,section").forEach(function(e){{e.classList.remove("on")}});
    b.classList.add("on");document.getElementById(b.dataset.k).classList.add("on");scrollTo(0,0);
  }};
}});
</script></body></html>"""


def main():
    now = datetime.now(KST)
    sections, total = [], 0
    for key, name in CATEGORIES:
        items, errors = collect(key, now)
        total += len(items)
        sections.append((key, name, rank(items), errors))
    if not total:
        sys.exit("기사를 하나도 가져오지 못했습니다. 기존 페이지를 유지합니다.")
    out = Path("site")
    out.mkdir(exist_ok=True)
    (out / "index.html").write_text(render(sections, now), encoding="utf-8")


if __name__ == "__main__":
    main()
