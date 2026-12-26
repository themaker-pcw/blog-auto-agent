"""blog-auto-agent 작업 기록 찾기 — 이 PC 의 Claude Code 작업 기록에서 글감이 될 일화를 찾는다. 읽기만 한다.

기록 = ~/.claude/projects/<작업 폴더>/<세션>.jsonl (Claude Code 가 남긴 대화 기록).
사람이 고른 작업 폴더만 · 정한 기간만 본다. 찾은 조각은 사적 정보를 가린 뒤에만 파일로 낸다.
Claude 는 기록 파일을 직접 열지 않고 이 도구가 낸 파일만 읽는다.

쓰는 법
  python work_log.py folders [--days 365] [--out <결과.md>]
      작업 폴더 목록 — 폴더 위치(기록에 적힌 작업 위치) · 세션 수 · 마지막 날짜 · 최근 세션 제목 3개 · 추천(✔).
      추천 = 폴더 위치 · 세션 제목에 학원 · 교재 · 시험 · 영어 · 수업 같은 낱말이 있는 곳.
      대화 내용은 읽지 않는다(세션 제목만).
  python work_log.py search --q <낱말,낱말> --folders <폴더,폴더> [--days 180] [--max 8] [--names <가릴 이름 파일>] --out <결과.md>
      고른 폴더의 최근 기록에서 낱말이 든 대화 조각을 찾는다 — 사람이 한 말과 Claude 의 답(글)만 · 도구 결과 · 파일 내용은 보지 않는다.
      --folders = folders 목록의 위치(또는 그 끝 이름) · 쉼표로 여럿 · 「all」은 받지 않는다(폴더를 골라야 한다).
      세션마다 점수(맞은 낱말 수 · 횟수)로 줄 세워 위에서 --max 개 · 세션마다 조각 4개까지 · 조각은 400자까지.
      --names = 가릴 이름을 한 줄에 하나씩 적은 파일(학생 · 학부모 이름) → 「김OO」 꼴로 바꾼다.
  둘 다 끝 줄에 한 줄 요약(OK … / NONE …)을 찍는다. 결과는 UTF-8 파일(--out)로 읽는다 — 콘솔 한글은 깨질 수 있다.

가리는 것 (조각마다 · 파일에 쓰기 전에)
  이메일 · 전화번호 · 주민번호 · 계좌 꼴 숫자 · 키 · 토큰 · 비밀번호 값 · 긴 무작위 글자 · 주소의 ?뒤 값 · 홈 폴더 이름
  이름 → --names 파일의 이름 · 「OOO 학생 / 어머니 / 어머님 / 학부모 / 군 / 양」 앞의 세 글자 이름 → 첫 글자 + OO
  가린 개수를 결과 맨 위에 적는다. 가리고도 사람 이름 · 점수 같은 것이 보이면 글에 쓰지 않는다(쓰는 쪽의 몫).
"""
import argparse
import datetime as dt
import glob
import json
import os
import re
import sys

ROOT = os.path.join(os.path.expanduser('~'), '.claude', 'projects')
HOME = os.path.expanduser('~')
HINT = re.compile(r'학원|교재|시험|영어|문법|워크북|단어|어휘|수업|학생|기출|모의고사|내신|독해|지문|교과서|수능|exam|english|workbook|voca|grammar|lesson|textbook|school|academy|reading', re.I)
TAGS = re.compile(r'<(system-reminder|command-[a-z-]+|local-command-[a-z-]+|pasted_content[^>]*|ide_[a-z_]+|user-prompt-submit-hook)[^>]*>.*?</\1[^>]*>', re.S)
SLUG = re.compile(r'^[A-Za-z0-9]{1,14}(?:[-_][A-Za-z0-9]{1,14})+$')   # 이름-이름-날짜 꼴 폴더 이름 · 세션 번호는 비밀값이 아니다
SKIP_CWD = re.compile(r'[\\/](?:Temp|tmp)[\\/]|scratchpad', re.I)    # 임시 폴더의 시험 세션은 목록에서 뺀다
ENDINGS = set('면고서는을를가도만게지니다요의에로와과던할될께며자')   # 「나오면 학생」처럼 말끝이면 이름이 아니다
SURNAMES = set('김이박최정강조윤장임한오서신권황안송류유홍전고문양손배백허남심노하곽성차주우구민진나지엄채원천방공현함변염여추도소석선설마길연위표명기반왕금옥육인맹제모탁국어은편용예봉경')


