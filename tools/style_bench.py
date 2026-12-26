# -*- coding: utf-8 -*-
"""
본보기 엔진 — 같은 업계 큰 블로그의 글 쓰는 결을 숫자로 센다 (표준 라이브러리만 · 네이버에 접속하지 않는다)

브라우저가 읽어 온 글자를 받아, 큰 블로그를 고르고 그 글들의 결(길이 · 문단 · 말끝 · 그림 · 소제목 …)을 센다.
여러 블로그가 함께 하는 것(공통)만 본보기 후보로 낸다 — 한 곳의 버릇은 본보기가 아니다.
남의 문장은 결과에 옮기지 않는다(숫자 · 꼴만).

────────────────────────────────────────────────────────────
명령
  python style_bench.py pick --in <cands.txt> [--match 영어,내신] [--big 1000] [--top 3] [--posts 5] [--days 180] [--today 2026-12-19] --out <picked.md>
      → 후보 블로그를 ① 업계 맞음(최근 글 제목의 25% 이상에 --match 낱말 · 최소 2편) ② 큼(이웃 --big 이상 ·
        이웃을 못 읽었으면 반응 중앙값 --big-react 이상) ③ 최근 글 반응(공감 + 댓글) 중앙값 순으로 줄 세워 --top 곳을 고르고,
        업계가 맞고 큰 곳이 모자라면 picked.md 에 「주의」 줄을 쓴다 (끝 줄 fit_big=N).
        고른 곳마다 반응이 큰 글 --posts 개(전문을 읽을 글)를 적는다. picked.json 도 같은 폴더에.
        반응이 보이는 글이 5개보다 적은 블로그는 「평소를 못 잼」으로 뒤에 둔다.
  python style_bench.py stats --dir <posts 폴더> [--mine <내 글 파일 · 폴더 · 쉼표로 여럿>] --out <stats.md>
      → 글마다 결을 세고, 블로그마다 중앙값을 낸 뒤 블로그끼리 견주어 「공통」 · 「제각각」을 가른다.
        --mine 을 주면 내 글의 같은 값을 옆에 두고 「나와 다름」을 표시한다(새 시도 후보).
  둘 다 끝 줄에 한 줄 요약(OK … / NONE …)을 찍는다. 결과는 UTF-8 파일로 읽는다 — 콘솔 한글은 깨질 수 있다.

────────────────────────────────────────────────────────────
cands.txt 의 꼴 (# 으로 시작하는 줄과 빈 줄은 건너뛴다 · 칸은 | 로 나눈다)
  BLOG: 아이디 | 블로그 이름 | 이웃 글자(안 보이면 「안 보임」)
  주소 | 올린 날짜 글자 | 공감 글자 | 댓글 글자 | 제목          ← 그 블로그의 최근 글 12개까지

posts 폴더의 글 파일 — 이름은 <아이디>__<번호>.txt
  TITLE: 제목
  URL: 주소
  (빈 줄 뒤 본문 — 화면에 보인 그대로 · 문단은 빈 줄로 나눈다)
  [그림]            ← 그림 · 사진 · 동영상 자리 한 줄
  [소제목] 글        ← 소제목
  [인용] 글          ← 인용 상자
  내 글(final.md)의 「[그림: …]」 · 「[사진: …]」 · 「![…](…)」 · 「# 제목줄」 · 「> 인용」 도 같은 것으로 센다.

세는 것 (글마다 → 블로그마다 중앙값)
  글 길이(공백 뺀 글자) · 문단 수 · 문단당 문장 · 한 문장 문단 비율 · 문장 길이 · 말끝(다 · 요 · 니다 · 그 밖) ·
  묻는 문장 비율 · 그림 수 · 그림 한 장당 글자 · 소제목 수 · 인용 수 · 목록 줄 수 · 첫 문단 글자 ·
  웃음 · 이모티콘(ㅎㅎ · ㅋㅋ · ^^ · 이모지) 1000자당 · 제목 길이 · 제목에 숫자 · 제목에 물음표
공통 = 블로그들의 중앙값에서 ±30% 안에 든 곳이 둘 이상이고 절반을 넘는다 (말끝 · 제목 꼴은 같은 쪽이 둘 이상).
"""

