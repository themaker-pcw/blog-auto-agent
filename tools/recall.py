"""blog-auto-agent 기억 찾기 — 흩어져 있는 내 자료(재료 창고 · 조사 기록 · 지난 글 · 내 블로그 글 · 작업 기록 · Claude 메모리)를
한꺼번에 찾아 출처가 붙은 조각으로 돌려주고, 끝낸 글이 지난 글과 얼마나 닮았는지 잰다.

  python recall.py find "<찾을 말>" [--top 8] [--src 재료,조사,지난글,블로그,작업,메모리] [--worklog <폴더>] [--out <파일>]
  python recall.py similar <final.md> [--top 3] [--skip <이번 글 폴더>] [--out <파일>]
  python recall.py mine-sync --id <블로그 아이디>       (내 블로그 공개 글을 엔진이 직접 받는다 — 먼저 이것)
  python recall.py mine-js --id <블로그 아이디> --name <저장 이름> --out <파일.repl.js>   (mine-sync 가 막혔을 때 — Aside)
  python recall.py mine-add <repl 이 쓴 .json> [--id <블로그 아이디>]
  python recall.py stat
  python recall.py bench-cands --ids <아이디,아이디,…> --out <cands.txt>   (본보기 후보마다 이웃 수 · 최근 글 12편 — 브라우저 없이)
  python recall.py published [--days 30]   (임시저장한 글과 사람이 고쳐 발행한 글을 견줘 out/<글>/published.md — mine-sync 다음에)

published — out/<글>/naver.md 가 있고 published.md 가 없는 글마다, 저장한 날 뒤에 올라온 내 블로그 카드에서
  제목 · 본문 앞부분 닮음 0.5 이상인 글을 찾아 문장끼리 견준다 → 고침(앞 → 뒤) · 뺌 · 더함 · 그대로 비율.
  못 찾으면 다음에 다시 보고, --days 가 지나도 못 찾으면 「못 찾음」으로 적고 그만 본다. 끝 줄 PUBLISHED N … / NONE …

어디를 찾나 (--home 아래 · 기본 ~/blog-auto-agent)
  재료    materials.md
  조사    research/runs/*/cards.json · news.json · topics.json
  지난글  out/*/final.md · intent.md (AI 와 함께 쓴 글)
  블로그  mine/<logNo>.md (내 블로그에 올린 글 카드 — mine-sync 가 새 글만 받아 쌓는다)

내 블로그 글 카드 (~/blog-auto-agent/mine/)
  <logNo>.md  프런트매터(logNo · title · date · url · category · open · sympathy · comments · chars · keywords · gist · synced) + 본문
  index.md    프런트매터(blog · synced · posts · newest) + 한 편에 한 줄
  df.json     낱말마다 몇 편에 나왔나 (키워드 · 닮음 재기용 — 새 글을 받을 때만 더한다)
  mine-sync 는 목록을 앞에서부터 보다가 아는 글이 나오면 멈추고 새 글만 받는다 · 6시간 안에 받았으면 네이버에 묻지 않는다
  작업    --worklog 폴더의 .md · .txt (voice.md 「나」 칸 「작업 기록 폴더」)
  메모리  ~/.claude/projects/*/memory/*.md (Claude 메모리)

find — 글자 두 개씩 끊어 BM25 로 잰다 (형태소 분석기 없이 한국어가 된다) · 조각마다 출처 · 파일 · 줄 · 날짜 · 점수.
similar — 1단: 카드 프런트매터(제목 · 키워드)만 읽어 모든 글을 훑고 · 2단: 앞선 12편과 지난 글만 본문까지 읽어
  글자 세 개씩 끊은 tf-idf 코사인(글 닮음)과 제목 두 글자 겹침(제목 닮음)을 잰다.
  판정: 높음 = 글 0.4 이상 또는 제목 0.6 이상 · 비슷 = 글 0.15 이상 또는 제목 0.3 이상 · 낮음 = 그 밖
  오래됨 = 높음 · 비슷이어도 --old-months(기본 12) 개월보다 오래된 글 — 다시 올려도 된다 (묻지 않고 알림만)
  (2026-12-20 내 블로그 59편으로 맞춤: 주제가 다른 글 0.01~0.13 · 같은 글 절반 복사 0.72)
  (모든 글에 들어가는 인사 · 맺음말은 idf 가 낮아 점수를 거의 올리지 않는다)

mine-js 쓰는 법
  1. python recall.py mine-js --id <블로그 아이디> --name mine-20261220 --out <폴더>/mine.repl.js
  2. 파일 내용을 그대로 Aside repl(mcp__aside__repl)에 보낸다 (읽기 전용 — 목록 API 와 글 화면만 연다)
  3. 끝 줄 JSON: {"ok":true,"path":"…json","listed":N,"saved":M,"more":K} → python recall.py mine-add <path>
     more 가 0 보다 크면 1~3 을 한 번 더 (이미 받은 글은 건너뛴다 — 한 번에 80편)
     {"ok":false,"why":"NO_LIST" | "<오류 글>"} → 블로그 아이디를 확인한다

끝나는 값: 0 = 했다 · 1 = similar 에서 「높음」이 있다 · 2 = 인자 · 파일이 틀렸다
"""
import argparse
import glob
import json
import math
import os
import re
import sys
import time
import urllib.request
from collections import Counter
from html.parser import HTMLParser

SRC_ALL = ["재료", "조사", "지난글", "블로그", "작업", "메모리"]
CHUNK = 360


def _ensure_utf8_stdout():
    for s in (sys.stdout, sys.stderr):
        try:
            if (s.encoding or "").lower().replace("-", "") != "utf8":
                s.reconfigure(encoding="utf-8")
        except Exception:
            pass


def home_dir(a):
    return os.path.expanduser(a.home or os.environ.get("BLOG_AUTO_HOME") or "~/blog-auto-agent")


def store_path(home):
    return os.path.join(home, "mine", "posts.jsonl")


# ── 글 읽기 ──────────────────────────────────────────────

def read(p):
    with open(p, encoding="utf-8", errors="replace") as f:
        return f.read()


def day(ts):
    return time.strftime("%Y-%m-%d", time.localtime(ts))