def ensure_utf8_stdout():
    try:
        sys.stdout.reconfigure(encoding='utf-8', errors='replace')
    except Exception:
        pass


# ─── 가리기 ───
class Masker:
    def __init__(self, names=()):
        self.count = {}
        self.names = sorted({n.strip() for n in names if len(n.strip()) >= 2}, key=len, reverse=True)

    def _sub(self, label, pattern, repl, text, flags=0):
        def f(m):
            self.count[label] = self.count.get(label, 0) + 1
            return repl(m) if callable(repl) else m.expand(repl)
        return re.sub(pattern, f, text, flags=flags)

    def __call__(self, t):
        if not t:
            return t
        home = re.escape(HOME)
        t = re.sub(home, '~', t, flags=re.I)
        t = re.sub(r'([A-Za-z]:[\\/]+Users[\\/]+)[^\\/\s"\']+', r'~', t, flags=re.I)
        t = re.sub(r'/[a-z]/Users/[^/\s"\']+', '~', t, flags=re.I)
        t = self._sub('키', r'-----BEGIN [A-Z ]+-----.*?-----END [A-Z ]+-----', '[가린 키]', t, re.S)
        t = self._sub('키', r'\beyJ[A-Za-z0-9_\-]{8,}\.[A-Za-z0-9_\-]{8,}\.[A-Za-z0-9_\-]{4,}', '[가린 토큰]', t)
        t = self._sub('키', r'\b(?:sk|pk|rk|ghp|gho|ghs|github_pat|xox[abpr]|AKIA|AIza|ya29)[-_A-Za-z0-9]{10,}', '[가린 키]', t)
        t = self._sub('키', r'(?i)\b(bearer)\s+[A-Za-z0-9._\-+/=]{8,}', r'\1 [가림]', t)
        t = self._sub('키', r'(?i)((?:api[_-]?key|token|secret|password|passwd|pwd|비밀번호|비번|암호|인증키)["\']?\s*[:=：]\s*)["\']?[^\s"\',;]{4,}', lambda m: m.group(1) + '[가림]', t)
        t = self._sub('주소값', r'(https?://[^\s?#"\'<>]+)\?[^\s"\'<>)]*', r'\1', t)
        t = self._sub('긴 값', r'(?<![A-Za-z0-9/])[A-Za-z0-9_\-+/=]{32,}', lambda m: m.group(0) if SLUG.match(m.group(0)) else '[긴 값]', t)   # 숫자 꼴보다 먼저 — 긴 값 속 숫자를 전화로 읽지 않게
        t = self._sub('이메일', r'[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}', '[이메일]', t)
        t = self._sub('주민번호', r'\b\d{6}\s?-\s?[1-4]\d{6}\b', '[주민번호]', t)
        t = self._sub('전화', r'(?<!\d)(?:\+?82[-\s]?)?0\d{1,2}[-.\s]?\d{3,4}[-.\s]?\d{4}(?!\d)', '[전화]', t)
        t = self._sub('번호', r'(?<![\d.])\d{2,6}-\d{2,6}-\d{2,8}(?![\d.])', '[번호]', t)
        for n in self.names:
            t = self._sub('이름', re.escape(n), n[0] + 'O' * (len(n) - 1), t)
        t = self._sub('이름', r'(?<![가-힣])([가-힣])([가-힣]{2})(?=\s?(?:학생|어머니|어머님|아버님|학부모|(?:군|양)(?![가-힣])))',
                      lambda m: (m.group(1) + 'OO') if m.group(1) in SURNAMES and m.group(2)[-1] not in ENDINGS else m.group(0), t)
        t = self._sub('이름', r'((?:이름|성명|학생명)\s*[:：]\s*)([가-힣]{2,4})', lambda m: m.group(1) + m.group(2)[0] + 'OO', t)
        return t


