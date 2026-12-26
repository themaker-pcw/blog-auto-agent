"""blog-auto-agent 글 검사기 — 읽기만 한다. 글을 고치지 않는다 (판단기준대로 — 코드는 자리만 짚고 다시 쓰기는 LLM).

쓰는 법
  python check_text.py scan <글.md> [--mine <principles-mine.md>] [--out <결과.txt>]
      원칙(principles/ai-tells-ko.md) 1·2·3등급에서 글자로 찾을 수 있는 자리를 줄 번호와 함께 모은다.
      --mine 을 주면 그 파일의 「- 금지어: 말, 말」 줄에 적힌 말(사용자가 더한 원칙)도 1등급으로 짚는다.
  python check_text.py swap <앞 고.md> <뒤 고.md> [--out <결과.txt>]
      낱말만 바꿔 끼웠는지 본다. 뒤 고에서 새로 생긴 문장마다 앞 고에서 가장 닮은 문장을 찾아
      글자로 70% 넘게 같으면 FAIL — 뜻도 짜임도 그대로이고 말 몇 개만 바뀐 문장 → 문장째 다시 쓴다.
  python check_text.py diff <앞 글.md> <뒤 글.md> [--out <결과.txt>]
      불변식 대조 — 뒤 글에만 있는 숫자 · 인용 · 영어 낱말은 막는다(FAIL).
      그림 · 사진 줄(「[사진: 파일 — 캡션]」)은 고정 구역 — 사라지거나 바뀌면 막고(FAIL), 새로 생긴 줄은 알리기만 한다.
      그 줄의 파일 이름에 든 숫자 · 영어는 세지 않는다(캡션은 본문처럼 센다).
      사라진 숫자 · 인용 · 부정 표현은 막지 않고 개수로 알린다(뺀 문장일 수 있다).
      바뀐 줄 비율로 「줄 고치기」인지 「다시 쓰기」인지 보인다.

  python check_text.py guard <글.md> --facts <intent.md> [--src <원본.md> ...] [--out <결과.txt>]
      사람 대신 코드가 먼저 막는 세 가지 (새 눈 점검 앞에서 초안이 스스로 돌린다):
      ① intent.md(근거) · 같은 폴더 instruction.md 에 없는 숫자  ② 원본(--src)과 영어 6낱말 이상 그대로 겹치는 구절
      ③ 그 파일들의 「- 금지어:」 줄에 적힌 말이 글에 나옴.
      하나라도 있으면 FAIL.

  python check_text.py length <앞 고.md> <뒤 고.md> [--target <목표 글자>] [--out <결과.txt>]
      「2고 = 1고 − 10%」를 잰다. 두 글을 문단으로 나눠 바뀐 덩어리(고친 문단)만 견준다 — 짚지 않은 문단은 셈 밖.
      바뀐 덩어리 글자 합이 앞 고의 90% 를 넘으면 FAIL. 늘어난 덩어리는 줄 번호와 함께 보인다.
      --target 을 주고 앞 고가 목표보다 짧으면 줄이기를 건너뛴다(PASS — 짧은 글을 더 줄이지 않는다).
      글자 = 공백 뺀 글자 · 그림 · 사진 줄 · 주석 · 표는 세지 않는다.

  python check_text.py count <글.md> [--target <목표 글자>] [--out <결과.txt>]
      글 분량을 센다(공백 뺀 글자 · 그림 줄 · 표 · 「태그:」 줄 빼고). 목표의 70% 아래면 「짧음」(종료 코드 1) → 늘리기 메뉴.

결과는 UTF-8 파일로도 쓴다(--out). 콘솔 한글이 깨질 수 있어서다.
"""
import re
import sys
from collections import Counter