def chunks_of_text(text, base_line=1):
    """빈 줄로 나눈 문단을 CHUNK 자 안팎으로 묶는다 → (첫 줄 번호, 글)"""
    out, buf, start, line = [], [], None, base_line
    for para in re.split(r"(\n\s*\n)", text):
        if not para.strip():
            line += para.count("\n")
            continue
        if start is None:
            start = line
        buf.append(para.strip())
        line += para.count("\n")
        if sum(len(b) for b in buf) >= CHUNK:
            out.append((start, "\n".join(buf)))
            buf, start = [], None
    if buf:
        out.append((start, "\n".join(buf)))
    # 너무 긴 한 문단은 자른다
    res = []
    for ln, t in out:
        if len(t) <= CHUNK * 2:
            res.append((ln, t))
        else:
            for i in range(0, len(t), CHUNK):
                res.append((ln, t[i:i + CHUNK]))
    return res


def flat(v):
    if isinstance(v, dict):
        return " · ".join(s for s in (flat(x) for x in v.values()) if s)
    if isinstance(v, list):
        return " · ".join(s for s in (flat(x) for x in v) if s)
    if isinstance(v, (str, int, float)) and not isinstance(v, bool):
        return str(v)
    return ""


# ── 내 블로그 글 카드 (mine/<logNo>.md — 프런트매터 + 본문) ─────────────

FM_KEYS = ["logNo", "title", "date", "url", "category", "open", "sympathy", "comments", "chars", "keywords", "gist", "synced"]
STOP = set(("그리고 그래서 하지만 그런데 이번 정말 우리 아이 아이들 학생 학생들 학부모님 원장 원장입니다 안녕하세요 감사합니다 "
            "있습니다 입니다 있어요 해요 이렇게 그렇게 때문 그것 이것 하는 있는 없는 같은 많은 다른 어떤 가장 먼저 "
            "합니다 했습니다 됩니다 하고 해서 하면 하지 이제 오늘 지금 바로 모두 함께 그냥 너무 아주 조금 많이").split())
JOSA = re.compile(r"(에서는|에서도|에서|에게는|에게|으로는|으로|부터|까지|처럼|보다|이라는|라는|이라고|라고|이다|입니다|"
                  r"합니다|했다|해요|하는|하고|이고|이며|에는|에도|은|는|이|가|을|를|에|의|와|과|도|만|로|요)$")


VERB = re.compile(r"(습니다|었다|았다|였다|했다|니다|세요|네요|어요|아요|해요|지요|겠다|었고|았고|는데|지만|어서|아서|려고|으면|하게|되는|되어|된다|한다)$")


def words(text):
    out = []
    for w in re.findall(r"[가-힣A-Za-z0-9]{2,}", text):
        w2 = JOSA.sub("", w) if re.search(r"[가-힣]", w) else w.lower()
        if len(w2) >= 2 and w2 not in STOP and not w2.isdigit() and not VERB.search(w2):
            out.append(w2)
    return out


def mine_dir(home):
    return os.path.join(home, "mine")


def card_path(home, no):
    return os.path.join(mine_dir(home), "%s.md" % no)


def parse_card(path, body=True):
    """프런트매터만 (body=False) 또는 본문까지 읽는다"""
    meta, text = {}, ""
    with open(path, encoding="utf-8", errors="replace") as f:
        if f.readline().strip() != "---":
            return None
        for l in f:
            if l.strip() == "---":
                break
            if ":" in l:
                k, v = l.split(":", 1)
                meta[k.strip()] = v.strip()
        if body:
            text = f.read().strip()
    meta["open"] = meta.get("open", "true") != "false"
    meta["keywords"] = [w.strip() for w in meta.get("keywords", "").split(",") if w.strip()]
    for k in ("sympathy", "comments", "chars"):
        try:
            meta[k] = int(meta.get(k) or 0)
        except ValueError:
            meta[k] = 0
    meta["text"] = text
    meta["path"] = path
    return meta


def write_card(home, p):
    lines = ["---"]
    for k in FM_KEYS:
        v = p.get(k, "")
        if isinstance(v, list):
            v = ", ".join(v)
        elif isinstance(v, bool):
            v = "true" if v else "false"
        lines.append("%s: %s" % (k, str(v).replace("\n", " ").strip()))
    lines += ["---", "", (p.get("text") or "").strip(), ""]
    with open(card_path(home, p["logNo"]), "w", encoding="utf-8", newline="\n") as f:
        f.write("\n".join(lines))


def load_df(home):
    p = os.path.join(mine_dir(home), "df.json")
    if os.path.exists(p):
        try:
            d = json.loads(read(p))
            return d.get("n", 0), Counter(d.get("df", {}))
        except ValueError:
            pass
    return 0, Counter()


def save_df(home, n, df):
    with open(os.path.join(mine_dir(home), "df.json"), "w", encoding="utf-8") as f:
        json.dump({"n": n, "df": dict(df)}, f, ensure_ascii=False)


def keywords_of(text, n, df, k=10):
    tf = Counter(words(text))
    sc = {w: (1 + math.log(c)) * math.log((n + 1) / (df.get(w, 0) + 0.5)) for w, c in tf.items()}
    return [w for w, _ in sorted(sc.items(), key=lambda x: (-x[1], x[0]))[:k]]


HEAD_DATE = re.compile(r"^\d{4}\. ?\d{1,2}\. ?\d{1,2}\. ?\d{1,2}:\d{2}$")


def clean_head(text, title):
    """스마트에디터 본문 맨 앞의 분류 · 제목 · 글쓴이 · 날짜 줄을 뗀다 (날짜 줄이 앞 8줄 안에 있을 때만)"""
    lines = text.split("\n")
    nz = [i for i, l in enumerate(lines) if l.strip()][:8]
    for i in nz:
        if HEAD_DATE.match(lines[i].strip()):
            return "\n".join(lines[i + 1:]).strip()
    return text.strip()


def gist_of(text):
    for s in re.split(r"(?<=[.!?。])\s+|\n", text):
        s = s.strip()
        if len(s) >= 25 and not re.search(r"안녕하세요|원장입니다|이웃추가", s):
            return s[:120]
    return ""


