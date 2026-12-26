# -*- coding: utf-8 -*-
"""
blog-count 엔진 — 네이버 블로그 글의 반응을 세는 파일 (표준 라이브러리만 쓴다)

브라우저가 읽어 온 글자를 숫자로 바꾸고, 두 갈래로 센 뒤 글감 파일과 보고서를 만든다.
네이버에는 접속하지 않는다.
  - 튄 글(outlier): 블로거 평소(최근 글 반응의 중앙값)의 몇 배인지 센다 · 최근 90일.
  - 요즘 화제(recent): 검색어마다 최근 30일 글을 반응이 큰 순서로 줄 세운다. 평소와 견주지 않는다.
  반응 = 공감 + 댓글.

────────────────────────────────────────────────────────────
명령 (어느 폴더에서 실행해도 된다 · 결과는 ~/blog-auto-agent/research/runs/ 아래에 쌓인다)
  (모든 명령에 --home <집> — 기록 폴더 · 기본 ~/blog-auto-agent · 시험 모드는 ~/blog-auto-agent-test)
  python blog_count.py new [--tag 분야] [--today 2026-12-13]
      → ~/blog-auto-agent/research/runs/[날짜-시각]/ 폴더를 만들고 그 위치를 한 줄로 낸다.
        --tag   : 지켜보는 조건의 이름(보통 분야). 같은 이름의 지난 런과 견준다. run.json 에 남는다.
        --today : 날짜 계산의 기준일(기본 오늘).
  python blog_count.py rank [런 폴더] [--ratio 3] [--min 10]
      → 런 폴더의 read.txt 를 읽어 ranked.json 을 쓰고 갈래마다 표로 보여 준다.
        튄 글: 배수가 높은 것부터 · 요즘 화제: 검색어마다 반응이 큰 것부터
        --ratio : 튄 글로 볼 배수(기본 3) · --min : 튄 글로 볼 최소 반응(기본 10)
  python blog_count.py diff [런 폴더] [--prev 지난 런 폴더]
      → 같은 --tag 의 바로 앞 런(ranked.json 이 있는 것)과 견주어 changes.json 을 쓴다.
        새로 튄 글 · 새 화제 글(지난번에 없던 주소) · 그대로인 것 · 안 보이게 된 것(개수).
        지난 런이 없으면 처음 실행으로 보고 모두 새것으로 센다. 마지막 줄 HAS_NEW=yes|no.
  python blog_count.py topics [런 폴더]
      → topics.json 을 읽어 글감 파일 topics.md 를 쓴다(「글감 고르기」가 받는 꼴).
        뜬 글의 숫자 · 배수 · 날짜는 ranked.json 에서, 기사 제목 · 언론사 · 날짜는 news.json 에서 붙인다.
  python blog_count.py report [런 폴더]
      → ranked.json · cards.json · news.json · topics.json · extra.json 을 읽어 report.html 을 만들고 위치를 낸다.
        없는 파일이 있어도 멈추지 않는다(그 장만 뺀다).

────────────────────────────────────────────────────────────
read.txt 의 꼴 (# 으로 시작하는 줄과 빈 줄은 건너뛴다 · 칸은 | 로 나눈다)
  # 튄 글 — 블로거마다 되풀이 (최근 글 12개)
  BLOGGER: 아이디 | 블로그 이름
  1 | 주소 | 올린 날짜 글자 | 공감 글자 | 댓글 글자 | 제목 | 본문 앞부분
  # 요즘 화제 — 검색어마다 되풀이 (검색 화면 위쪽 12개)
  SEARCH: 검색어
  1 | 주소 | 올린 날짜 글자 | 공감 글자 | 댓글 글자 | 제목 | 블로거 아이디 또는 이름

세는 규칙
  - 글자 → 숫자: "공감 12" → 12 · "1,234" → 1234 · "1.2만" → 12000 (천 · 만 · 억 · K · M 을 안다).
    "안 보임" · "미확인" · 빈칸은 숫자 없음으로 두고 버리지 않는다.
  - 날짜 글자: "2026. 11. 3." · "2026-11-03" · "3시간 전" · "어제" · "5일 전" 을 안다. 모르면 "날짜 모름".
  - 반응 = 공감 + 댓글. 둘 중 하나만 보이면 보이는 것만 더하고 "댓글 안 보임"처럼 적는다. 둘 다 없으면 반응 없음.
  - 튄 글: 평소 = 같은 블로거에서 자기 자신을 뺀 나머지 반응의 중앙값.
    반응이 보이는 글이 5개보다 적은 블로거는 "평소를 못 잼"으로 남긴다.
    배수 = 반응 ÷ 평소. --ratio 배 이상 · 반응 --min 이상 · 최근 90일 안(날짜 모름은 통과하되 표시)이면 튄 글.
  - 요즘 화제: 검색어마다 최근 30일 안 글을 반응이 큰 순서로. 날짜 모름은 그 아래, 30일 밖은 맨 아래("기간 밖").
  - 같은 묶음 안의 같은 주소는 한 번만 센다.
  - BLOGGER 나 SEARCH 중 한쪽이 없어도 멈추지 않는다 — 있는 갈래만 센다.
  - ranked.json 에는 줄마다 갈래(outlier · recent)와 읽은 글자 원문을 함께 남긴다.

────────────────────────────────────────────────────────────
런 폴더에서 함께 읽는 파일 (모두 UTF-8)
  news.json   [ { "keyword", "title", "press"(언론사), "date", "url", "summary", "numbers" } ]
  cards.json  [ { "purpose": "outlier" | "recent", "url", "blogger", "posted",
                  "title_how"(제목 짓는 법), "hook"(첫 문단 훅), "structure"(구성), "topic"(주제),
                  "why"(왜 떴나), "news": [기사 주소 …], "title"(내 블로그용 제목), "angle"(각도),
                  "evidence": [ … ] } ]
      숫자와 배수는 카드에 적지 않는다 — 엔진이 url 로 ranked.json 에서 찾아 붙인다.
  topics.json [ { "topic"(주제), "angle"(고른 각도), "titles": [제목 후보 …],
                  "grounds": [뜬 글 근거 한 줄 …], "posts": [뜬 글 주소 …], "news": [기사 주소 …],
                  "mine"(내 생각 · 없으면 "미정") } ]   — 글감 후보 3개
  extra.json  { "niche", "purposes", "benchmarks", "keywords" }  — 표지 · 글감 파일 머리

보고서(report.html) — 넘겨 보는 슬라이드 한 파일 (→ 다음 장 · ← 이전 장 · F 전체 화면)
  표지 · 한눈에 · 튄 글 순위 막대 · 카드마다 한 장 · 요즘 화제 · 관련 기사 · 글감 후보 · 전체 순위.
  모양은 report-deck(결과 슬라이드 기본값) 그대로다.
"""