# 원칙 파일의 ❌ 낱말 가운데 글자로 찾을 수 있는 것만. (등급, 번호, 이름, 정규식)
PATTERNS = [
    (1, "1-2", "여는 관습", r"(알아보겠습니다|살펴보겠습니다|이야기해 보려 합니다|설명드리겠습니다|란 무엇일까요)"),
    (1, "1-3", "닫는 관습", r"(결론적으로|종합하면|정리하자면|라는 것을 알 수 있습니다|무엇보다 중요합니다|에 대해 알아보았습니다)"),
    (1, "1-4", "대조 화법", r"(단순한 [^.。]{1,20}(이|가) 아니라|을 넘어|를 넘어|단지 [^.。]{1,20}(이|가) 아닙니다)"),
    (1, "1-5", "홍보성 형용사", r"(혁신적|강력한|완벽한|최적의|손쉽게|놀라운|획기적|압도적|차별화된)"),
    (2, "2-1", "빈 강조부사", r"(매우|정말|굉장히|너무나|참으로|무척|그야말로)"),
    (2, "2-2", "다양한 / 여러 가지", r"(다양한|여러 가지)"),
    (2, "2-3", "접속사 쌓기", r"(^|[.!?]\s*)(또한|게다가|뿐만 아니라|더 나아가|아울러)"),
    (2, "2-4", "얼버무림", r"(라고 할 수 있습니다|인 것으로 보입니다|일 수 있습니다|하는 편입니다|라고 생각됩니다|라고 할 수 있다|인 것으로 보인다)"),
    (2, "2-6", "독자 부르기", r"(여러분|하시기 바랍니다|함께 알아볼까요|해 보시는 건 어떨까요)"),
    (2, "2-7", "다음 문장 예고", r"(살펴보자|자세히 설명하겠다|아래에서 [^.。]{0,10}(보자|보겠다|설명))"),
    (2, "2-8", "아니라 맺음", r"\S+ 아니라 [^.。?!]{1,30}다[.。]"),
    (3, "3-1", "번역투", r"(에 있어서|을 통해서?|를 통해서?|을 가지고 있다|를 가지고 있다|중 하나입니다|에 다름 아니다|아무리 강조해도 지나치지 않)"),
    (3, "3-2", "명사로 굳힌 격식체", r"(을 진행하였|를 진행하였|을 실시하였|를 실시하였|이 이루어졌|가 이루어졌)"),
    (3, "3-3", "AI 가 즐겨 쓰는 말", r"(의 세계|여정|발맞춰|핵심은 바로|게임 체인저|패러다임)"),
    (3, "3-4", "묻고 바로 답하기", r"(그렇다면 [^?]{1,30}\?\s*바로)"),
    (3, "3-4", "묻고 바로 답하기", r"[^.?!\s][^.?!]{1,40}\?\s+[^.?!]{1,20}[.!]"),
]
SKIP = re.compile(r"^\s*(\[그림:|\[사진:|<!--|\|)")  # 고정 구역: 그림 · 사진 줄 · 주석 · 표
FIG = re.compile(r"^\s*\[(그림|사진):")  # 그림 · 사진 줄 — 파일 이름의 숫자 · 영어는 사실 검사에서 뺀다
LIST = re.compile(r"^\s*(#|>|[-*+]\s|\d+[.)]\s)")  # 제목 · 인용 · 목록 줄 — 조각 문장 검사에서 뺀다
FULL = "다요까죠네지라자나"  # 문장을 끝맺는 말끝 — 이것으로 끝나지 않고 마침표로 끊으면 조각 문장으로 본다


def fragments(line):
    """마침표로 끊었지만 말끝이 없는 문장(명사로 끊은 조각) 목록."""
    out = []
    for s in re.split(r"(?<=[.!?。])\s+", line.strip()):
        s = s.strip()
        if not s.endswith(".") or not re.search(r"[가-힣]", s):
            continue
        core = re.sub(r"[.\"'」』)\]\s]+$", "", s)
        if len(core) < 2 or not re.match(r"[가-힣]", core[-1]) or core[-1] in FULL:
            continue
        # 「~인가. · ~는가. · 아닌가.」 는 묻는 말끝이다 — 앞 글자 받침이 ㄴ 인 「가」
        if core[-1] == "가" and re.match(r"[가-힣]", core[-2]) and (ord(core[-2]) - 0xAC00) % 28 == 4:
            continue
        out.append(s)
    return out


def caption(line):
    """그림 · 사진 줄에서 캡션만 — 「[사진: 파일 — 캡션]」 의 — 뒤. 없으면 빈 글."""
    m = re.search(r"[—|]\s*(.+?)\]?\s*$", line)
    return m.group(1) if m else ""