def migrate_jsonl(home):
    """2026-12-20 첫 판(posts.jsonl)을 카드로 옮긴다"""
    old = store_path(home)
    if not os.path.exists(old):
        return
    rows = []
    with open(old, encoding="utf-8") as f:
        for l in f:
            if l.strip():
                try:
                    rows.append(json.loads(l))
                except ValueError:
                    pass
    os.remove(old)          # 먼저 지운다 — save_posts 가 load_cards 를 다시 부른다
    save_posts(home, rows, migrating=True)


def load_cards(home, body=False):
    migrate_jsonl(home)
    out = []
    for p in sorted(glob.glob(os.path.join(mine_dir(home), "*.md"))):
        if os.path.basename(p) == "index.md":
            continue
        c = parse_card(p, body)
        if c and c.get("logNo"):
            out.append(c)
    out.sort(key=lambda c: (c.get("date", ""), c.get("logNo", "")), reverse=True)
    return out


def load_posts(home):
    return load_cards(home, body=True)


def read_index(home):
    p = os.path.join(mine_dir(home), "index.md")
    meta = {}
    if os.path.exists(p):
        with open(p, encoding="utf-8") as f:
            if f.readline().strip() == "---":
                for l in f:
                    if l.strip() == "---":
                        break
                    if ":" in l:
                        k, v = l.split(":", 1)
                        meta[k.strip()] = v.strip()
    return meta


def write_index(home, blog="", synced=""):
    cards = load_cards(home)
    old = read_index(home)
    lines = ["---", "blog: %s" % (blog or old.get("blog", "")), "synced: %s" % (synced or old.get("synced", "")),
             "posts: %d" % len(cards), "newest: %s" % (cards[0]["logNo"] if cards else ""), "---", "",
             "# 내 블로그 글 카드 — 한 줄에 한 편 (recall 이 만든다 · 손대지 않는다)", ""]
    for c in cards:
        lines.append("- %s · 「%s」 · %s · %s.md" % (c.get("date", ""), c.get("title", ""), ", ".join(c["keywords"][:6]), c["logNo"]))
    with open(os.path.join(mine_dir(home), "index.md"), "w", encoding="utf-8", newline="\n") as f:
        f.write("\n".join(lines) + "\n")


def save_posts(home, posts, migrating=False):
    """새 글은 df 에 더하고 카드를 쓴다 · 이미 있는 글은 카드만 갈아 끼운다 → (전체, 새로)"""
    os.makedirs(mine_dir(home), exist_ok=True)
    known = {c["logNo"] for c in load_cards(home)} if not migrating else set()
    n, df = load_df(home)
    fresh = [p for p in posts if p.get("logNo") and str(p["logNo"]) not in known]
    for p in fresh:
        n += 1
        df.update(set(words(p.get("title", "") + "\n" + p.get("text", ""))))
    today = time.strftime("%Y-%m-%d")
    for p in posts:
        if not p.get("logNo"):
            continue
        p = dict(p, logNo=str(p["logNo"]))
        t = clean_head(p.get("text", ""), p.get("title", ""))
        p["text"] = t
        p["chars"] = len(re.sub(r"\s", "", t))
        p["keywords"] = keywords_of(p.get("title", "") + "\n" + t, n, df)
        p["gist"] = gist_of(t)
        p["synced"] = today
        write_card(home, p)
    save_df(home, n, df)
    if migrating:
        return len(posts), len(fresh)
    write_index(home)
    return len(load_cards(home)), len(fresh)


def gather(home, srcs, worklog=""):
    """찾을 조각 전부 → dict(src, file, line, date, text)"""
    items = []

    def add_file(src, path, text=None, date=None):
        try:
            t = read(path) if text is None else text
            d = date or day(os.path.getmtime(path))
        except OSError:
            return
        for ln, c in chunks_of_text(t):
            items.append({"src": src, "file": path, "line": ln, "date": d, "text": c})

    if "재료" in srcs:
        p = os.path.join(home, "materials.md")
        if os.path.exists(p):
            add_file("재료", p)
    if "조사" in srcs:
        for p in sorted(glob.glob(os.path.join(home, "research", "runs", "*", "*.json"))):
            if os.path.basename(p) not in ("cards.json", "news.json", "topics.json"):
                continue
            try:
                data = json.loads(read(p))
            except ValueError:
                continue
            rows = data if isinstance(data, list) else next((v for v in data.values() if isinstance(v, list)), [data]) if isinstance(data, dict) else [data]
            d = day(os.path.getmtime(p))
            for i, r in enumerate(rows):
                t = flat(r)
                if t.strip():
                    items.append({"src": "조사", "file": p, "line": i + 1, "date": (r.get("date") if isinstance(r, dict) and isinstance(r.get("date"), str) else d), "text": t[:CHUNK * 2]})
    if "지난글" in srcs:
        for p in sorted(glob.glob(os.path.join(home, "out", "*", "final.md")) + glob.glob(os.path.join(home, "out", "*", "intent.md"))):
            add_file("지난글", p)
    if "블로그" in srcs:
        for post in load_posts(home):
            t = (post.get("title", "") + "\n\n" + post.get("text", "")).strip()
            items_before = len(items)
            for ln, c in chunks_of_text(t):
                items.append({"src": "블로그", "file": post.get("url", ""), "line": ln, "date": post.get("date", ""), "text": c, "title": post.get("title", "")})
            del items_before
    if "작업" in srcs and worklog:
        wl = os.path.expanduser(worklog)
        for p in sorted(glob.glob(os.path.join(wl, "**", "*.md"), recursive=True) + glob.glob(os.path.join(wl, "**", "*.txt"), recursive=True))[:2000]:
            add_file("작업", p)
    if "메모리" in srcs:
        for p in sorted(glob.glob(os.path.join(os.path.expanduser("~/.claude/projects"), "*", "memory", "*.md"))):
            if os.path.basename(p) == "MEMORY.md":
                continue
            add_file("메모리", p)
    return items


# ── 찾기 (BM25 · 글자 두 개) ─────────────────────────────