import argparse
import glob
import json
import math
import os
import re
import statistics
import sys
from datetime import date, datetime, timedelta

# 글자 → 숫자 · 날짜 규칙은 blog_count.py 와 같다 — 옆 파일을 불러 쓰면 배포판에 들어가지 못해 여기에 둔다 (고치면 두 곳 다)
UNITS = {"천": 1_000, "만": 10_000, "억": 100_000_000, "K": 1_000, "M": 1_000_000}
NUM_RE = re.compile(r"(\d[\d,]*(?:\.\d+)?)\s*(천|만|억|[KkMm])?")
NO_NUMBER_WORDS = ("안 보임", "안보임", "미확인")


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


MIN_COUNT = 5
NEAR = 0.30

IMG_RE = re.compile(r"^\s*(\[그림\]|\[그림\s*:.*\]|\[사진\s*:.*\]|\[사진\]|\[동영상\]|!\[.*\]\(.*\))\s*$")
HEAD_RE = re.compile(r"^\s*(\[소제목\]\s*|#{1,4}\s+)(.+)$")
QUOTE_RE = re.compile(r"^\s*(\[인용\]\s*|>\s*)(.+)$")
LIST_RE = re.compile(r"^\s*([-•·*]\s+|\d{1,2}[.)]\s+|[①-⑳]\s*)")
LAUGH_RE = re.compile(r"[ㅎㅋ]{2,}|\^\^|ㅠㅠ|ㅜㅜ|[\U0001F300-\U0001FAFF\u2600-\u27BF]")
SENT_SPLIT = re.compile(r"(?<=[.!?。…~])\s+")
TAIL_STRIP = re.compile(r"[\s.!?~…\"'”’」』)\]]+$")


def _ensure_utf8_stdout():
    for name in ("stdout", "stderr"):
        s = getattr(sys, name)
        try:
            if (s.encoding or "").lower().replace("-", "") != "utf8":
                s.reconfigure(encoding="utf-8")
        except Exception:
            pass


def med(xs):
    xs = [x for x in xs if x is not None]
    return statistics.median(xs) if xs else None


# ── pick ─────────────────────────────────────────────────────

def read_cands(path):
    blogs, cur = [], None
    with open(path, encoding="utf-8") as f:
        for raw in f:
            line = raw.strip()
            if not line or line.startswith("#"):
                continue
            if line.upper().startswith("BLOG:"):
                cells = [c.strip() for c in line[5:].split("|")]
                cur = {"id": cells[0], "name": cells[1] if len(cells) > 1 else "",
                       "neighbors": to_number(cells[2]) if len(cells) > 2 else None, "posts": []}
                blogs.append(cur)
                continue
            if cur is None:
                continue
            cells = [c.strip() for c in line.split("|")]
            while len(cells) < 5:
                cells.append("")
            like, com = to_number(cells[2]), to_number(cells[3])
            react = None if like is None and com is None else (like or 0) + (com or 0)
            cur["posts"].append({"url": cells[0], "posted": cells[1], "react": react, "title": cells[4]})
    return blogs