HL = re.compile(r"==([^=\n]+)==")  # 형광 표시 ==…== 는 꾸밈이다 → 검사에서는 지우고 본다


def read(path):
    with open(path, encoding="utf-8") as f:
        return HL.sub(r"\1", f.read())


def ending(sentence):
    s = re.sub(r"[\"'」』)\]\s]+$", "", sentence.strip())
    return s[-2:] if len(s) >= 2 else s


def scan(text):
    lines = text.splitlines()
    hits = []
    for i, line in enumerate(lines, 1):
        if not line.strip() or SKIP.match(line):
            continue
        for grade, code, name, rx in PATTERNS:
            for m in re.finditer(rx, line):
                hits.append((grade, code, name, i, m.group(0).strip()))
        if not LIST.match(line):
            fr = fragments(line)
            if len(fr) >= 2:
                hits.append((2, "2-9", "조각 문장 몰림", i, " / ".join(fr[:3])))
    # 1-1 종결어미 한 가지뿐 · 3-5 고른 리듬 — 글 전체로 본다
    body = "\n".join(l for l in lines if l.strip() and not SKIP.match(l) and not l.lstrip().startswith("#"))
    sents = [s for s in re.split(r"(?<=[.!?。])\s+", body) if len(s.strip()) > 4]
    ends = Counter(ending(s) for s in sents)
    doc = []
    if sents:
        top, n = ends.most_common(1)[0]
        share = n / len(sents)
        if len(sents) >= 8 and share >= 0.7:
            doc.append((1, "1-1", "종결어미가 한 가지뿐", "「%s」로 끝나는 문장 %d/%d (%.0f%%)" % (top, n, len(sents), share * 100)))
    paras = [p for p in re.split(r"\n\s*\n", body) if p.strip()]
    counts = [len([s for s in re.split(r"(?<=[.!?。])\s+", p) if s.strip()]) for p in paras]
    if len(counts) >= 6 and max(counts) - min(counts) <= 1:
        doc.append((3, "3-5", "고른 리듬", "문단 %d개가 모두 %d~%d문장" % (len(counts), min(counts), max(counts))))
    return hits, doc


def grab(text):
    # 그림 · 사진 줄은 따로 센다 — 파일 이름의 숫자 · 영어가 새 사실로 잡히지 않게 (캡션은 본문처럼 본다)
    t = "\n".join(caption(l) if FIG.match(l) else l for l in text.splitlines())
    return {
        "숫자": Counter(re.findall(r"\d+(?:[.,]\d+)?", t)),
        "인용": Counter(re.findall(r"[「『\"“]([^」』\"”]{2,80})[」』\"”]", t)),
        "영어": Counter(re.findall(r"[A-Za-z][A-Za-z'\-]*", t)),
        "그림": Counter(l.strip() for l in text.splitlines() if FIG.match(l)),
        "부정": Counter(re.findall(r"(않|없|못|아니|안 )", t)),
    }


def diff(a, b):
    ga, gb = grab(a), grab(b)
    block, info = [], []
    for k in ("숫자", "인용", "영어"):
        new = gb[k] - ga[k]
        if new:
            block.append("뒤 글에만 있는 %s: %s" % (k, dict(new)))
    # 불변식 2 — 그림 · 사진 줄은 고정 구역: 사라지면 막고, 새로 생긴 줄은 알리기만 한다(사용자가 고른 그림 자리)
    lost = ga["그림"] - gb["그림"]
    if lost:
        block.append("사라졌거나 바뀐 그림 · 사진 줄 (고정 구역): %s" % list(lost))
    added = gb["그림"] - ga["그림"]
    if added:
        info.append("새로 생긴 그림 · 사진 줄 %d개 (사용자가 고른 그림 자리인지 본다): %s" % (sum(added.values()), list(added)))
    for k in ("숫자", "인용", "부정"):
        gone = ga[k] - gb[k]
        if gone:
            info.append("사라진 %s %d개: %s" % (k, sum(gone.values()), dict(gone)))
    la, lb = [l for l in a.splitlines() if l.strip()], [l for l in b.splitlines() if l.strip()]
    sa, sb = set(la), set(lb)
    kept = len([l for l in lb if l in sa])
    changed = len(lb) - kept
    ratio = changed / max(len(lb), 1)
    # 줄 수가 그대로이고 바뀐 줄마다 낱말 몇 개만 다르면 「줄 고치기」로 본다
    small = 0
    for x, y in zip(la, lb):
        if x != y:
            wx, wy = set(x.split()), set(y.split())
            if len(wx ^ wy) <= 4:
                small += 1
    mode = "줄 고치기(낱말 바꾸기 위주)" if changed and small / max(changed, 1) >= 0.6 and len(la) == len(lb) else "다시 쓰기(문장 · 문단을 새로 짬)" if changed else "바뀐 것 없음"
    info.append("빈 줄 뺀 줄 수 %d → %d · 바뀐 줄 %d (%.0f%%) · 낱말 몇 개만 바뀐 줄 %d · 판정: %s" % (len(la), len(lb), changed, ratio * 100, small, mode))
    return block, info