def grams(text, n=2):
    out = []
    for w in re.findall(r"[0-9A-Za-z가-힣]+", text.lower()):
        if re.fullmatch(r"[0-9a-z]+", w):
            out.append(w)
        elif len(w) < n:
            out.append(w)
        else:
            out.extend(w[i:i + n] for i in range(len(w) - n + 1))
    return out


def find(items, query, top=8):
    q = grams(query)
    if not q or not items:
        return []
    docs = [Counter(grams(it["text"])) for it in items]
    N = len(docs)
    avg = sum(sum(d.values()) for d in docs) / N or 1
    df = Counter()
    for d in docs:
        df.update(set(d))
    qset = Counter(q)
    k1, b = 1.2, 0.75
    scored = []
    for it, d in zip(items, docs):
        L = sum(d.values()) or 1
        s = 0.0
        hit = 0
        for g, qn in qset.items():
            f = d.get(g, 0)
            if not f:
                continue
            hit += 1
            idf = math.log(1 + (N - df[g] + 0.5) / (df[g] + 0.5))
            s += idf * f * (k1 + 1) / (f + k1 * (1 - b + b * L / avg))
        if hit:
            cover = hit / len(qset)
            scored.append((s * (0.5 + cover), cover, it))
    scored.sort(key=lambda x: -x[0])
    res, seen = [], set()
    for s, cover, it in scored:
        key = (it["file"], it["line"])
        if key in seen:
            continue
        seen.add(key)
        res.append(dict(it, score=round(s, 2), cover=round(cover, 2)))
        if len(res) >= top:
            break
    return res


# ── 닮음 (tf-idf · 글자 세 개) ───────────────────────────

def body_text(md):
    t = re.sub(r"^\[(사진|그림)[^\]]*\]\s*$", "", md, flags=re.M)
    t = re.sub(r"^태그\s*[:：].*$", "", t, flags=re.M)
    return t


def title_of(md):
    m = re.search(r"^#\s+(.+)$", md, flags=re.M)
    if m:
        return m.group(1).strip()
    for l in md.splitlines():
        if l.strip():
            return l.strip()[:80]
    return ""


def dice(a, b):
    A, B = set(grams(a)), set(grams(b))
    if not A or not B:
        return 0.0
    return 2 * len(A & B) / (len(A) + len(B))


def tfidf_cos(target, others):
    tv = Counter(grams(target, 3))
    ov = [Counter(grams(o, 3)) for o in others]
    N = len(ov) + 1
    df = Counter(tv.keys())
    for v in ov:
        df.update(v.keys())
    idf = {g: math.log((N + 1) / (c + 0.5)) for g, c in df.items()}

    def vec(c):
        return {g: (1 + math.log(f)) * idf[g] for g, f in c.items()}

    t = vec(tv)
    tn = math.sqrt(sum(x * x for x in t.values())) or 1
    res = []
    for v in ov:
        o = vec(v)
        on = math.sqrt(sum(x * x for x in o.values())) or 1
        dot = sum(w * o.get(g, 0) for g, w in t.items())
        res.append(dot / (tn * on))
    return res


def verdict(body, title):
    if body >= 0.4 or title >= 0.6:
        return "높음"
    if body >= 0.15 or title >= 0.3:
        return "비슷"
    return "낮음"


def months_ago(date, today=None):
    try:
        y, m, d = (int(x) for x in str(date)[:10].split("-"))
    except ValueError:
        return 0
    t = today or time.localtime()
    return (t.tm_year - y) * 12 + (t.tm_mon - m) - (1 if t.tm_mday < d else 0)


def similar(home, final_path, top=3, skip="", wide=12, old_months=12):
    """1단 — 카드의 프런트매터(제목 · 키워드)만 읽어 모든 글을 훑는다 · 2단 — 앞선 wide 편만 본문까지 읽어 잰다"""
    md = read(final_path)
    t_title, t_body = title_of(md), body_text(md)
    n, df = load_df(home)
    t_kw = set(keywords_of(t_title + "\n" + t_body, n, df, 15))
    pre = []
    for c in load_cards(home, body=False):
        kw = set(c["keywords"])
        kov = len(t_kw & kw) / (min(len(t_kw), len(kw)) or 1)
        pre.append((max(kov, dice(t_title, c.get("title", ""))), c))
    pre.sort(key=lambda x: -x[0])
    cands = []
    for _, c in pre[:wide]:
        p = parse_card(c["path"], body=True)
        cands.append({"kind": "블로그", "title": p.get("title", ""), "date": p.get("date", ""), "where": p.get("url", ""), "text": p.get("text", ""), "open": p.get("open", True)})
    me = os.path.normcase(os.path.abspath(os.path.dirname(final_path)))
    skipn = os.path.normcase(os.path.abspath(os.path.expanduser(skip))) if skip else ""
    for p in sorted(glob.glob(os.path.join(home, "out", "*", "final.md"))):
        d = os.path.normcase(os.path.abspath(os.path.dirname(p)))
        if d in (me, skipn):
            continue
        m = read(p)
        cands.append({"kind": "지난글", "title": title_of(m), "date": os.path.basename(os.path.dirname(p))[:10], "where": p, "text": body_text(m), "open": True})
    if not cands:
        return t_title, []
    cos = tfidf_cos(t_body, [c["text"] for c in cands])
    rows = []
    for c, s in zip(cands, cos):
        ts = dice(t_title, c["title"])
        v = verdict(s, ts)
        age = months_ago(c.get("date", ""))
        if v != "낮음" and old_months and age >= old_months:
            v = "오래됨"      # 닮았어도 기간이 지나 다시 올려도 된다 (2026-12-20)
        rows.append(dict(c, body=round(s, 2), titlesim=round(ts, 2), verdict=v, months=age))
    order = {"높음": 0, "비슷": 1, "오래됨": 2, "낮음": 3}
    rows.sort(key=lambda r: (order[r["verdict"]], -max(r["body"], r["titlesim"])))
    return t_title, rows[:top]


# ── 내 블로그 글 받기 (Aside repl 코드) ──────────────────