def cmd_pick(a):
    today = datetime.strptime(a.today, "%Y-%m-%d").date() if a.today else date.today()
    blogs = read_cands(a.inp)
    if not blogs:
        print("NONE 후보 블로그가 없다 (BLOG: 줄을 찾지 못함)")
        return 1
    words = [w.strip() for w in (a.match or "").split(",") if w.strip()]
    seen, rows = set(), []
    for b in blogs:
        if b["id"] in seen:
            continue
        seen.add(b["id"])
        keep = []
        for p in b["posts"]:
            d = parse_date(p["posted"], today)
            p["date"] = d.isoformat() if d else "날짜 모름"
            if d is None or (today - d).days <= a.days:
                keep.append(p)
        reacts = [p["react"] for p in keep if p["react"] is not None]
        b["n_seen"] = len(reacts)
        b["usual"] = med(reacts) if len(reacts) >= MIN_COUNT else None
        top = sorted([p for p in keep if p["react"] is not None], key=lambda p: -p["react"])[: a.posts]
        b["read"] = top
        # 업계 맞음 — 최근 글 제목에 업계 낱말(--match)이 든 글 수 · 낱말을 안 주면 모두 맞음으로 본다
        b["hit"] = sum(1 for p in b["posts"] if any(w in p["title"] for w in words)) if words else None
        b["fit"] = True if not words else b["hit"] >= max(2, math.ceil(len(b["posts"]) * a.fit))
        # 큼 — 이웃 수가 --big 이상 (이웃을 못 읽었으면 반응 중앙값이 --big-react 이상이면 큼)
        if b["neighbors"] is not None:
            b["big"] = b["neighbors"] >= a.big
        else:
            b["big"] = b["usual"] is not None and b["usual"] >= a.big_react
        rows.append(b)
    rows.sort(key=lambda b: (b["usual"] is None, not b["fit"], not b["big"], -(b["usual"] or 0), -(b["neighbors"] or 0)))
    picked = [b for b in rows if b["usual"] is not None][: a.top]
    n_fit_big = sum(1 for b in picked if b["fit"] and b["big"])
    head = f"> 후보 {len(rows)}곳 · 업계 맞는 곳 → 큰 곳(이웃 {a.big:,} 이상) → 최근 {a.days}일 글의 반응(공감 + 댓글) 중앙값 순 · 위 {a.top}곳을 고른다"
    if words:
        head += f" · 업계 낱말 {', '.join(words)} (최근 글 제목의 {int(a.fit * 100)}% 이상)"
    out = ["# 본보기 블로그 고르기", "", head, "",
           "| 순위 | 블로그 | 이웃 | 반응 중앙값 | 반응 보인 글 | 업계 맞음 | 큼 | 고름 |", "|---|---|---|---|---|---|---|---|"]
    for i, b in enumerate(rows, 1):
        nb = "-" if b["neighbors"] is None else f"{b['neighbors']:,}"
        us = "평소를 못 잼" if b["usual"] is None else f"{b['usual']:g}"
        ft = "-" if b["hit"] is None else f"{'✔' if b['fit'] else '✘'} {b['hit']}/{len(b['posts'])}"
        out.append(f"| {i} | {b['name'] or b['id']} ({b['id']}) | {nb} | {us} | {b['n_seen']} | {ft} | {'✔' if b['big'] else ''} | {'✔' if b in picked else ''} |")
    out.append("")
    if picked and n_fit_big < len(picked):
        out += [f"> 주의: 고른 {len(picked)}곳 가운데 업계가 맞고 큰 곳은 {n_fit_big}곳뿐 — 모자란 자리는 작은 곳 · 업계가 다른 곳으로 채웠다 (후보를 더 찾으면 나아진다)", ""]
    for b in picked:
        out.append(f"## {b['name'] or b['id']} ({b['id']}) — 전문을 읽을 글 {len(b['read'])}개")
        for j, p in enumerate(b["read"], 1):
            out.append(f"{j}. {p['url']} · {p['date']} · 반응 {p['react']} · {p['title']}")
        out.append("")
    os.makedirs(os.path.dirname(os.path.abspath(a.out)), exist_ok=True)
    with open(a.out, "w", encoding="utf-8") as f:
        f.write("\n".join(out))
    pj = os.path.join(os.path.dirname(os.path.abspath(a.out)), "picked.json")
    with open(pj, "w", encoding="utf-8") as f:
        json.dump([{"id": b["id"], "name": b["name"], "neighbors": b["neighbors"], "usual": b["usual"], "fit": b["fit"], "big": b["big"],
                    "read": [{"url": p["url"], "date": p["date"], "react": p["react"], "title": p["title"]} for p in b["read"]]}
                   for b in picked], f, ensure_ascii=False, indent=1)
    if not picked:
        print(f"NONE 평소를 잴 수 있는 블로그가 없다 (후보 {len(rows)}곳)")
        return 1
    print(f"OK picked={len(picked)} fit_big={n_fit_big} cands={len(rows)} posts={sum(len(b['read']) for b in picked)} out={a.out}")
    return 0