def words(text):
    return re.findall(r"[A-Za-z][A-Za-z'\-]*", text.lower())


def banned(text):
    """「- 금지어: 말, 말 · 말」 줄에 적힌 말들."""
    ban = []
    for line in text.splitlines():
        m = re.match(r"\s*-\s*금지어\s*:\s*(.+)", line)
        if m:
            ban += [x.strip().strip("「」\"'") for x in re.split(r"[,·]", m.group(1)) if x.strip()]
    return [b for b in ban if b]


def scan_mine(text, mine):
    """사용자가 더한 금지어(principles-mine.md)가 나온 자리 — 1등급으로 본다."""
    hits = []
    ban = banned(mine)
    for i, line in enumerate(text.splitlines(), 1):
        if not line.strip() or SKIP.match(line):
            continue
        for b in ban:
            if b.lower() in line.lower():
                hits.append((1, "내", "내가 더한 금지어", i, b))
    return hits, len(ban)


def sentences(text):
    """(줄 번호, 문장) 목록 — 고정 구역 줄 · 제목 줄은 뺀다."""
    out = []
    for i, line in enumerate(text.splitlines(), 1):
        if not line.strip() or SKIP.match(line) or line.lstrip().startswith("#"):
            continue
        for s in re.split(r"(?<=[.!?。])\s+", line.strip()):
            if s.strip():
                out.append((i, s.strip()))
    return out


def swap(a, b, limit=0.7, short=8):
    import difflib
    sa = [s for _, s in sentences(a)]
    keep = set(sa)
    flat = [re.sub(r"\s+", "", s) for s in sa]
    block, info = [], []
    new = [(i, s) for i, s in sentences(b) if s not in keep]
    checked = 0
    for i, s in new:
        t = re.sub(r"\s+", "", s)
        if len(t) < short:
            continue
        checked += 1
        best, who = 0.0, ""
        for x, fx in zip(sa, flat):
            r = difflib.SequenceMatcher(None, fx, t, autojunk=False).ratio()
            if r > best:
                best, who = r, x
        if best > limit:
            block.append("%d줄 · 앞 문장과 %.0f%% 같음 — 낱말만 바꿈\n    앞: %s\n    뒤: %s" % (i, best * 100, who, s))
    info.append("앞 고 문장 %d · 뒤 고에서 새로 생긴 문장 %d · 견준 문장 %d (%d자 미만은 셈 밖) · 기준 %.0f%% 초과면 FAIL"
                % (len(sa), len(new), checked, short, limit * 100))
    return block, info


def guard(text, facts, sources, n=6):
    block, info = [], []
    body = [(i, l) for i, l in enumerate(text.splitlines(), 1) if l.strip() and not l.lstrip().startswith("<!--")]
    known = set(re.findall(r"\d+(?:[.,]\d+)?", facts))
    for i, l in body:
        for num in re.findall(r"\d+(?:[.,]\d+)?", caption(l) if FIG.match(l) else l):
            if num not in known:
                block.append("%d줄 · 근거에 없는 숫자 「%s」" % (i, num))
    grams = set()
    for src in sources:
        w = words(src)
        grams.update(tuple(w[k:k + n]) for k in range(len(w) - n + 1))
    fw = words(facts)  # 근거 · 이번 지시에 적힌 구절은 허용
    grams -= set(tuple(fw[k:k + n]) for k in range(len(fw) - n + 1))
    if grams:
        for i, l in body:
            w = words(l)
            hit = [" ".join(w[k:k + n]) for k in range(len(w) - n + 1) if tuple(w[k:k + n]) in grams]
            if hit:
                block.append("%d줄 · 원본과 영어 %d낱말 이상 그대로 「%s」" % (i, n, hit[0]))
    ban = banned(facts)
    for i, l in body:
        for b in ban:
            if b.lower() in l.lower():
                block.append("%d줄 · 금지어 「%s」" % (i, b))
    info.append("숫자 기준 %d개 · 원본 %d개 · 금지어 %d개" % (len(known), len(sources), len(ban)))
    return block, info