# ─── 기록 읽기 ───
def session_files(folder_dir, days):
    since = dt.datetime.now().timestamp() - days * 86400
    out = []
    for f in glob.glob(os.path.join(folder_dir, '*.jsonl')):   # 맨 위 세션만 — subagents/ 아래는 보지 않는다
        try:
            if os.path.getmtime(f) >= since:
                out.append(f)
        except OSError:
            pass
    return sorted(out, key=os.path.getmtime, reverse=True)


def head_info(path, lines=60):
    """세션 앞쪽에서 작업 위치(cwd) · 제목만"""
    cwd = title = None
    try:
        with open(path, encoding='utf-8', errors='replace') as h:
            for i, line in enumerate(h):
                if i >= lines and cwd:
                    break
                if '"cwd"' not in line and 'Title' not in line:
                    continue
                try:
                    d = json.loads(line)
                except Exception:
                    continue
                cwd = cwd or d.get('cwd')
                title = d.get('customTitle') or d.get('aiTitle') or title
    except OSError:
        pass
    return cwd, title


def title_of(path):
    """세션 제목은 기록 끝 쪽에 새로 쓰인다 — 마지막 64KB 에서 찾는다"""
    try:
        size = os.path.getsize(path)
        with open(path, 'rb') as h:
            h.seek(max(0, size - 65536))
            tail = h.read().decode('utf-8', errors='replace')
        for line in reversed(tail.splitlines()):
            if 'Title' in line:
                try:
                    d = json.loads(line)
                except Exception:
                    continue
                t = d.get('customTitle') or d.get('aiTitle')
                if t:
                    return t
    except OSError:
        pass
    return None


def folder_list(days):
    rows = []
    for d in sorted(glob.glob(os.path.join(ROOT, '*'))):
        if not os.path.isdir(d):
            continue
        files = session_files(d, days)
        if not files:
            continue
        cwd = None
        for f in files[:5]:
            cwd = head_info(f)[0]
            if cwd:
                break
        if cwd and SKIP_CWD.search(cwd):
            continue
        titles = [t for t in (title_of(f) for f in files[:3]) if t]
        rows.append({'id': os.path.basename(d), 'cwd': cwd or os.path.basename(d), 'n': len(files),
                     'last': dt.datetime.fromtimestamp(os.path.getmtime(files[0])).strftime('%Y-%m-%d'), 'titles': titles})
    return rows


def pick_dirs(spec):
    wants = [w.strip().replace('\\', '/').rstrip('/').lower() for w in spec.split(',') if w.strip()]
    if not wants or 'all' in wants:
        return None
    picked = []
    for d in glob.glob(os.path.join(ROOT, '*')):
        if not os.path.isdir(d):
            continue
        files = session_files(d, 3650)
        cwd = None
        for f in files[:5]:
            cwd = head_info(f)[0]
            if cwd:
                break
        names = {os.path.basename(d).lower()}
        if cwd:
            c = cwd.replace('\\', '/').rstrip('/').lower()
            names |= {c, c.split('/')[-1], c.replace(HOME.replace('\\', '/').lower(), '~')}
        if any(w in names or (len(w) > 3 and any(n.endswith('/' + w) for n in names)) for w in wants):
            picked.append((d, cwd))
    return picked