# ── stats ────────────────────────────────────────────────────

def ending(s):
    t = TAIL_STRIP.sub("", s)
    if not t:
        return None
    if re.search(r"(니다|니까|습니다|십시오)$", t):
        return "니다"
    if re.search(r"(요|죠|세요|까요|네요|군요|래요|대요)$", t):
        return "요"
    if re.search(r"(다|까|냐|자|라|지)$", t):
        return "다"
    return "그 밖"


def parse_post(text):
    title, lines = "", []
    for raw in text.splitlines():
        if raw.startswith("TITLE:"):
            title = raw[6:].strip()
            continue
        if raw.startswith("URL:"):
            continue
        lines.append(raw.rstrip())
    if not title:
        for i, l in enumerate(lines):
            m = re.match(r"^#\s+(.+)$", l)
            if m:
                title = m.group(1).strip()
                lines = lines[:i] + lines[i + 1:]
            break
    imgs = heads = quotes = lists = 0
    paras, cur = [], []
    for l in lines + [""]:
        if not l.strip():
            if cur:
                paras.append(cur)
                cur = []
            continue
        if IMG_RE.match(l):
            imgs += 1
            if cur:
                paras.append(cur)
                cur = []
            continue
        if HEAD_RE.match(l):
            heads += 1
            if cur:
                paras.append(cur)
                cur = []
            continue
        m = QUOTE_RE.match(l)
        if m:
            quotes += 1
            l = m.group(2)
        if LIST_RE.match(l):
            lists += 1
            l = "\x00" + l          # 목록 줄은 문장이 아니다 — 말끝 · 문장 길이에서 뺀다
        cur.append(l.strip())
    sents, per_para = [], []
    for p in paras:
        n = 0
        for l in p:
            if l.startswith("\x00"):
                continue
            for s in SENT_SPLIT.split(l):
                if s.strip():
                    sents.append(s.strip())
                    n += 1
        per_para.append(n)
    body = "".join("".join(l.lstrip("\x00") for l in p) for p in paras)
    chars = len(re.sub(r"\s", "", body))
    ends = [e for e in (ending(s) for s in sents) if e]
    kinds = {k: ends.count(k) for k in ("다", "요", "니다", "그 밖")}
    return {
        "chars": chars,
        "paras": len(paras),
        "sent_per_para": round(sum(per_para) / len(per_para), 2) if per_para else None,
        "one_sent_para": round(sum(1 for n in per_para if n == 1) / len(per_para), 2) if per_para else None,
        "sent_len": round(sum(len(re.sub(r"\s", "", s)) for s in sents) / len(sents), 1) if sents else None,
        "end_da": round(kinds["다"] / len(ends), 2) if ends else None,
        "end_yo": round(kinds["요"] / len(ends), 2) if ends else None,
        "end_nida": round(kinds["니다"] / len(ends), 2) if ends else None,
        "question": round(sum(1 for s in sents if s.rstrip().endswith("?")) / len(sents), 2) if sents else None,
        "imgs": imgs,
        "chars_per_img": round(chars / imgs) if imgs else None,
        "heads": heads,
        "quotes": quotes,
        "lists": lists,
        "first_para": len(re.sub(r"\s", "", "".join(paras[0]).replace("\x00", ""))) if paras else None,
        "laugh_per_1k": round(len(LAUGH_RE.findall(body)) * 1000 / chars, 1) if chars else None,
        "title_len": len(title) if title else None,
        "title_num": (1 if re.search(r"\d", title) else 0) if title else None,
        "title_q": (1 if "?" in title else 0) if title else None,
    }