MINE_JS = r'''{
  const ID = __ID__;
  const NAME = __NAME__;
  const KNOWN = new Set(__KNOWN__);
  const MAX = 80;
  let t = null, res = null;
  try {
    t = await openTab('https://m.blog.naver.com/' + ID);
    await sleep(2500);
    const r = await t.evaluate(async ({ ID, known, MAX }) => {
      const K = new Set(known);
      const list = [];
      for (let p = 1; p <= 60; p++) {
        const res = await fetch(`/api/blogs/${ID}/post-list?categoryNo=0&itemCount=30&page=${p}`, { credentials: 'include' });
        if (!res.ok) break;
        const j = await res.json();
        const it = (j.result && j.result.items) || [];
        if (!it.length) break;
        list.push(...it);
      }
      if (!list.length) return { why: 'NO_LIST' };
      const todo = list.filter(x => !K.has(String(x.logNo)));
      const pick = todo.slice(0, MAX);
      const posts = [];
      for (let i = 0; i < pick.length; i += 6) {
        const part = await Promise.all(pick.slice(i, i + 6).map(async x => {
          let text = '';
          try {
            const h = await (await fetch(`/${ID}/${x.logNo}`, { credentials: 'include' })).text();
            const d = new DOMParser().parseFromString(h, 'text/html');
            const main = d.querySelector('.se-main-container') || d.querySelector('#viewTypeSelector') || d.querySelector('.post_ct');
            if (main) {
              main.querySelectorAll('script,style').forEach(e => e.remove());
              main.querySelectorAll('p,div.se-text-paragraph,br,li,h1,h2,h3').forEach(e => e.append('\n'));
              text = main.textContent.replace(/\u200b/g, '').replace(/[ \t]+/g, ' ').replace(/\n\s*\n\s*\n+/g, '\n\n').trim();
            }
          } catch (e) {}
          if (!text) text = (x.briefContents || '').replace(/&quot;/g, '"').replace(/&amp;/g, '&');
          const dt = new Date(x.addDate);
          return { logNo: String(x.logNo), title: x.titleWithInspectMessage || '', date: dt.toISOString().slice(0, 10),
                   url: `https://blog.naver.com/${ID}/${x.logNo}`, category: x.categoryName || '', open: !x.notOpen,
                   sympathy: x.sympathyCnt || 0, comments: x.commentCnt || 0, text };
        }));
        posts.push(...part);
      }
      return { listed: list.length, more: todo.length - pick.length, posts };
    }, { ID, known: Array.from(KNOWN), MAX });
    if (r.why) {
      res = { ok: false, why: r.why };
    } else {
      const out = fs.resolvePath(NAME + '.json');
      await fs.writeFile(out, JSON.stringify({ id: ID, listed: r.listed, posts: r.posts }));
      res = { ok: true, path: out, listed: r.listed, saved: r.posts.length, more: r.more };
    }
  } catch (e) {
    res = { ok: false, why: String(e && e.message || e).slice(0, 200) };
  }
  try { if (t) await t.close(); } catch (e) {}
  console.log(JSON.stringify(res));
}
'''


UA = {"User-Agent": "Mozilla/5.0 (Linux; Android 13) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120 Mobile Safari/537.36"}


class _MainText(HTMLParser):
    """.se-main-container (스마트에디터 ONE) · #viewTypeSelector · .post_ct 안의 글만 모은다"""
    VOID = {"br", "img", "hr", "input", "meta", "link", "wbr", "source", "col", "area", "embed", "param", "track"}
    BREAK = {"p", "br", "li", "h1", "h2", "h3", "h4", "tr", "div", "blockquote"}

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.depth = 0      # 본문 div 안에서 열린 태그 수 (0 = 본문 밖)
        self.done = False
        self.skip = 0
        self.buf = []

    def handle_starttag(self, tag, attrs):
        if self.depth:
            if tag in ("script", "style"):
                self.skip += 1
            if tag in self.BREAK:
                self.buf.append("\n")
            if tag not in self.VOID:
                self.depth += 1
            return
        if self.done or tag != "div":
            return
        d = dict(attrs)
        cls = " " + (d.get("class") or "") + " "
        if " se-main-container " in cls or d.get("id") == "viewTypeSelector" or " post_ct " in cls:
            self.depth = 1

    def handle_endtag(self, tag):
        if not self.depth or tag in self.VOID:
            return
        if tag in ("script", "style") and self.skip:
            self.skip -= 1
        if tag in self.BREAK:
            self.buf.append("\n")
        self.depth -= 1
        if self.depth == 0:
            self.done = True

    def handle_data(self, data):
        if self.depth and not self.skip:
            self.buf.append(data)

    def text(self):
        t = "".join(self.buf).replace("\u200b", "")
        t = re.sub(r"[ \t\xa0]+", " ", t)
        t = re.sub(r" *\n *", "\n", t)
        return re.sub(r"\n{3,}", "\n\n", t).strip()


def http_get(url, referer=""):
    h = dict(UA)
    if referer:
        h["Referer"] = referer
    req = urllib.request.Request(url, headers=h)
    with urllib.request.urlopen(req, timeout=20) as r:
        return r.read().decode("utf-8", "replace")


NOISE = {"이웃추가", "본문 기타 기능", "공감", "댓글", "공유하기", "신고하기"}


def post_text(html):
    p = _MainText()
    p.feed(html)
    lines = [l for l in p.text().split("\n") if l.strip() not in NOISE]
    return re.sub(r"\n{3,}", "\n\n", "\n".join(lines)).strip()