def texts(d):
    """한 줄 기록에서 사람이 한 말 · Claude 의 글만 꺼낸다 (도구 결과 · 생각 · 도구 부르기는 뺀다)"""
    if d.get('isSidechain') or d.get('isMeta'):
        return None, []
    kind = d.get('type')
    if kind not in ('user', 'assistant'):
        return None, []
    m = d.get('message') or {}
    c = m.get('content')
    parts = []
    if isinstance(c, str):
        parts = [c]
    elif isinstance(c, list):
        parts = [b.get('text', '') for b in c if isinstance(b, dict) and b.get('type') == 'text']
    out = []
    for p in parts:
        p = TAGS.sub('', p).strip()
        if p and not p.startswith('<') and not p.startswith('Caveat:') and 'This session is being continued' not in p[:80]:
            out.append(p)
    return ('사용자' if kind == 'user' else 'Claude'), out


def snippet(text, kws, width=400):
    low = text.lower()
    pos = min((low.find(k) for k in kws if k in low), default=0)
    start = max(0, pos - width // 3)
    s = text[start:start + width].replace('\n', ' ').strip()
    return ('…' if start > 0 else '') + s + ('…' if start + width < len(text) else '')


def search(dirs, kws, days, per=4):
    since = dt.datetime.now(dt.timezone.utc) - dt.timedelta(days=days)
    needles = set()
    for k in kws:
        needles.add(k)
        needles.add(json.dumps(k)[1:-1].lower())   # 기록이 \uXXXX 로 적혔을 때
    hits, seen = [], 0
    for d, cwd in dirs:
        for f in session_files(d, days):
            seen += 1
            score, words, found, title, day = 0, set(), [], None, None
            try:
                with open(f, encoding='utf-8', errors='replace') as h:
                    for line in h:
                        if 'Title' in line[:200] and ('"customTitle"' in line or '"aiTitle"' in line):
                            try:
                                dd = json.loads(line)
                                title = dd.get('customTitle') or dd.get('aiTitle') or title
                            except Exception:
                                pass
                            continue
                        if '"tool_result"' in line[:2000] and '"type":"user"' in line[:400]:
                            continue
                        low = line.lower()
                        if not any(n in low for n in needles):
                            continue
                        try:
                            dd = json.loads(line)
                        except Exception:
                            continue
                        ts = dd.get('timestamp')
                        if ts:
                            try:
                                t = dt.datetime.fromisoformat(ts.replace('Z', '+00:00'))
                                if t < since:
                                    continue
                                day = day or t.astimezone().strftime('%Y-%m-%d')
                            except ValueError:
                                pass
                        who, parts = texts(dd)
                        for p in parts:
                            pl = p.lower()
                            got = [k for k in kws if k in pl]
                            if not got or (who == 'Claude' and len(p) < 80):   # 짧은 진행 알림은 글감이 아니다
                                continue
                            words |= set(got)
                            score += (3 * sum(pl.count(k) for k in got)) if who == '사용자' else len(got)
                            if len(found) < per * 3:
                                found.append((who, snippet(p, got), len(got)))
            except OSError:
                continue
            if found:
                found.sort(key=lambda x: (x[0] != '사용자', -x[2]))
                day = day or dt.datetime.fromtimestamp(os.path.getmtime(f)).strftime('%Y-%m-%d')
                hits.append({'score': score + 5 * len(words), 'words': sorted(words), 'found': found[:per], 'title': title,
                             'day': day, 'cwd': cwd or os.path.basename(d), 'sid': os.path.basename(f)[:8]})
    hits.sort(key=lambda x: -x['score'])
    # 이어 연 세션 · 갈라 낸 세션은 같은 조각을 품는다 — 이미 낸 조각은 다시 내지 않는다
    shown, out = set(), []
    for x in hits:
        x['found'] = [f for f in x['found'] if f[1][:120] not in shown]
        if not x['found']:
            continue
        shown |= {f[1][:120] for f in x['found']}
        out.append(x)
    return out, seen


def write(path, text):
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    with open(path, 'w', encoding='utf-8') as w:
        w.write(text)


def main():
    ensure_utf8_stdout()
    ap = argparse.ArgumentParser(description='작업 기록 찾기')
    sub = ap.add_subparsers(dest='cmd', required=True)
    a = sub.add_parser('folders'); a.add_argument('--days', type=int, default=365); a.add_argument('--out')
    b = sub.add_parser('search'); b.add_argument('--q', required=True); b.add_argument('--folders', required=True)
    b.add_argument('--days', type=int, default=180); b.add_argument('--max', type=int, default=8)
    b.add_argument('--names'); b.add_argument('--out', required=True)
    args = ap.parse_args()
    mask = Masker()

    if args.cmd == 'folders':
        rows = folder_list(args.days)
        lines = [f'# 작업 폴더 — 최근 {args.days}일 기록이 있는 곳 {len(rows)}개', '',
                 '| 추천 | 폴더 위치 | 세션 | 마지막 | 최근 세션 제목 |', '|---|---|---|---|---|']
        for r in sorted(rows, key=lambda r: (not HINT.search(r['cwd'] + ' '.join(r['titles'])), r['last']), reverse=False):
            rec = '✔' if HINT.search(r['cwd'] + ' ' + ' '.join(r['titles'])) else ''
            cwd = mask(r['cwd']).replace('\\', '/')
            titles = ' · '.join(mask(t)[:40] for t in r['titles'])
            lines.append(f"| {rec} | {cwd} | {r['n']} | {r['last']} | {titles} |")
        text = '\n'.join(lines) + '\n'
        if args.out:
            write(args.out, text)
        print(f"OK folders={len(rows)} recommended={sum(1 for l in lines if l.startswith('| ✔'))} out={(args.out or '-').replace(os.sep, '/')}")
        return

    kws = [k.strip().lower() for k in args.q.split(',') if k.strip()]
    dirs = pick_dirs(args.folders)
    if dirs is None:
        print('NONE reason=폴더를 골라야 한다 (--folders 에 위치를 적는다 · all 은 받지 않는다)')
        sys.exit(2)
    if not dirs:
        print('NONE reason=맞는 작업 폴더가 없다 (folders 목록의 위치를 그대로 적는다)')
        sys.exit(2)
    if args.names and os.path.exists(args.names):
        with open(args.names, encoding='utf-8') as h:
            mask = Masker(h.read().splitlines())
    hits, seen = search(dirs, kws, args.days)
    top = hits[:args.max]
    body = []
    for i, x in enumerate(top, 1):
        where = mask(x['cwd']).replace('\\', '/')
        body.append(f"## {i}. {x['day']} · {where.split('/')[-1] or where} · 「{mask(x['title'] or '제목 없음')}」 · 맞은 낱말 {', '.join(x['words'])}")
        for who, s, _ in x['found']:
            body.append(f'- {who}: "{mask(s)}"')
        body.append(f"- 출처: 작업 기록 {x['day']} · {where} · 세션 {x['sid']}")
        body.append('')
    masked = ' · '.join(f'{k} {v}' for k, v in sorted(mask.count.items())) or '없음'
    head = [f"# 작업 기록 찾기 — 낱말: {', '.join(kws)} · 최근 {args.days}일 · 폴더 {len(dirs)}곳",
            f'본 세션 {seen}개 · 찾은 세션 {len(hits)}개 · 여기 {len(top)}개', f'가린 것: {masked}',
            '이 조각은 가린 뒤의 글이다. 사람 이름 · 성적처럼 보이는 것이 남아 있으면 글에 쓰지 않는다.', '']
    write(args.out, '\n'.join(head + body))
    state = 'OK' if top else 'NONE'
    print(f"{state} sessions={len(top)} found={len(hits)} seen={seen} out={args.out.replace(os.sep, '/')}")


if __name__ == '__main__':
    main()