METRICS = [
    ("chars", "글 길이 (공백 뺀 글자)", "num"),
    ("paras", "문단 수", "num"),
    ("sent_per_para", "문단당 문장", "num"),
    ("one_sent_para", "한 문장 문단 비율", "pct"),
    ("sent_len", "문장 길이 (글자)", "num"),
    ("end_da", "말끝 「~다」 비율", "pct"),
    ("end_yo", "말끝 「~요」 비율", "pct"),
    ("end_nida", "말끝 「~니다」 비율", "pct"),
    ("question", "묻는 문장 비율", "pct"),
    ("imgs", "그림 · 사진 수", "num"),
    ("chars_per_img", "그림 한 장당 글자", "num"),
    ("heads", "소제목 수", "num"),
    ("quotes", "인용 상자 수", "num"),
    ("lists", "목록 줄 수", "num"),
    ("first_para", "첫 문단 글자", "num"),
    ("laugh_per_1k", "웃음 · 이모티콘 (1000자당)", "num"),
    ("title_len", "제목 길이 (글자)", "num"),
    ("title_num", "제목에 숫자 (글 비율)", "pct"),
    ("title_q", "제목에 물음표 (글 비율)", "pct"),
]
RATE_KEYS = {"title_num", "title_q"}


def fmt(v, kind):
    if v is None:
        return "-"
    if kind == "pct":
        return f"{round(v * 100)}%"
    return f"{v:,.0f}" if abs(v) >= 100 else f"{v:g}"


def summarize(posts):
    s = {}
    for key, _, _ in METRICS:
        vals = [p[key] for p in posts if p[key] is not None]
        if key in RATE_KEYS:
            s[key] = round(sum(vals) / len(vals), 2) if vals else None
        else:
            s[key] = med(vals)
    return s


def is_near(v, m):
    """기준값 m 에 가까운가 — ±30% 안 · m 이 0 이면 0.5 미만(「거의 없음」)"""
    if abs(m) < 1e-9:
        return abs(v) < 0.5
    return abs(v - m) <= abs(m) * NEAR


def common(vals):
    """블로그 값들 → (공통?, 같은 편 수, 기준값). 0 근처 값은 「거의 없음」으로 같이 본다."""
    xs = [v for v in vals if v is not None]
    if len(xs) < 2:
        return False, len(xs), None
    m = statistics.median(xs)
    near = sum(1 for v in xs if is_near(v, m))
    return near >= 2 and near * 2 > len(xs), near, m


def read_mine(spec):
    files = []
    for part in [p.strip() for p in (spec or "").split(",") if p.strip()]:
        part = os.path.expanduser(part)
        if os.path.isdir(part):
            files += glob.glob(os.path.join(part, "**", "final.md"), recursive=True)
        else:
            files += glob.glob(part)
    out = []
    for fp in sorted(set(files)):
        with open(fp, encoding="utf-8") as f:
            out.append(parse_post(f.read()))
    return out