def cmd_mine_sync(a):
    """내 블로그 공개 글을 엔진이 직접 받는다 (브라우저 · MCP 없이 — 목록 API + 글 화면 HTML)"""
    home = home_dir(a)
    idx = read_index(home)
    if not a.force and idx.get("synced") and idx.get("blog") == a.id:
        try:
            age = (time.time() - time.mktime(time.strptime(idx["synced"], "%Y-%m-%d %H:%M"))) / 3600
        except ValueError:
            age = 1e9
        if age < a.fresh_hours:
            print("최근에 받음 (%s · %.1f시간 전) → 건너뜀 · 내 블로그 글 %s편 (--force 면 지금 다시)" % (idx["synced"], age, idx.get("posts", "?")))
            return 0
    known = {c["logNo"] for c in load_cards(home)}
    ref = "https://m.blog.naver.com/%s" % a.id
    listed = []
    try:
        for page in range(1, 61):
            j = json.loads(http_get("https://m.blog.naver.com/api/blogs/%s/post-list?categoryNo=0&itemCount=30&page=%d" % (a.id, page), ref))
            it = (j.get("result") or {}).get("items") or []
            if not it:
                break
            listed.extend(it)
            if known and any(str(x.get("logNo")) in known for x in it):
                break   # 새 글은 맨 앞에 온다 — 아는 글이 나온 쪽에서 멈춘다
    except Exception as e:
        print("목록을 못 받음: %s → Aside 로: mine-js" % str(e)[:150])
        return 2
    if not listed:
        print("목록이 비었다 — 블로그 아이디(%s)를 확인한다 · 막혔으면 Aside 로: mine-js" % a.id)
        return 2
    todo = [x for x in listed if str(x.get("logNo")) not in known][: a.max]
    posts, fail = [], 0
    for x in todo:
        no = str(x["logNo"])
        text = ""
        try:
            text = post_text(http_get("https://m.blog.naver.com/%s/%s" % (a.id, no), ref))
        except Exception:
            fail += 1
        if not text:
            text = re.sub(r"&quot;", '"', x.get("briefContents") or "")
        posts.append({"logNo": no, "title": x.get("titleWithInspectMessage", ""),
                      "date": day((x.get("addDate") or 0) / 1000), "url": "https://blog.naver.com/%s/%s" % (a.id, no),
                      "category": x.get("categoryName", ""), "open": not x.get("notOpen"),
                      "sympathy": x.get("sympathyCnt", 0), "comments": x.get("commentCnt", 0), "text": text})
        time.sleep(a.wait)
    total, new = save_posts(home, posts) if posts else (len(known), 0)
    more = len([x for x in listed if str(x.get("logNo")) not in known]) - len(todo)
    write_index(home, blog=a.id, synced=time.strftime("%Y-%m-%d %H:%M") if more <= 0 else "")
    print("목록 %d편을 훑음 · 새 글 %d편 받음 · 본문 못 읽은 글 %d편 (요약으로 둠) · 남은 글 %d편%s · 내 블로그 글 %d편 → %s"
          % (len(listed), new, fail, more, " → 한 번 더 돌린다" if more > 0 else "", total, mine_dir(home)))
    return 0


def cmd_mine_js(a):
    home = home_dir(a)
    known = [c["logNo"] for c in load_cards(home)]
    js = (MINE_JS.replace("__ID__", json.dumps(a.id))
          .replace("__NAME__", json.dumps(a.name, ensure_ascii=False))
          .replace("__KNOWN__", json.dumps(known)))
    with open(a.out, "w", encoding="utf-8", newline="\n") as f:
        f.write(js)
    print("OK %s · 이미 받은 글 %d편은 건너뛴다" % (a.out, len(known)))
    return 0


def cmd_mine_add(a):
    home = home_dir(a)
    try:
        data = json.loads(read(a.file))
    except (OSError, ValueError) as e:
        print("읽지 못함: %s" % e)
        return 2
    posts = data.get("posts", []) if isinstance(data, dict) else data
    total, new = save_posts(home, posts)
    if isinstance(data, dict) and data.get("id"):
        write_index(home, blog=data["id"])
    print("내 블로그 글 %d편 (새로 %d편) → %s" % (total, new, mine_dir(home)))
    return 0


def cmd_bench_cands(a):
    """본보기 후보 블로그마다 이웃 수 · 최근 글(날짜 · 공감 · 댓글 · 제목)을 엔진이 직접 받아 cands.txt 꼴로 쓴다 (브라우저 없이)"""
    ids = []
    for x in (a.ids or "").split(","):
        x = x.strip().rstrip("/").split("/")[-1]
        if x and x not in ids:
            ids.append(x)
    if not ids:
        print("NONE 블로그 아이디가 없다 (--ids a,b,c)")
        return 2
    lines = ["# 본보기 후보 — recall bench-cands · %s · 이웃 = 네이버 공개 정보(subscriberCount)" % time.strftime("%Y-%m-%d %H:%M")]
    ok, fail = 0, []
    for bid in ids:
        ref = "https://m.blog.naver.com/%s" % bid
        try:
            info = json.loads(http_get("https://m.blog.naver.com/api/blogs/%s" % bid, ref)).get("result") or {}
            j = json.loads(http_get("https://m.blog.naver.com/api/blogs/%s/post-list?categoryNo=0&itemCount=%d&page=1" % (bid, a.posts), ref))
            items = (j.get("result") or {}).get("items") or []
        except Exception as e:
            fail.append("%s(%s)" % (bid, str(e)[:40]))
            continue
        nb = info.get("subscriberCount")
        name = (info.get("blogName") or "").replace("|", "/")
        lines.append("BLOG: %s | %s | %s" % (bid, name, "안 보임" if nb is None else nb))
        for x in items[: a.posts]:
            lines.append("https://blog.naver.com/%s/%s | %s | %s | %s | %s" % (
                bid, x.get("logNo"), day((x.get("addDate") or 0) / 1000), x.get("sympathyCnt", 0), x.get("commentCnt", 0),
                (x.get("titleWithInspectMessage") or "").replace("|", "/")))
        ok += 1
        time.sleep(a.wait)
    with open(a.out, "w", encoding="utf-8", newline="\n") as f:
        f.write("\n".join(lines) + "\n")
    print("%s 후보 %d곳 받음 · 못 받음 %d곳%s → %s" % ("OK" if ok else "NONE", ok, len(fail),
          (" (" + ", ".join(fail) + " → Aside 로 읽어 같은 꼴로 덧붙인다)") if fail else "", a.out))
    return 0 if ok else 1


# ── 발행 견주기 — 임시저장한 글과 사람이 고쳐 발행한 글 ──────────────

SENT_RE = re.compile(r"(?<=[.!?。…])\s+|(?<=[요다죠까])\s+(?=\S)")