import html
import json
import os
import re
import statistics
import sys
from datetime import date, datetime, timedelta

HOME_DIR = os.path.join(os.path.expanduser("~"), "blog-auto-agent", "research")
RUNS_DIR = os.path.join(HOME_DIR, "runs")
MIN_COUNT = 5
DEFAULT_RATIO = 3.0
DEFAULT_MIN = 10
OUTLIER_DAYS = 90
RECENT_DAYS = 30

UNITS = {"천": 1_000, "만": 10_000, "억": 100_000_000, "K": 1_000, "M": 1_000_000}
NUM_RE = re.compile(r"(\d[\d,]*(?:\.\d+)?)\s*(천|만|억|[KkMm])?")
NO_NUMBER_WORDS = ("안 보임", "안보임", "미확인")


def _ensure_utf8_stdout():
    for name in ("stdout", "stderr"):
        s = getattr(sys, name)
        try:
            if (s.encoding or "").lower().replace("-", "") != "utf8":
                s.reconfigure(encoding="utf-8")
        except Exception:
            pass


def slash(p):
    return os.path.abspath(p).replace("\\", "/")


def to_number(text):
    t = (text or "").strip()
    if not t or any(w in t for w in NO_NUMBER_WORDS):
        return None
    m = NUM_RE.search(t)
    if not m:
        return None
    n = float(m.group(1).replace(",", ""))
    unit = m.group(2)
    if unit:
        n *= UNITS[unit.upper() if unit in "km" else unit]
    return int(round(n))


def parse_date(text, today):
    t = (text or "").strip()
    if not t:
        return None
    m = re.search(r"(\d{4})\s*[.\-/]\s*(\d{1,2})\s*[.\-/]\s*(\d{1,2})", t)
    if m:
        try:
            return date(int(m.group(1)), int(m.group(2)), int(m.group(3)))
        except ValueError:
            return None
    if "방금" in t or re.search(r"\d+\s*(초|분|시간)\s*전", t):
        return today
    if "그저께" in t or "그제" in t:
        return today - timedelta(days=2)
    if "어제" in t:
        return today - timedelta(days=1)
    m = re.search(r"(\d+)\s*일\s*전", t)
    if m:
        return today - timedelta(days=int(m.group(1)))
    m = re.search(r"(\d+)\s*주\s*전", t)
    if m:
        return today - timedelta(days=7 * int(m.group(1)))
    return None


def read_json(path, default=None):
    if not os.path.exists(path):
        return default
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def write_json(path, data):
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=1)


def fmt_num(n):
    return "-" if n is None else f"{n:,}"


def fmt_ratio(r):
    return "-" if r is None else f"{r:.1f}배"


def run_today(run):
    meta = read_json(os.path.join(run, "run.json"), {}) or {}
    try:
        return date.fromisoformat(meta.get("today", ""))
    except ValueError:
        return date.today()


# ── new ──
def cmd_new(today_text, tag):
    today = date.fromisoformat(today_text) if today_text else date.today()
    os.makedirs(RUNS_DIR, exist_ok=True)
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    run = os.path.join(RUNS_DIR, stamp)
    n = 1
    while os.path.exists(run):
        n += 1
        run = os.path.join(RUNS_DIR, f"{stamp}-{n}")
    os.makedirs(run)
    write_json(os.path.join(run, "run.json"), {"today": today.isoformat(), "made": datetime.now().strftime("%Y-%m-%d %H:%M"),
                                               "tag": tag or ""})
    print(slash(run) + "/")


# ── diff ──
def watched_urls(ranked):
    """견줄 주소 — 튄 글과 요즘 화제(30일 안) 주소."""
    out = {"outlier": {}, "recent": {}}
    for it in ranked["outlier"]["items"]:
        if it["outlier"]:
            out["outlier"][it["url"]] = it
    for k in ranked["recent"]["keywords"]:
        for it in k["items"]:
            if it["in_window"] and it["reaction"] is not None:
                out["recent"].setdefault(it["url"], dict(it, keyword=k["keyword"]))
    return out


def find_prev(run, prev):
    if prev:
        return prev if os.path.isdir(prev) else None
    me = os.path.abspath(run).rstrip("\\/")
    tag = (read_json(os.path.join(me, "run.json"), {}) or {}).get("tag", "")
    parent = os.path.dirname(me)
    cands = []
    for name in os.listdir(parent):
        p = os.path.join(parent, name)
        if p == me or not os.path.isdir(p) or name >= os.path.basename(me):
            continue
        meta = read_json(os.path.join(p, "run.json"), {}) or {}
        if meta.get("tag", "") == tag and os.path.exists(os.path.join(p, "ranked.json")):
            cands.append(p)
    return max(cands) if cands else None


def cmd_diff(run, prev):
    ranked = read_json(os.path.join(run, "ranked.json"))
    if not ranked:
        print(f"멈춤: ranked.json 이 없다 — 먼저 rank 를 돌린다 ({slash(run)})")
        return 1
    now = watched_urls(ranked)
    p = find_prev(run, prev)
    res = {"first": p is None, "prev": slash(p) if p else None, "new_outlier": [], "new_recent": [],
           "kept_outlier": 0, "kept_recent": 0, "gone": 0}
    if p is None:
        res["new_outlier"] = [{"url": u, "title": it["title"], "blog_name": it["blog_name"], "ratio": it["ratio"], "reaction": it["reaction"]}
                              for u, it in now["outlier"].items()]
        res["new_recent"] = [{"url": u, "title": it["title"], "keyword": it["keyword"], "reaction": it["reaction"]}
                             for u, it in now["recent"].items()]
    else:
        old = watched_urls(read_json(os.path.join(p, "ranked.json")))
        for u, it in now["outlier"].items():
            if u in old["outlier"]:
                res["kept_outlier"] += 1
            else:
                res["new_outlier"].append({"url": u, "title": it["title"], "blog_name": it["blog_name"], "ratio": it["ratio"], "reaction": it["reaction"]})
        for u, it in now["recent"].items():
            if u in old["recent"]:
                res["kept_recent"] += 1
            else:
                res["new_recent"].append({"url": u, "title": it["title"], "keyword": it["keyword"], "reaction": it["reaction"]})
        res["gone"] = len([u for u in list(old["outlier"]) + list(old["recent"]) if u not in now["outlier"] and u not in now["recent"]])
    res["has_new"] = bool(res["new_outlier"] or res["new_recent"])
    write_json(os.path.join(run, "changes.json"), res)
    if res["first"]:
        print("지난 결과 없음 — 처음 실행으로 보고 모두 새것으로 센다")
    else:
        print(f"지난 결과: {res['prev']}")
    print(f"새로 튄 글 {len(res['new_outlier'])} · 새 화제 {len(res['new_recent'])} · 그대로 튄 글 {res['kept_outlier']} · 그대로 화제 {res['kept_recent']} · 안 보이게 됨 {res['gone']}")
    for x in res["new_outlier"]:
        print(f"  + 튄 글 {fmt_ratio(x['ratio'])} · {x['blog_name']} · {x['title'][:34]}")
    for x in res["new_recent"]:
        print(f"  + 화제 반응 {fmt_num(x['reaction'])} · {x['keyword']} · {x['title'][:34]}")
    print(f"HAS_NEW={'yes' if res['has_new'] else 'no'}")
    print(f"changes.json: {slash(os.path.join(run, 'changes.json'))}")
    return 0