def paras(text):
    """(시작 줄 번호, 문단 글) 목록 — 빈 줄로 나눈다. 고정 구역 줄은 뺀다."""
    out, buf, start = [], [], 0
    for i, line in enumerate(text.splitlines() + [""], 1):
        if line.strip() and not SKIP.match(line):
            if not buf:
                start = i
            buf.append(line.strip())
        elif not line.strip() and buf:
            out.append((start, "\n".join(buf)))
            buf = []
    return out


def size(s):
    return len(re.sub(r"\s+", "", s))


def count(text, target=0):
    """글 분량 — 공백 뺀 글자 (그림 · 사진 줄 · 주석 · 표 · 「태그:」 줄 빼고). 목표가 있으면 70% 아래를 「짧음」으로."""
    body = "\n".join(re.sub(r"^\s*[#>]+\s*", "", l) for l in text.splitlines() if not re.match(r"^\s*태그\s*[:：]", l))
    n = sum(size(p) for _, p in paras(body))
    info = ["글자 %d (공백 뺌 · 그림 줄 · 표 · 태그 빼고)" % n]
    if not target:
        return n, [], info + ["목표 없음"]
    pct = n * 100 / target
    info.append("목표 %d자 · %.0f%%" % (target, pct))
    block = ["짧음 — 목표의 70%% 아래 (%d / %d자) → 늘리기 메뉴" % (n, target)] if pct < 70 else []
    return n, block, info


def length(a, b, goal=0.9, target=0):
    import difflib
    pa, pb = paras(a), paras(b)
    ta, tb = [p for _, p in pa], [p for _, p in pb]
    block, info = [], []
    if target and sum(size(p) for p in ta) < target:
        info.append("앞 고가 목표 %d자보다 짧다 → 「2고 = 1고 − 10%%」 건너뜀 (줄이지 않는다)" % target)
        info.append("글 전체 %d → %d자" % (sum(size(p) for p in ta), sum(size(p) for p in tb)))
        return block, info
    ca = cb = 0
    grown = []
    for op, i1, i2, j1, j2 in difflib.SequenceMatcher(None, ta, tb, autojunk=False).get_opcodes():
        if op == "equal":
            continue
        sa = sum(size(p) for p in ta[i1:i2])
        sb = sum(size(p) for p in tb[j1:j2])
        ca += sa
        cb += sb
        if sb > sa:
            where = "%d줄" % pb[j1][0] if j1 < j2 else "?"
            grown.append("뒤 고 %s · 덩어리 %d → %d자 (+%d)" % (where, sa, sb, sb - sa))
    all_a, all_b = sum(size(p) for p in ta), sum(size(p) for p in tb)
    info.append("글 전체 %d → %d자 (%.0f%%)" % (all_a, all_b, all_b * 100 / max(all_a, 1)))
    if not ca and not cb:
        info.append("바뀐 문단 없음")
        return block, info
    ratio = cb / max(ca, 1)
    info.append("바뀐 덩어리 %d → %d자 (%.0f%%) · 목표 %.0f%% 이하" % (ca, cb, ratio * 100, goal * 100))
    if ratio > goal:
        block.append("2고 = 1고 − 10%% 못 채움 — 바뀐 덩어리가 %.0f%%" % (ratio * 100))
        block += grown
    elif grown:
        info += ["(합은 줄었지만 늘어난 덩어리) " + g for g in grown]
    return block, info