def sentences(text):
    out = []
    for line in text.splitlines():
        line = line.strip()
        if not line or re.match(r"^(\[(사진|그림)|!\[|#|태그\s*[:：])", line):
            continue
        for s in SENT_RE.split(line):
            s = re.sub(r"\s+", " ", s).strip()
            if len(re.sub(r"\W", "", s)) >= 2:
                out.append(s)
    return out


def bare(s):
    return re.sub(r"[\W_]+", "", s)


def draft_body(md):
    """naver.md · final.md — 제목줄 · 그림줄 · 태그줄을 빼고 본문만"""
    lines = md.splitlines()
    if lines and lines[0].startswith("# "):
        lines = lines[1:]
    return "\n".join(lines)


def compare(saved, posted):
    import difflib
    A, B = sentences(saved), sentences(posted)
    sm = difflib.SequenceMatcher(None, [bare(x) for x in A], [bare(x) for x in B], autojunk=False)
    fixed, cut, added, same = [], [], [], 0
    for op, i1, i2, j1, j2 in sm.get_opcodes():
        if op == "equal":
            same += i2 - i1
            continue
        a_side, b_side = A[i1:i2], B[j1:j2]
        used = set()
        for x in a_side:
            best, bj = 0.0, -1
            for k, y in enumerate(b_side):
                if k in used:
                    continue
                r = difflib.SequenceMatcher(None, bare(x), bare(y)).ratio()
                if r > best:
                    best, bj = r, k
            if bj >= 0 and best >= 0.45:
                used.add(bj)
                if bare(x) != bare(b_side[bj]):
                    fixed.append((x, b_side[bj]))
                else:
                    same += 1
            else:
                cut.append(x)
        added += [y for k, y in enumerate(b_side) if k not in used]
    keep = same / max(1, len(A))
    return fixed, cut, added, keep, len(A)


def cmd_published(a):
    """out/<글>/ 가운데 올린(임시저장 · 파일만) 글을 내 블로그 카드에서 찾아, 사람이 발행 전에 고친 문장을 published.md 로 남긴다"""
    home = home_dir(a)
    cards = [c for c in load_cards(home, body=True) if c.get("open", True)]
    today = time.strftime("%Y-%m-%d")
    found, waiting, gone, lines = 0, 0, 0, []
    for d in sorted(glob.glob(os.path.join(home, "out", "*", ""))):
        name = os.path.basename(os.path.normpath(d))
        saved_p = os.path.join(d, "naver.md")
        if not os.path.exists(saved_p) or os.path.exists(os.path.join(d, "published.md")):
            continue
        made = name[:10]
        saved = read(saved_p)
        title = title_of(saved)
        best, bc = 0.0, None
        for c in cards:
            if str(c.get("date", ""))[:10] < made:
                continue
            s = max(dice(title, c.get("title", "")), dice(draft_body(saved)[:1500], c.get("text", "")[:1500]))
            if s > best:
                best, bc = s, c
        if bc is None or best < 0.5:
            if made < time.strftime("%Y-%m-%d", time.localtime(time.time() - a.days * 86400)):
                with open(os.path.join(d, "published.md"), "w", encoding="utf-8", newline="\n") as f:
                    f.write("# 발행 견주기 — 「%s」\n- 못 찾음 — 저장한 뒤 %d일 안에 내 블로그에 이 글이 보이지 않는다 (다시 보지 않는다 · %s)\n" % (title, a.days, today))
                gone += 1
            else:
                waiting += 1
            continue
        fixed, cut, added, keep, n = compare(draft_body(saved), bc.get("text", ""))
        out = ["# 발행 견주기 — 「%s」" % title,
               "- 저장한 글: %s · 발행한 글: %s (%s) · 견준 날 %s" % (saved_p, bc.get("url", ""), bc.get("date", ""), today)]
        if bare(bc.get("title", "")) != bare(title):
            out.append("- 제목 바뀜: 「%s」 → 「%s」" % (title, bc.get("title", "")))
        out.append("- 문장 %d개 가운데 그대로 %d%% · 고침 %d · 뺌 %d · 더함 %d%s" % (
            n, round(keep * 100), len(fixed), len(cut), len(added), " · 손대지 않음" if not fixed and not cut and keep >= 0.95 else ""))
        out.append("- 더함에는 발행 화면에서 붙인 인사 · 연락처 꼬리가 섞일 수 있다 — 기준으로 올리기 전에 거른다")
        if fixed:
            out += ["", "## 고침 (앞 → 뒤)"] + ["- 앞: %s\n  뒤: %s" % (x, y) for x, y in fixed[: a.max]]
        if cut:
            out += ["", "## 뺌"] + ["- %s" % x for x in cut[: a.max]]
        if added:
            out += ["", "## 더함"] + ["- %s" % y for y in added[: a.max]]
        with open(os.path.join(d, "published.md"), "w", encoding="utf-8", newline="\n") as f:
            f.write("\n".join(out) + "\n")
        found += 1
        lines.append("- %s → 고침 %d · 뺌 %d · 더함 %d%s" % (name, len(fixed), len(cut), len(added), " · 제목 바뀜" if len(out) > 2 and out[2].startswith("- 제목") else ""))
    if not cards:
        lines.insert(0, "주의: 내 블로그 글 카드가 없다 → mine-sync --id <블로그 아이디> 를 먼저")
    lines.append("%s 발행 찾음 %d편 · 아직 발행 안 됨 %d편 · %d일 지나 그만 봄 %d편" % ("PUBLISHED" if found else "NONE", found, waiting, a.days, gone))
    print("\n".join(lines))
    return 0