# ── read.txt ──
def parse_read(path, warnings):
    groups = []  # {"purpose", "key", "name", "rows": [...]}
    cur = None
    with open(path, encoding="utf-8-sig") as f:
        for no, raw in enumerate(f, 1):
            line = raw.strip()
            if not line or line.startswith("#"):
                continue
            head = re.match(r"^(BLOGGER|SEARCH)\s*:\s*(.*)$", line, re.I)
            if head:
                kind = head.group(1).upper()
                parts = [p.strip() for p in head.group(2).split("|")]
                cur = {"purpose": "outlier" if kind == "BLOGGER" else "recent",
                       "key": parts[0], "name": parts[1] if len(parts) > 1 and parts[1] else parts[0], "rows": []}
                groups.append(cur)
                continue
            if cur is None:
                warnings.append(f"{no}번 줄: BLOGGER · SEARCH 줄보다 먼저 나와 건너뜀")
                continue
            parts = [p.strip() for p in line.split("|")]
            if len(parts) < 5:
                warnings.append(f"{no}번 줄: 칸이 모자라 건너뜀 — {line[:60]}")
                continue
            cur["rows"].append({"no": parts[0], "url": parts[1], "posted_raw": parts[2],
                                "likes_raw": parts[3], "comments_raw": parts[4],
                                "title": parts[5] if len(parts) > 5 else "",
                                "extra": " | ".join(parts[6:]) if len(parts) > 6 else "",
                                "line": no})
    return groups


def reaction_of(row):
    likes, comments = to_number(row["likes_raw"]), to_number(row["comments_raw"])
    note = []
    if likes is None and comments is None:
        return likes, comments, None, "반응 안 보임"
    if likes is None:
        note.append("공감 안 보임")
    if comments is None:
        note.append("댓글 안 보임")
    return likes, comments, (likes or 0) + (comments or 0), " · ".join(note)


def base_item(g, row, today):
    likes, comments, reaction, note = reaction_of(row)
    posted = parse_date(row["posted_raw"], today)
    return {"purpose": g["purpose"], "url": row["url"], "title": row["title"],
            "posted_raw": row["posted_raw"], "posted": posted.isoformat() if posted else None,
            "likes": likes, "comments": comments, "reaction": reaction,
            "likes_raw": row["likes_raw"], "comments_raw": row["comments_raw"], "note": note}


def dedupe(rows):
    seen, out = set(), []
    for r in rows:
        k = r["url"]
        if k and k in seen:
            continue
        seen.add(k)
        out.append(r)
    return out


def count_outlier(g, today, ratio_cut, min_reaction):
    items = [base_item(g, r, today) for r in dedupe(g["rows"])]
    for it in items:
        it.update({"blogger": g["key"], "blog_name": g["name"], "excerpt": ""})
    for it, r in zip(items, dedupe(g["rows"])):
        it["excerpt"] = r["extra"][:200]
    vals = [it["reaction"] for it in items if it["reaction"] is not None]
    info = {"blogger": g["key"], "blog_name": g["name"], "count": len(items), "with_number": len(vals), "baseline": None, "note": ""}
    if len(vals) < MIN_COUNT:
        info["note"] = f"평소를 못 잼 (반응이 보이는 글 {len(vals)}개 · {MIN_COUNT}개부터 잰다)"
    for it in items:
        it.update({"baseline": None, "ratio": None, "outlier": False, "in_window": None})
        if it["posted"]:
            it["in_window"] = (today - date.fromisoformat(it["posted"])).days <= OUTLIER_DAYS
        if len(vals) < MIN_COUNT or it["reaction"] is None:
            continue
        others = list(vals)
        others.remove(it["reaction"])
        base = statistics.median(others) if others else None
        it["baseline"] = round(base, 1) if base is not None else None
        if base and base > 0:
            it["ratio"] = round(it["reaction"] / base, 2)
            it["outlier"] = (it["ratio"] >= ratio_cut and it["reaction"] >= min_reaction and it["in_window"] is not False)
            if it["outlier"] and it["in_window"] is None:
                it["note"] = (it["note"] + " · " if it["note"] else "") + "날짜 모름"
    meds = [it["baseline"] for it in items if it["baseline"] is not None]
    if vals and len(vals) >= MIN_COUNT:
        info["baseline"] = round(statistics.median(vals), 1)
    return info, items


def count_recent(g, today):
    items = [base_item(g, r, today) for r in dedupe(g["rows"])]
    for it, r in zip(items, dedupe(g["rows"])):
        it.update({"keyword": g["key"], "blogger": r["extra"], "blog_name": r["extra"]})
        it["in_window"] = None if not it["posted"] else (today - date.fromisoformat(it["posted"])).days <= RECENT_DAYS
        if it["in_window"] is False:
            it["note"] = (it["note"] + " · " if it["note"] else "") + "기간 밖"
        elif it["in_window"] is None:
            it["note"] = (it["note"] + " · " if it["note"] else "") + "날짜 모름"
    tier = lambda it: (0 if it["in_window"] else 1 if it["in_window"] is None else 2,
                       0 if it["reaction"] is not None else 1, -(it["reaction"] or 0))
    items.sort(key=tier)
    for i, it in enumerate(items, 1):
        it["rank"] = i
    return items