def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    args = sys.argv[1:]
    out = None
    if "--out" in args:
        i = args.index("--out")
        out = args[i + 1]
        args = args[:i] + args[i + 2:]
    facts, srcs, mine = None, [], None
    if "--mine" in args:
        i = args.index("--mine")
        mine = args[i + 1]
        args = args[:i] + args[i + 2:]
    while "--facts" in args:
        i = args.index("--facts")
        facts = args[i + 1]
        args = args[:i] + args[i + 2:]
    while "--src" in args:
        i = args.index("--src")
        srcs.append(args[i + 1])
        args = args[:i] + args[i + 2:]
    target = 0
    if "--target" in args:
        i = args.index("--target")
        try:
            target = int(re.sub(r"[^\d]", "", args[i + 1]) or 0)
        except (IndexError, ValueError):
            target = 0
        args = args[:i] + args[i + 2:]
    if len(args) < 2 or args[0] not in ("scan", "diff", "guard", "length", "swap", "count") or (args[0] == "guard" and not facts) \
            or (args[0] in ("diff", "length", "swap") and len(args) < 3):
        print(__doc__)
        sys.exit(2)
    rows = []
    status = 0
    if args[0] == "scan":
        import os
        text = read(args[1])
        hits, doc = scan(text)
        if mine:
            if os.path.exists(os.path.expanduser(mine)):
                mh, nb = scan_mine(text, read(os.path.expanduser(mine)))
                hits += mh
                rows.append("내 원칙 · 금지어 %d개를 함께 봄" % nb)
            else:
                rows.append("내 원칙 파일 없음 (%s) — 실려 온 원칙만 봄" % mine)
        g1 = [h for h in hits if h[0] == 1] + [d for d in doc if d[0] == 1]
        for grade, code, name, ln, word in sorted(hits, key=lambda h: (h[3], h[1])):
            rows.append("%d줄 · %d등급 %s %s · 「%s」" % (ln, grade, code, name, word))
        for grade, code, name, note in doc:
            rows.append("글 전체 · %d등급 %s %s · %s" % (grade, code, name, note))
        per = Counter(h[1] for h in hits)
        rows.append("집계: 1등급 %d · 2등급 %d · 3등급 %d · 많이 걸린 것 %s" % (
            len(g1), len([h for h in hits if h[0] == 2]), len([h for h in hits if h[0] == 3]), dict(per.most_common(5))))
        rows.append("판정: %s" % ("1등급 남음" if g1 else "1등급 0"))
        status = 1 if g1 else 0
    elif args[0] == "guard":
        import os
        ftext = read(facts)
        crit = os.path.join(os.path.dirname(os.path.abspath(facts)), "instruction.md")
        if os.path.exists(crit):
            ftext += "\n" + read(crit)
        block, info = guard(read(args[1]), ftext, [read(x) for x in srcs])
        rows += block + info
        rows.append("판정: %s" % ("FAIL — 고치고 다시 돌린다" if block else "PASS"))
        status = 1 if block else 0
    elif args[0] == "swap":
        block, info = swap(read(args[1]), read(args[2]))
        rows += block + info
        rows.append("판정: %s" % ("FAIL — 그 문장을 뜻 한 줄부터 다시 써서 새 문장으로" if block else "PASS"))
        status = 1 if block else 0
    elif args[0] == "count":
        _, block, info = count(read(args[1]), target)
        rows += block + info
        rows.append("판정: %s" % ("짧음" if block else "PASS"))
        status = 1 if block else 0
    elif args[0] == "length":
        block, info = length(read(args[1]), read(args[2]), target=target)
        rows += block + info
        rows.append("판정: %s" % ("FAIL — 고친 문단을 더 덜어 내거나 원문으로 되돌린다" if block else "PASS"))
        status = 1 if block else 0
    else:
        block, info = diff(read(args[1]), read(args[2]))
        rows += block + info
        rows.append("판정: %s" % ("FAIL — 새 사실이 생겼거나 그림 · 사진 줄이 바뀌었다" if block else "PASS"))
        status = 1 if block else 0
    text = "\n".join(rows) + "\n"
    if out:
        with open(out, "w", encoding="utf-8") as f:
            f.write(text)
    print(text, end="")
    sys.exit(status)


if __name__ == "__main__":
    main()