def cmd_find(a):
    home = home_dir(a)
    srcs = [s.strip() for s in (a.src or ",".join(SRC_ALL)).split(",") if s.strip()]
    bad = [s for s in srcs if s not in SRC_ALL]
    if bad:
        print("모르는 출처: %s (쓸 수 있는 것: %s)" % (", ".join(bad), ", ".join(SRC_ALL)))
        return 2
    items = gather(home, srcs, a.worklog)
    hits = find(items, a.query, a.top)
    n = Counter(it["src"] for it in items)
    lines = ["찾은 말: %s" % a.query,
             "찾아본 곳: " + " · ".join("%s %d" % (s, n.get(s, 0)) for s in srcs) + " (조각 수)"]
    if not hits:
        lines.append("판정: 없음 — 어디에도 닿는 조각이 없다")
    for i, h in enumerate(hits, 1):
        where = h["file"] + ("" if h["src"] == "블로그" else ":%s" % h["line"])
        head = "%d. [%s] %s · %s · 점수 %.2f · 겹친 말 %d%%" % (i, h["src"], where, h["date"], h["score"], h["cover"] * 100)
        if h.get("title"):
            head += " · 「%s」" % h["title"]
        lines += [head, "   " + h["text"].replace("\n", " ")[:300]]
    if hits:
        lines.append("판정: 조각 %d개 — 쓰기 전에 출처를 열어 맞는지 본다 (겹친 말이 50%% 아래면 닿기만 한 조각일 수 있다)" % len(hits))
    out = "\n".join(lines)
    if a.out:
        with open(a.out, "w", encoding="utf-8") as f:
            f.write(out + "\n")
    print(out)
    return 0


def cmd_similar(a):
    home = home_dir(a)
    if not os.path.exists(a.file):
        print("파일 없음: %s" % a.file)
        return 2
    title, rows = similar(home, a.file, a.top, a.skip, old_months=a.old_months)
    nmine = len(load_cards(home))
    lines = ["이번 글: 「%s」" % title, "견준 글: 내 블로그 %d편 · 지난 글 폴더 out/" % nmine]
    if nmine == 0:
        lines.append("주의: 내 블로그 글을 아직 받지 않았다 → mine-sync --id <블로그 아이디> 를 먼저 (막히면 mine-js → Aside repl → mine-add)")
    for i, r in enumerate(rows, 1):
        tag = "" if r.get("open", True) else " · 비공개"
        lines.append("%d. %s — [%s] 「%s」 %s (%d개월 전)%s · 글 닮음 %.2f · 제목 닮음 %.2f" % (i, r["verdict"], r["kind"], r["title"], r["date"], r.get("months", 0), tag, r["body"], r["titlesim"]))
        lines.append("   " + r["where"])
    worst = rows[0]["verdict"] if rows else "낮음"
    lines.append("판정: %s" % {"높음": "높음 — 거의 같은 글이 있다 → 사용자에게 어떻게 할지 묻는다",
                               "비슷": "비슷 — 같은 주제 글이 있다 → 사용자에게 알리고 다른 점을 보여 준다",
                               "오래됨": "오래됨 — 닮은 글이 있지만 %d개월이 지나 다시 올려도 된다 → 묻지 않고 한 줄 알림" % a.old_months,
                               "낮음": "낮음 — 겹치는 글이 없다"}[worst])
    out = "\n".join(lines)
    if a.out:
        with open(a.out, "w", encoding="utf-8") as f:
            f.write(out + "\n")
    print(out)
    return 1 if worst == "높음" else 0


def cmd_stat(a):
    home = home_dir(a)
    items = gather(home, SRC_ALL, a.worklog)
    n = Counter(it["src"] for it in items)
    print("조각: " + " · ".join("%s %d" % (s, n.get(s, 0)) for s in SRC_ALL))
    idx = read_index(home)
    print("내 블로그 글: %d편 (%s · 마지막으로 받은 때 %s)" % (len(load_cards(home)), mine_dir(home), idx.get("synced") or "없음"))
    return 0


def main():
    _ensure_utf8_stdout()
    ap = argparse.ArgumentParser(description="흩어진 내 자료 찾기 · 지난 글과 닮음 재기")
    ap.add_argument("--home", default="", help="기본 ~/blog-auto-agent")
    sub = ap.add_subparsers(dest="cmd", required=True)
    f = sub.add_parser("find")
    f.add_argument("query")
    f.add_argument("--top", type=int, default=8)
    f.add_argument("--src", default="재료,조사,지난글,블로그,작업")
    f.add_argument("--worklog", default="")
    f.add_argument("--out", default="")
    s = sub.add_parser("similar")
    s.add_argument("file")
    s.add_argument("--top", type=int, default=3)
    s.add_argument("--skip", default="")
    s.add_argument("--old-months", type=int, default=12, help="이보다 오래된 글은 닮아도 「오래됨」 (다시 올려도 된다) · 0 이면 끈다")
    s.add_argument("--out", default="")
    y = sub.add_parser("mine-sync")
    y.add_argument("--id", required=True)
    y.add_argument("--max", type=int, default=200)
    y.add_argument("--wait", type=float, default=0.3)
    y.add_argument("--fresh-hours", type=float, default=6, help="이 시간 안에 받았으면 네이버에 묻지 않는다")
    y.add_argument("--force", action="store_true")
    j = sub.add_parser("mine-js")
    j.add_argument("--id", required=True)
    j.add_argument("--name", required=True)
    j.add_argument("--out", required=True)
    m = sub.add_parser("mine-add")
    m.add_argument("file")
    st = sub.add_parser("stat")
    st.add_argument("--worklog", default="")
    bc = sub.add_parser("bench-cands")
    bc.add_argument("--ids", required=True, help="블로그 아이디 · 주소 (쉼표)")
    bc.add_argument("--posts", type=int, default=12)
    bc.add_argument("--wait", type=float, default=0.3)
    bc.add_argument("--out", required=True)
    pb = sub.add_parser("published")
    pb.add_argument("--days", type=int, default=30, help="저장한 뒤 이 날 수가 지나도 발행이 안 보이면 그만 본다")
    pb.add_argument("--max", type=int, default=25, help="갈래마다 적을 문장 수")
    for p in (f, s, y, j, m, st, bc, pb):
        p.add_argument("--home", default=argparse.SUPPRESS)
    a = ap.parse_args()
    return {"find": cmd_find, "similar": cmd_similar, "mine-sync": cmd_mine_sync, "mine-js": cmd_mine_js, "mine-add": cmd_mine_add, "stat": cmd_stat,
            "bench-cands": cmd_bench_cands, "published": cmd_published}[a.cmd](a)


if __name__ == "__main__":
    sys.exit(main())