def cmd_rank(run, ratio_cut, min_reaction):
    path = os.path.join(run, "read.txt")
    if not os.path.exists(path):
        print(f"멈춤: read.txt 가 없다 — {slash(path)}")
        return 1
    today = run_today(run)
    warnings = []
    groups = parse_read(path, warnings)
    bloggers, out_items, recent = [], [], []
    for g in groups:
        if g["purpose"] == "outlier":
            info, items = count_outlier(g, today, ratio_cut, min_reaction)
            bloggers.append(info)
            out_items.extend(items)
        else:
            recent.append({"keyword": g["key"], "items": count_recent(g, today)})
    out_items.sort(key=lambda it: (not it["outlier"], it["ratio"] is None, -(it["ratio"] or 0)))
    for i, it in enumerate(out_items, 1):
        it["rank"] = i
    ranked = {"today": today.isoformat(), "ratio_cut": ratio_cut, "min_reaction": min_reaction,
              "windows": {"outlier_days": OUTLIER_DAYS, "recent_days": RECENT_DAYS},
              "outlier": {"bloggers": bloggers, "items": out_items},
              "recent": {"keywords": recent}, "warnings": warnings}
    write_json(os.path.join(run, "ranked.json"), ranked)
    print_tables(ranked)
    print(f"\nranked.json: {slash(os.path.join(run, 'ranked.json'))}")
    return 0


def print_tables(r):
    o = r["outlier"]
    print(f"■ 튄 글 — 블로거 {len(o['bloggers'])}명 · 글 {len(o['items'])}개 · 기준 {r['ratio_cut']}배 · 반응 {r['min_reaction']} 이상 · 최근 {OUTLIER_DAYS}일")
    if not o["bloggers"]:
        print("  (BLOGGER 없음 — 이 갈래는 세지 않았다)")
    for b in o["bloggers"]:
        print(f"  · {b['blog_name']} ({b['blogger']}) — 글 {b['count']} · 평소 {fmt_num(b['baseline']) if b['baseline'] is not None else '-'} {b['note']}")
    hot = [it for it in o["items"] if it["outlier"]]
    print(f"  튄 글 {len(hot)}개")
    for it in o["items"][:15]:
        mark = "★" if it["outlier"] else " "
        print(f"  {mark} {it['rank']:>2}. {fmt_ratio(it['ratio']):>7}  반응 {fmt_num(it['reaction']):>6} / 평소 {fmt_num(it['baseline'])}  "
              f"{it['posted'] or it['posted_raw'] or '날짜 모름'}  {it['blog_name']} · {it['title'][:30]} {('(' + it['note'] + ')') if it['note'] else ''}")
    print(f"\n■ 요즘 화제 — 검색어 {len(r['recent']['keywords'])}개 · 최근 {RECENT_DAYS}일")
    if not r["recent"]["keywords"]:
        print("  (SEARCH 없음 — 이 갈래는 세지 않았다)")
    for k in r["recent"]["keywords"]:
        print(f"  [{k['keyword']}]")
        for it in k["items"][:8]:
            print(f"   {it['rank']:>2}. 반응 {fmt_num(it['reaction']):>6}  {it['posted'] or it['posted_raw'] or '날짜 모름'}  "
                  f"{it['title'][:34]} {('(' + it['note'] + ')') if it['note'] else ''}")
    for w in r["warnings"]:
        print(f"  ! {w}")


# ── 찾아 붙이기 ──
def index_ranked(ranked):
    idx = {}
    if not ranked:
        return idx
    for it in ranked["outlier"]["items"]:
        idx.setdefault(it["url"], it)
    for k in ranked["recent"]["keywords"]:
        for it in k["items"]:
            idx.setdefault(it["url"], it)
    return idx


def likes_comments(it):
    seen = lambda n: "안 보임" if n is None else f"{n:,}"
    return f"공감 {seen(it.get('likes'))} · 댓글 {seen(it.get('comments'))}"


def number_line(it):
    if not it:
        return "숫자 없음(순위 파일에 없는 주소)"
    parts = [f"반응 {fmt_num(it['reaction'])} ({likes_comments(it)})"]
    if it.get("ratio") is not None:
        parts.append(f"평소 {fmt_num(it['baseline'])}의 {it['ratio']:.1f}배")
    if it["purpose"] == "recent":
        parts.append(f"요즘 화제 · {it.get('keyword', '')} {it['rank']}위")
    parts.append(it["posted"] or it["posted_raw"] or "날짜 모름")
    return " · ".join(parts)


# ── topics ──
def cmd_topics(run):
    topics = read_json(os.path.join(run, "topics.json"))
    if not topics:
        print(f"멈춤: topics.json 이 없거나 비었다 — {slash(os.path.join(run, 'topics.json'))}")
        return 1
    ranked = read_json(os.path.join(run, "ranked.json"))
    idx = index_ranked(ranked)
    news = {n.get("url"): n for n in (read_json(os.path.join(run, "news.json"), []) or [])}
    extra = read_json(os.path.join(run, "extra.json"), {}) or {}
    L = ["# 글감 파일 — blog-auto-agent", "",
         f"- 분야: {extra.get('niche') or '미정'}",
         f"- 검색어: {' · '.join(extra.get('keywords') or []) or '미정'}",
         f"- 만든 날: {(ranked or {}).get('today') or date.today().isoformat()} · 런: {slash(run)}",
         "- 꼴: 주제 · 고른 각도 · 뜬 글 근거 · 기사 출처 · 내 생각 (빈칸은 「미정」) — 「글감 고르기」가 그대로 받는다", ""]
    for i, t in enumerate(topics, 1):
        L.append(f"## 글감 {i} — {t.get('topic') or '미정'}")
        L.append(f"- 주제: {t.get('topic') or '미정'}")
        L.append(f"- 고른 각도: {t.get('angle') or '미정'}")
        if t.get("titles"):
            L.append(f"- 제목 후보: {' / '.join(t['titles'])}")
        L.append("- 뜬 글 근거:")
        posts = t.get("posts") or []
        for u in posts:
            it = idx.get(u)
            name = (it or {}).get("title") or u
            L.append(f"  - {name} — {number_line(it)} · {u}")
        for gtxt in t.get("grounds") or []:
            L.append(f"  - {gtxt}")
        if not posts and not t.get("grounds"):
            L.append("  - 미정")
        L.append("- 기사 출처:")
        nl = t.get("news") or []
        for u in nl:
            n = news.get(u)
            if n:
                L.append(f"  - {n.get('title', '')} — {n.get('press') or '언론사 모름'} · {n.get('date') or '날짜 모름'} · {u}")
            else:
                L.append(f"  - {u} (news.json 에 없는 주소)")
        if not nl:
            L.append("  - 미정")
        L.append(f"- 내 생각: {t.get('mine') or '미정'}")
        L.append("")
    out = os.path.join(run, "topics.md")
    with open(out, "w", encoding="utf-8") as f:
        f.write("\n".join(L))
    print(f"topics.md: {slash(out)} · 글감 {len(topics)}개")
    return 0