def cmd_stats(a):
    files = sorted(glob.glob(os.path.join(a.dir, "*__*.txt")))
    if not files:
        print(f"NONE 글 파일이 없다 ({a.dir} 안의 <아이디>__<번호>.txt)")
        return 1
    by_blog = {}
    for fp in files:
        bid = os.path.basename(fp).split("__")[0]
        with open(fp, encoding="utf-8") as f:
            by_blog.setdefault(bid, []).append(parse_post(f.read()))
    blogs = sorted(by_blog)
    summ = {b: summarize(by_blog[b]) for b in blogs}
    mine = read_mine(a.mine) if a.mine else []
    mine_s = summarize(mine) if mine else None

    head = ["항목"] + [f"{b} ({len(by_blog[b])}편)" for b in blogs] + ["공통?"] + ([f"내 글 ({len(mine)}편)", "나와"] if mine_s else [])
    rows = ["| " + " | ".join(head) + " |", "|" + "---|" * len(head)]
    cands, n_common = [], 0
    for key, label, kind in METRICS:
        vals = [summ[b][key] for b in blogs]
        ok, near, m = common(vals)
        tag = f"공통 ({near}/{len(blogs)})" if ok else "제각각"
        if ok:
            n_common += 1
        cells = [label] + [fmt(v, kind) for v in vals] + [tag]
        diff = ""
        if mine_s:
            mv = mine_s[key]
            if ok and mv is not None and m is not None:
                far = (abs(mv - m) > abs(m) * NEAR) if abs(m) > 1e-9 else (abs(mv) >= 0.5)
                diff = "다름" if far else "비슷"
            cells += [fmt(mv, kind), diff]
        rows.append("| " + " | ".join(cells) + " |")
        if ok:
            # 범위는 함께 하는 곳의 값으로만 낸다 — 떨어진 한 곳까지 넣으면 「11%~58%」처럼 기준이 되지 못한다
            xs = [v for v in vals if v is not None]
            inn = [v for v in xs if is_near(v, m)]
            out_ = [v for v in xs if not is_near(v, m)]
            lo, hi = min(inn), max(inn)
            rng = fmt(lo, kind) if fmt(lo, kind) == fmt(hi, kind) else f"{fmt(lo, kind)}~{fmt(hi, kind)}"
            odd = f" · 다른 곳 {', '.join(fmt(v, kind) for v in out_)}" if out_ else ""
            cands.append(f"- {label} → {rng} 쯤 (블로그 {near}/{len(blogs)}곳 공통{odd})" + (f" · 내 글 {fmt(mine_s[key], kind)} — {diff}" if mine_s and diff else ""))

    out = ["# 본보기 결 세기", "",
           f"> 블로그 {len(blogs)}곳 · 글 {len(files)}편 · 블로그마다 중앙값 · 공통 = ±{int(NEAR * 100)}% 안에 든 곳이 둘 이상이고 절반 넘음",
           "> 남의 문장은 옮기지 않았다 — 숫자 · 꼴만", ""]
    out += rows + ["", "## 공통인 것 (본보기 줄 후보)", ""] + (cands or ["- (없음 — 블로그마다 결이 달라 숫자로는 본보기를 세울 수 없다)"])
    if mine_s:
        out += ["", "「다름」 = 큰 블로그들은 함께 하는데 내 글은 다른 곳 → 새 시도 후보"]
    os.makedirs(os.path.dirname(os.path.abspath(a.out)), exist_ok=True)
    with open(a.out, "w", encoding="utf-8") as f:
        f.write("\n".join(out) + "\n")
    print(f"OK blogs={len(blogs)} posts={len(files)} common={n_common} mine={len(mine)} out={a.out}")
    return 0


def main():
    _ensure_utf8_stdout()
    ap = argparse.ArgumentParser(description="본보기 엔진 — 큰 블로그의 글 쓰는 결을 숫자로 센다")
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("pick")
    p.add_argument("--in", dest="inp", required=True)
    p.add_argument("--top", type=int, default=3)
    p.add_argument("--posts", type=int, default=5)
    p.add_argument("--days", type=int, default=180)
    p.add_argument("--today")
    p.add_argument("--match", default="", help="업계 낱말 (쉼표) — 최근 글 제목에 이 낱말이 든 곳을 먼저")
    p.add_argument("--fit", type=float, default=0.25, help="업계 맞음 = 제목의 이 비율 이상 (최소 2편)")
    p.add_argument("--big", type=int, default=1000, help="큰 블로그 = 이웃 수 이 이상")
    p.add_argument("--big-react", type=float, default=20, help="이웃을 못 읽었을 때 큰 블로그 = 반응 중앙값 이 이상")
    p.add_argument("--out", required=True)
    s = sub.add_parser("stats")
    s.add_argument("--dir", required=True)
    s.add_argument("--mine")
    s.add_argument("--out", required=True)
    a = ap.parse_args()
    return cmd_pick(a) if a.cmd == "pick" else cmd_stats(a)


if __name__ == "__main__":
    sys.exit(main())