# ── report ──
DECK = r'''<!doctype html>
<html lang="ko"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>__TITLE__</title>
<style>
:root { --ground:#f6f6f6; --card:#fff; --ink:#0a0a0b; --ink2:#555557; --mute:#9a9b9f; --line:#e7e7e9; --hi:#ffe04c;
  --blue:#1a87f7; --blueD:#0f62c4; --blueT:#eaf5fb; --green:#0fd0a4; --greenD:#0a9b7a; --greenT:#e4f8f3; --orange:#f15d04; --orangeD:#bd4703; --orangeT:#fbf1e8;
  --purple:#8c46f7; --purpleD:#6728d2; --purpleT:#f1eafe; --red:#ec0d3d; --redD:#b70a2f; --redT:#fae7eb; --inkT:#f1f1f2;
  --ease:cubic-bezier(.16,1,.3,1); }
* { box-sizing:border-box; margin:0; padding:0; }
html, body { width:100%; height:100%; background:var(--ground); overflow:hidden; }
body { font-family:"Noto Sans KR","Malgun Gothic",sans-serif; color:var(--ink); font-weight:700; letter-spacing:-.02em; word-break:keep-all; }
#stage { position:absolute; left:50%; top:50%; width:1920px; height:1080px; transform-origin:0 0; }
.slide { position:absolute; inset:0; visibility:hidden; }
.slide.on { visibility:visible; }
.mono { font-family:"Cascadia Mono",Consolas,monospace; letter-spacing:0; }
/* 들어오기 — 자리 · 크기만 감속 곡선 하나로 미끄러지고, 글 · 상태는 한 프레임에 찍힌다(director-new-release-4) */
.slide.on .in { animation:slideIn .8s var(--ease) both; animation-delay:var(--d,0s); }
.slide.on .pop { animation:stamp .01s linear both; animation-delay:var(--d,0s); }
.slide.on .kong { animation:hop .9s var(--ease) both; animation-delay:var(--d,0s); }
.slide.on .grow { animation:grow 1s var(--ease) both; animation-delay:var(--d,0s); }
@keyframes slideIn { from { transform:translateX(140px); opacity:0 } 1% { opacity:1 } to { transform:none; opacity:1 } }
@keyframes stamp { from { opacity:0 } to { opacity:1 } }
@keyframes hop { from { transform:translateY(160px) } to { transform:none } }
@keyframes grow { from { transform:scaleX(0) } to { transform:scaleX(1) } }
.card { position:absolute; background:var(--card); border-radius:36px; box-shadow:0 24px 60px rgba(10,10,11,.08), 0 2px 0 rgba(10,10,11,.03); overflow:hidden; }
.kong { position:absolute; width:150px; height:150px; }
.kong svg { width:100%; height:100%; display:block; }
.kicker { font-size:30px; color:var(--mute); display:flex; align-items:center; gap:14px; }
.kicker::before { content:""; width:18px; height:18px; border-radius:50%; background:var(--c,var(--blue)); }
.hi { background:linear-gradient(var(--hi),var(--hi)) no-repeat 0 78%/100% 46%; }
.pill { display:inline-flex; align-items:center; height:52px; padding:0 24px; border-radius:26px; font-size:26px; background:var(--inkT); color:var(--ink2); }
.pill.dark { background:var(--ink); color:#fff; }
/* 표지 */
.title h1 { position:absolute; left:150px; top:330px; font-size:128px; line-height:1.12; font-weight:900; letter-spacing:-.04em; }
.title .kicker { position:absolute; left:156px; top:250px; }
.title .tags { position:absolute; left:150px; top:650px; display:flex; gap:16px; flex-wrap:wrap; width:1400px; }
/* 요약 숫자 */
.tiles { position:absolute; left:150px; right:150px; top:300px; display:grid; grid-template-columns:repeat(3,1fr); gap:44px; }
.tile { position:relative; height:520px; border-radius:36px; padding:56px 52px; color:#fff; overflow:hidden; }
.tile .n { font-size:190px; line-height:1; font-weight:900; letter-spacing:-.05em; }
.tile .l { font-size:40px; margin-top:26px; opacity:.95; }
.tile .kong { right:26px; bottom:-14px; width:170px; height:170px; }
.h2 { position:absolute; left:150px; top:150px; font-size:64px; font-weight:900; letter-spacing:-.03em; }
.h2 small { font-size:34px; color:var(--mute); margin-left:18px; font-weight:700; }
/* 순위 막대 */
.bars { position:absolute; left:150px; right:150px; top:290px; display:flex; flex-direction:column; gap:22px; }
.bar { display:grid; grid-template-columns:150px 1fr 520px; align-items:center; gap:30px; height:92px; padding:0 34px; background:var(--card); border-radius:24px; box-shadow:0 10px 30px rgba(10,10,11,.05); }
.bar .x { font-size:46px; font-weight:900; }
.bar .track { height:26px; border-radius:13px; background:var(--inkT); overflow:hidden; }
.bar .fill { height:100%; border-radius:13px; transform-origin:0 50%; }
.bar .who { font-size:26px; color:var(--ink2); white-space:nowrap; overflow:hidden; text-overflow:ellipsis; }
.bar .who b { color:var(--ink); }
/* 카드 한 장 */
.post .left { position:absolute; left:150px; top:200px; width:560px; }
.post .big { font-size:210px; line-height:1; font-weight:900; letter-spacing:-.06em; }
.post .times { font-size:44px; margin-top:8px; }
.post .stats { margin-top:44px; display:flex; flex-direction:column; gap:18px; font-size:30px; color:var(--ink2); }
.post .stats div { display:flex; gap:20px; } .post .stats span:first-child { width:120px; color:var(--mute); }
.post .card { left:780px; top:100px; width:990px; height:880px; padding:48px 58px; }
.post .who { font-size:38px; font-weight:900; margin-bottom:20px; }
.sec { margin-bottom:18px; }
.sec .lab { display:inline-flex; height:36px; padding:0 16px; align-items:center; border-radius:18px; font-size:21px; color:#fff; margin-bottom:8px; }
.sec .txt { font-size:25px; line-height:1.5; color:var(--ink); font-weight:600; display:-webkit-box; -webkit-line-clamp:var(--lines,2); -webkit-box-orient:vertical; overflow:hidden; }
.post .kong { left:560px; top:800px; width:180px; height:180px; }
.ev { margin-top:30px; display:flex; gap:10px; flex-wrap:wrap; max-width:520px; }
.ev span { font-size:20px; padding:6px 14px; border-radius:14px; background:var(--inkT); color:var(--ink2); }
/* 목록(공통 패턴 · 먼저 찍을 것) */
.list { position:absolute; left:150px; right:150px; top:290px; display:flex; flex-direction:column; gap:26px; }
.li .t { display:-webkit-box; -webkit-line-clamp:2; -webkit-box-orient:vertical; overflow:hidden; }
.li { display:grid; grid-template-columns:110px 1fr; align-items:start; padding:30px 40px; background:var(--card); border-radius:28px; box-shadow:0 10px 30px rgba(10,10,11,.05); }
.li .no { font-size:64px; font-weight:900; line-height:1; }
.li .t { font-size:32px; line-height:1.5; font-weight:700; }
/* 아이디어 */
.ideas { position:absolute; left:150px; right:150px; top:280px; display:grid; grid-template-columns:repeat(3,1fr); gap:40px; }
.idea { position:relative; height:640px; padding:44px 42px; border-radius:36px; background:var(--card); box-shadow:0 18px 44px rgba(10,10,11,.07); overflow:hidden; }
.idea .top { height:14px; border-radius:7px; margin-bottom:34px; }
.idea h3 { font-size:42px; line-height:1.32; font-weight:900; letter-spacing:-.03em; }
.idea .meta { margin-top:22px; display:flex; gap:10px; flex-wrap:wrap; }
.idea p { margin-top:26px; font-size:26px; line-height:1.55; color:var(--ink2); font-weight:600; }
.idea .kong { right:22px; bottom:-10px; width:130px; height:130px; }
/* 전체 순위 표 */
.tbl { position:absolute; left:150px; right:150px; top:270px; bottom:90px; overflow:hidden; background:var(--card); border-radius:28px; padding:24px 34px; }
.tbl table { width:100%; border-collapse:collapse; font-size:22px; }
.tbl th { text-align:left; color:var(--mute); font-weight:700; padding:10px 8px; border-bottom:2px solid var(--line); }
.tbl td { padding:10px 8px; border-bottom:1px solid var(--line); font-weight:600; color:var(--ink2); }
.tbl tr.hot td { color:var(--ink); font-weight:800; }
#dots { position:absolute; left:50%; bottom:40px; transform:translateX(-50%); display:flex; gap:12px; }
#dots i { width:12px; height:12px; border-radius:6px; background:#d6d6d9; } #dots i.on { width:36px; background:var(--ink); }
#hint { position:fixed; right:18px; bottom:14px; font-size:13px; color:#9a9b9f; font-weight:600; }
</style></head><body>
<div id="stage"></div><div id="hint">→ · 스페이스 다음 · ← 이전 · F 전체 화면</div>
<script>
const D = __DATA__;
const TONES = ['blue', 'purple', 'green', 'orange', 'red'];
const HATS = { blue: 'cone', green: 'beret', orange: 'top', purple: 'beanie', red: 'cap', ink: 'cone' };
const SIZE = { green: [1.08, .92], orange: [.94, 1.04], purple: [1.04, .96], red: [1, .98] };
const HAT = {
  cone: '<path d="M39 40 L56.5 7 Q60 1 63.5 7 L81 40 Q60 48 39 40 Z"/>',
  beret: '<path d="M33 37 C32 23 48 15 64 16 C81 17 91 27 88 36 C86 42 70 43 60 43 C48 43 34 43 33 37 Z"/><rect x="62" y="8" width="4.5" height="10" rx="2.2"/>',
  top: '<rect x="34" y="34" width="52" height="8" rx="4"/><rect x="43" y="6" width="34" height="32" rx="5"/>',
  beanie: '<path d="M37 42 C37 18 83 18 83 42 Z"/><circle cx="60" cy="19" r="7.5"/><rect x="35" y="35" width="50" height="9" rx="4.5"/>',
  cap: '<path d="M39 42 C39 20 81 20 81 42 Z"/><path d="M76 33 Q100 30 103 41 Q90 45 76 42 Z"/>' };
const BODY = 'M60 116 C28 116 12 98 12 76 C12 64 17 54 24 48 L21 30 Q20.5 23 27 26.5 L43 37 C48 35 54 34 60 34 C66 34 72 35 77 37 L93 26.5 Q99.5 23 99 30 L96 48 C103 54 108 64 108 76 C108 98 92 116 60 116 Z';
const v = (n) => getComputedStyle(document.documentElement).getPropertyValue('--' + n).trim();
// 색 콩이 — director-new-release-4 의 콩이 가족(귀 달린 한 색 덩어리 + 색마다 다른 모자 + 알약 눈)
const kong = (tone) => { const [sx, sy] = SIZE[tone] || [1, 1], dy = (1 - sy) * 82, eye = (x) => `<rect x="${x - 4.5}" y="64" width="9" height="20" rx="4.5" transform="rotate(8 ${x} 74)"/>`;
  return `<svg viewBox="0 0 120 120"><g fill="${v(tone)}" transform="translate(60 116) scale(${sx} ${sy}) translate(-60 -116)"><path d="${BODY}"/></g><g fill="${v(tone + 'D') || v(tone)}" transform="translate(0 ${dy.toFixed(1)}) rotate(-9 60 40)">${HAT[HATS[tone]]}</g><g fill="#fff">${eye(47)}${eye(69)}</g></svg>` };
const esc = (s) => String(s ?? '').replace(/[&<>"]/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));
const clean = (s) => esc(String(s ?? '').replace(/\s*\((?:[^()]*?(?:instagram_|aside_|내 정보|evidence|근거)[^()]*?)\)/g, '').trim());
const num = (n) => n == null ? '-' : n >= 1e8 ? +(n / 1e8).toFixed(1) + '억' : n >= 1e4 ? +(n / 1e4).toFixed(1) + '만' : n.toLocaleString('ko-KR');
const X = (r) => r == null ? '-' : '×' + (r >= 10 ? Math.round(r) : +r.toFixed(1));
const S = [], add = (cls, html, tone = 'blue') => S.push({ cls, html, tone });
let d = 0; const at = (dt) => `style="--d:${(d += dt).toFixed(2)}s"`, z = () => (d = 0);

// 1 표지
z(); add('title', `<div class="kicker pop" ${at(.05)} style="--c:var(--blue);--d:.05s">blog-auto-agent 조사 보고서 · ${esc(D.made || '')}</div>
  <h1 class="in" ${at(.1)}>평소보다<br><span class="hi">크게 뜬</span> 블로그 글</h1>
  <div class="tags">${[D.niche, D.benchmarks && D.benchmarks.length ? '벤치마크 ' + D.benchmarks.length + '곳' : '', '기준 ' + D.ratio + '배 이상', D.window].filter(Boolean).map((t, i) => `<span class="pill in" style="--d:${.35 + i * .08}s">${esc(t)}</span>`).join('')}</div>
  ${['blue', 'orange', 'green', 'purple'].map((t, i) => `<div class="kong" style="left:${1180 + i * 150}px;top:${760 + (i % 2) * 40}px;--d:${.5 + i * .09}s">${kong(t)}</div>`).join('')}`);
// 2 요약 숫자
const hot = D.items.filter((x) => x.outlier), best = hot[0];
z(); add('sum', `<div class="h2 in" ${at(0)}>한눈에</div><div class="tiles">
  ${[[hot.length + '개', '평소보다 튄 글', 'orange'], [best ? X(best.ratio) : '-', '가장 크게 튄 배수', 'blue'], [(D.cards || []).length + '장', '근거를 붙인 카드', 'green']]
    .map(([n, l, t], i) => `<div class="tile in" style="background:var(--${t});--d:${.12 + i * .1}s"><div class="n">${n}</div><div class="l">${l}</div><div class="kong" style="--d:${.4 + i * .1}s">${kong(t === 'blue' ? 'purple' : t === 'orange' ? 'red' : 'blue')}</div></div>`).join('')}</div>`, 'orange');
// 3 순위 막대
if (hot.length) { const mx = Math.log(hot[0].ratio + 1);
  z(); add('rank', `<div class="h2 in">튄 글 <small>${hot.length}개 · 블로거 평소의 몇 배</small></div><div class="bars">
  ${hot.slice(0, 6).map((x, i) => { const t = TONES[i % TONES.length]; return `<div class="bar in" style="--d:${.1 + i * .08}s"><div class="x" style="color:var(--${t})">${X(x.ratio)}</div>
    <div class="track"><div class="fill grow" style="background:var(--${t});width:${(Math.log(x.ratio + 1) / mx * 100).toFixed(1)}%;--d:${.3 + i * .08}s"></div></div>
    <div class="who"><b>${esc(x.account)}</b> · ${esc(x.kind)} · ${esc(x.raw || num(x.value))} <span style="color:var(--mute)">/ 평소 ${num(x.baseline)}</span></div></div>` }).join('')}</div>`, 'blue') }
// 4 카드마다 한 장
;(D.cards || []).forEach((c, i) => { const t = ['purple', 'green', 'orange', 'red', 'blue'][i % 5], it = D.items.find((x) => x.url === c.url) || {};
  const sec = (lab, txt, hi, lines = 2) => txt ? `<div class="sec pop" style="--d:${(d += .12).toFixed(2)}s;--lines:${lines}"><div class="lab" style="background:var(--${t})">${lab}</div><div class="txt">${hi ? '<span class="hi">' + clean(txt) + '</span>' : clean(txt)}</div></div>` : '';
  z(); add('post', `<div class="left"><div class="big in" style="color:var(--${t});--d:.05s">${it.ratio != null ? X(it.ratio) : num(it.value)}</div><div class="times pop" style="--d:.3s">${it.ratio != null ? '평소의 ' + (+it.ratio.toFixed(2)) + '배' : '요즘 화제 · 반응'}</div>
    <div class="stats">${[['블로거', c.account || it.account], ['갈래', c.kind || it.kind], [it.metric || '숫자', it.raw || num(it.value)], ['평소', num(it.baseline)]].map(([k, val], j) => `<div class="pop" style="--d:${.4 + j * .08}s"><span>${esc(k)}</span><span>${esc(val ?? '-')}</span></div>`).join('')}</div>
    <div class="ev pop" style="--d:.8s">${(c.evidence || []).map((e) => `<span class="mono">근거 ${esc(e)}</span>`).join('')}</div></div>
    <div class="card in" style="--d:.12s"><div class="who">${esc(c.account || it.account || '')} ${esc(c.kind || '')}</div>${(d = .3, '')}
      ${sec('첫 문단 훅', c.hook, false, 2)}${sec('왜 떴나', c.why, false, 4)}${sec('제목 · 구성', c.pattern, false, 3)}${sec('내 블로그 제목', c.topic, true, 1)}${sec('각도 · 관련 기사', c.angle, false, 3)}</div>
    <div class="kong" style="--d:.5s">${kong(t)}</div>`, t) });
// 5 공통 패턴 · 먼저 찍을 것
const listSlide = (title, arr, tone) => { if (!arr || !arr.length) return; z(); add('lst', `<div class="h2 in">${esc(title)}</div><div class="list">${arr.slice(0, 4).map((x, i) => `<div class="li in" style="--d:${.1 + i * .1}s"><div class="no" style="color:var(--${tone})">${i + 1}</div><div class="t">${clean(x)}</div></div>`).join('')}</div>`, tone) };
listSlide('요즘 화제 — 최근 30일 반응 큰 글', D.recent, 'purple');
listSlide('관련 기사', D.news, 'orange');
// 6 내 계정용 아이디어
if (D.ideas && D.ideas.length) { z(); add('ide', `<div class="h2 in">내 블로그 글감 후보 <small>${D.ideas.length}개</small></div><div class="ideas">${D.ideas.slice(0, 3).map((x, i) => { const t = ['orange', 'green', 'purple'][i]; return `<div class="idea in" style="--d:${.1 + i * .12}s"><div class="top" style="background:var(--${t})"></div><h3>${esc(x.title)}</h3>
  <div class="meta">${[x.kind, x.ref ? '참고 ' + x.ref : ''].filter(Boolean).map((m) => `<span class="pill">${esc(m)}</span>`).join('')}</div><p>${x.hook ? '<b style="color:var(--ink)">첫 훅</b> ' + clean(x.hook) + '<br>' : ''}${clean(x.how || '')}</p><div class="kong" style="--d:${.5 + i * .1}s">${kong(t)}</div></div>` }).join('')}</div>`, 'green') }
// 7 전체 순위(표)
z(); add('all', `<div class="h2 in">전체 순위 <small>${D.items.length}개 · 읽은 글자 그대로</small></div><div class="tbl in" style="--d:.1s"><table><tr><th>순위</th><th>블로거</th><th>갈래</th><th>읽은 글자</th><th>평소</th><th>배수</th></tr>
  ${D.items.slice(0, 14).map((x) => `<tr class="${x.outlier ? 'hot' : ''}"><td>${x.rank}</td><td>${esc(x.account)}</td><td>${esc(x.kind)}</td><td>${esc(x.raw)}</td><td>${num(x.baseline)}</td><td>${x.ratio != null ? X(x.ratio) : '-'}</td></tr>`).join('')}</table></div>`, 'ink');

// ── 그리기 · 넘기기 ──
const stage = document.getElementById('stage');
stage.innerHTML = S.map((s, i) => `<section class="slide ${s.cls}" data-i="${i}">${s.html}</section>`).join('') + `<div id="dots">${S.map(() => '<i></i>').join('')}</div>`;
const fit = () => { const k = Math.min(innerWidth / 1920, innerHeight / 1080); stage.style.transform = `translate(${-960 * k}px, ${-540 * k}px) scale(${k})` };
addEventListener('resize', fit); fit();
let cur = -1; const go = (i) => { i = Math.max(0, Math.min(S.length - 1, i)); if (i === cur) return; cur = i;
  stage.querySelectorAll('.slide').forEach((el, j) => { el.classList.remove('on'); if (j === i) { void el.offsetWidth; el.classList.add('on') } });
  stage.querySelectorAll('#dots i').forEach((el, j) => el.classList.toggle('on', j === i)); history.replaceState(null, '', '#' + (i + 1)) };
addEventListener('keydown', (e) => { if (['ArrowRight', 'PageDown', ' '].includes(e.key)) { e.preventDefault(); go(cur + 1) } else if (['ArrowLeft', 'PageUp'].includes(e.key)) go(cur - 1); else if (e.key === 'f' || e.key === 'F') document.documentElement.requestFullscreen?.() });
stage.addEventListener('click', () => go(cur + 1));
go((parseInt(location.hash.slice(1)) || 1) - 1);
const auto = parseFloat(new URLSearchParams(location.search).get('auto'));
if (auto > 0) setInterval(() => go(cur + 1 >= S.length ? 0 : cur + 1), auto * 1000);
window.__deck = { go, count: S.length };
</script></body></html>
'''


def report_data(run):
    ranked = read_json(os.path.join(run, "ranked.json")) or {"outlier": {"bloggers": [], "items": []}, "recent": {"keywords": []}, "ratio_cut": DEFAULT_RATIO}
    cards = read_json(os.path.join(run, "cards.json"), []) or []
    news = read_json(os.path.join(run, "news.json"), []) or []
    topics = read_json(os.path.join(run, "topics.json"), []) or []
    extra = read_json(os.path.join(run, "extra.json"), {}) or {}
    meta = read_json(os.path.join(run, "run.json"), {}) or {}
    news_by = {n.get("url"): n for n in news}

    def raw(it):
        return likes_comments(it)

    items = []
    for it in ranked["outlier"]["items"]:
        items.append({"url": it["url"], "account": it["blog_name"], "kind": "튄 글", "raw": raw(it), "value": it["reaction"],
                      "baseline": it["baseline"], "ratio": it["ratio"], "outlier": it["outlier"], "metric": "반응"})
    for k in ranked["recent"]["keywords"]:
        for it in k["items"]:
            items.append({"url": it["url"], "account": it["blog_name"] or "-", "kind": f"화제 · {k['keyword']}", "raw": raw(it),
                          "value": it["reaction"], "baseline": None, "ratio": None, "outlier": False, "metric": "반응"})
    for i, it in enumerate(items, 1):
        it["rank"] = i

    D_cards = []
    for c in cards:
        rel = [news_by[u]["title"] for u in (c.get("news") or []) if u in news_by]
        angle = c.get("angle") or ""
        if rel:
            angle = (angle + " · " if angle else "") + "기사: " + " / ".join(rel[:2])
        pattern = " · ".join(x for x in (c.get("title_how"), c.get("structure")) if x)
        D_cards.append({"url": c.get("url"), "account": c.get("blogger") or "",
                        "kind": "튄 글" if c.get("purpose") == "outlier" else "요즘 화제",
                        "hook": c.get("hook"), "why": c.get("why"), "pattern": pattern,
                        "topic": c.get("title") or c.get("topic"), "angle": angle,
                        "evidence": c.get("evidence") or []})

    recent_lines = []
    for k in ranked["recent"]["keywords"]:
        for it in k["items"]:
            if it["in_window"]:
                recent_lines.append((it["reaction"] or 0, f"{it['title'] or it['url']} — {it['blog_name'] or '-'} · 반응 {fmt_num(it['reaction'])} · {k['keyword']}"))
    recent_lines = [t for _, t in sorted(recent_lines, key=lambda x: -x[0])]
    news_lines = [f"{n.get('title', '')} — {n.get('press') or '언론사 모름'} · {n.get('date') or '날짜 모름'}" for n in news]
    ideas = [{"title": t.get("angle") or t.get("topic") or "", "kind": "글감 후보",
              "hook": t.get("topic") or "", "how": (t.get("grounds") or [""])[0], "ref": ""} for t in topics]

    return {"made": meta.get("made") or datetime.now().strftime("%Y-%m-%d %H:%M"),
            "niche": extra.get("niche") or "", "benchmarks": extra.get("benchmarks") or [],
            "ratio": ranked.get("ratio_cut", DEFAULT_RATIO), "window": f"튄 글 {OUTLIER_DAYS}일 · 화제 {RECENT_DAYS}일 · 반응 = 공감 + 댓글",
            "items": items, "cards": D_cards, "recent": recent_lines, "news": news_lines, "ideas": ideas}


def cmd_report(run):
    data = report_data(run)
    page = DECK.replace("__TITLE__", html.escape("blog-auto-agent 조사 보고서")).replace(
        "__DATA__", json.dumps(data, ensure_ascii=False).replace("</", "<\\/"))
    out = os.path.join(run, "report.html")
    with open(out, "w", encoding="utf-8") as f:
        f.write(page)
    print(f"report.html: {slash(out)}")
    return 0


def main():
    _ensure_utf8_stdout()
    args = sys.argv[1:]
    if not args or args[0] in ("-h", "--help", "help"):
        print(__doc__)
        return 0
    cmd, rest = args[0], args[1:]

    def opt(name, default):
        if name in rest:
            i = rest.index(name)
            v = rest[i + 1] if i + 1 < len(rest) else None
            del rest[i:i + 2]
            return v
        return default

    home = opt("--home", None) or os.environ.get("BLOG_AUTO_HOME")
    if home:
        global HOME_DIR, RUNS_DIR
        HOME_DIR = os.path.join(os.path.expanduser(home), "research")
        RUNS_DIR = os.path.join(HOME_DIR, "runs")
    if cmd == "new":
        return cmd_new(opt("--today", None), opt("--tag", "")) or 0
    prev = opt("--prev", None)
    ratio = float(opt("--ratio", DEFAULT_RATIO))
    min_r = int(opt("--min", DEFAULT_MIN))
    if not rest:
        print("멈춤: 런 폴더를 적어 주세요 — 예: python blog_count.py rank <런 폴더>")
        return 1
    run = rest[0]
    if not os.path.isdir(run):
        print(f"멈춤: 런 폴더가 없다 — {slash(run)}")
        return 1
    if cmd == "rank":
        return cmd_rank(run, ratio, min_r)
    if cmd == "diff":
        return cmd_diff(run, prev)
    if cmd == "topics":
        return cmd_topics(run)
    if cmd == "report":
        return cmd_report(run)
    print(f"멈춤: 모르는 명령 — {cmd} (new · rank · diff · topics · report)")
    return 1


if __name__ == "__main__":
    sys.exit(main())
