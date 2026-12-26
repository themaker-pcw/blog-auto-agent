# -*- coding: utf-8 -*-
"""blog-auto-agent 올리기 코드 만들기 — 네이버 블로그 글쓰기 화면(스마트에디터 ONE)에 글을 넣고 「저장」(임시저장)까지 하는
Aside repl(mcp__aside__repl) 코드를 파일로 써 준다. 태그도 발행 설정 창의 태그 칸에 넣어 함께 저장한다.
최종 발행 버튼(설정 창 안의 「✓ 발행」)은 이 코드에 없다 — 사람이 임시저장 글을 열어 「발행」 → 「✓ 발행」만 누른다.

미리보기 (올리기 전 · 아무 데도 올리지 않는다)
  0. python naver_post.py preview --md <글 폴더>/naver.md --run <글 폴더> --out <글 폴더>/preview.html [--open]
       → 네이버 글 모양 HTML 한 장 (제목 · 본문 · 그림 · 캡션 · 태그 · 글자 수) · 끝 줄 OK … · --open 이면 기본 브라우저로 연다

쓰는 법 (두 번 보낸다 · 파일 내용을 고치지 않고 그대로 Aside repl 에 보낸다)
  1. python naver_post.py where --out <글 폴더>/where.repl.js
       → 그 파일을 repl 에 보낸다 → 끝 줄 {"dir": "<Aside 세션 폴더>"} (Aside 는 자기 세션 폴더의 파일만 올릴 수 있다)
  2. python naver_post.py prep --md <글 폴더>/naver.md --run <글 폴더> --aside-dir "<1의 dir>" --blog <블로그 아이디> --out <글 폴더>/post.repl.js
       → 그림 파일을 Aside 세션 폴더로 복사하고 올리기 코드를 쓴다 → 그 파일을 repl 에 보낸다
       --blog = 블로그 주소 blog.naver.com/<아이디> 의 아이디 (voice.md 「나」 칸) · 모르면 「auto」(로그인한 내 블로그를 찾아 간다)
  3. repl 끝 줄이 결과(JSON 한 줄)다.
       {"ok":true,"saved":true,"count_before":N,"count_after":N+1,"title":…,"blocks":{…},"missing":[…],"tags":[…],"tags_in":[…],"tags_missing":[…]}
       {"ok":false,"why":"LOGIN_NEEDED"}  → 사용자에게 Aside 에서 네이버 로그인을 부탁한다
       {"ok":false,"why":"DRAFT_OPEN"}    → 에디터가 「작성 중인 글이 있습니다」를 묻는다 — 누르지 않는다 · 사용자에게 그 글을 정리해 달라고 한다
       {"ok":false,"why":"NOT_EMPTY" | "NO_EDITOR" | "SAVE_UNCLEAR" | "<오류 글>"}
       {"ok":false,"why":"TAG_LAYER_STUCK"} → 태그 창이 닫히지 않았다 · 저장하지 않았다 — 다시 보내지 말고 알린다
     tags 는 발행 설정 창의 태그 칸에 넣는다(최대 30) · 들어간 것은 tags_in, 못 넣은 것은 tags_missing.

naver.md 의 꼴 (올리기 1단계가 만든다)
  첫 「# 제목」 줄 = 제목 · 「## 소제목」 = 소제목 · 「> 글」 = 인용구 · 빈 줄 = 문단 나눔
  「[그림: img/파일.png — 캡션]」 · 「[사진: img/파일.jpg — 캡션]」 = 그 자리에 그림 (파일이 없으면 빼고 missing 에 적는다)
  「태그: 가, 나, 다」 줄 = tags (본문이 아니라 태그 칸에 넣는다) · **굵게** 같은 표시는 글자만 남긴다
끝나는 값: 0 = 코드 파일을 썼다 · 2 = 인자가 틀렸다 · 3 = naver.md 가 없다 / 제목이 없다
"""
import argparse
import json
import mimetypes
import os
import re
import shutil
import sys

IMG_RE = re.compile(r"^\[(?:그림|사진)\s*:\s*(.+?)\s*\]$")
TAG_RE = re.compile(r"^(?:태그|tags?)\s*[:：]\s*(.*)$", re.I)
MD_STRIP = re.compile(r"\*\*(.+?)\*\*|__(.+?)__|`([^`]+)`")
IMG_EXT = {".png", ".jpg", ".jpeg", ".gif", ".webp", ".bmp"}

WHERE_JS = r'''{
  console.log(JSON.stringify({ dir: fs.resolvePath('.') }));
}
'''

POST_JS = r'''{
  const BLOG = __BLOG__;
  const TITLE = __TITLE__;
  const BLOCKS = __BLOCKS__;
  const TAGS = __TAGS__;
  const MISSING = __MISSING__;

  let t = null, res = null;
  const count = async () => t.evaluate(() => {
    const b = document.querySelector('button[class*="save_count_btn"]');
    const n = b ? parseInt(b.innerText.replace(/[^0-9]/g, ''), 10) : NaN;
    return isNaN(n) ? null : n;
  });
  try {
    let blog = BLOG;
    if (!blog || blog === 'auto') {
      t = await openTab('https://blog.naver.com/MyBlog.naver');
      await sleep(4000);
      const u = t.url();
      if (/nid\.naver\.com/.test(u)) throw new Error('LOGIN_NEEDED');
      const m = u.match(/blog\.naver\.com\/([A-Za-z0-9_-]+)/);
      if (!m || m[1] === 'MyBlog.naver') throw new Error('NO_BLOG_ID');
      blog = m[1];
      await t.goto('https://blog.naver.com/' + blog + '/postwrite');
    } else {
      t = await openTab('https://blog.naver.com/' + blog + '/postwrite');
    }
    await sleep(7000);
    if (/nid\.naver\.com/.test(t.url())) throw new Error('LOGIN_NEEDED');
    const ready = await t.waitForSelector('.se-documentTitle .se-title-text', { timeout: 20000 }).then(() => true, () => false);
    if (!ready) throw new Error('NO_EDITOR');
    const pop = await t.evaluate(() => Array.from(document.querySelectorAll('.se-popup')).some(e => (e.offsetWidth || e.offsetHeight) && /작성 중인 글/.test(e.innerText)));
    if (pop) throw new Error('DRAFT_OPEN');
    const empty = await t.evaluate(() => {
      const ti = document.querySelector('.se-documentTitle .se-title-text');
      const body = Array.from(document.querySelectorAll('.se-component')).filter(c => !c.classList.contains('se-documentTitle'));
      return ti.classList.contains('se-is-empty') && body.length <= 1;
    });
    if (!empty) throw new Error('NOT_EMPTY');
    const before = await count();

    await t.click('.se-documentTitle .se-title-text');
    await t.keyboard.insertText(TITLE);
    await t.click('.se-component.se-text .se-text-paragraph');

    const done = { text: 0, heading: 0, quote: 0, image: 0 };
    const fmt = async (name) => {
      await t.click('.se-text-format-toolbar-button');
      await t.click('.se-toolbar-option-text-format-' + name + '-button');
    };
    const clickNth = async (sel, nth) => {
      const b = await t.evaluate(([sel, nth]) => {
        const els = document.querySelectorAll(sel);
        const e = els[nth < 0 ? els.length + nth : nth];
        if (!e) return null;
        e.scrollIntoView({ block: 'center' });
        const r = e.getBoundingClientRect();
        const mid = e.tagName === 'IMG' || e.classList.contains('se-caption');
        return { x: mid ? r.left + r.width / 2 : r.left + Math.max(2, Math.min(r.width - 2, 20)), y: r.top + r.height / 2 };
      }, [sel, nth]);
      if (!b) throw new Error('NO_EL ' + sel);
      await t.mouse.click(b.x, b.y);
    };
    const lastTextPara = async () => {
      await clickNth('.se-component.se-text .se-text-paragraph', -1);
      await t.keyboard.press('Control+End');
    };
    for (let i = 0; i < BLOCKS.length; i++) {
      const b = BLOCKS[i];
      if (b.k === 'text') {
        for (const line of b.lines) { await t.keyboard.insertText(line); await t.keyboard.press('Enter'); }
        if (i < BLOCKS.length - 1 && BLOCKS[i + 1].k === 'text') await t.keyboard.press('Enter');
        done.text++;
      } else if (b.k === 'quote') {
        // 에디터의 인용구 칸은 Enter 로 빠져나올 수 없다 → 따옴표를 붙인 문단으로 넣는다
        await t.keyboard.insertText('“' + b.text + '”');
        await t.keyboard.press('Enter');
        if (i < BLOCKS.length - 1 && BLOCKS[i + 1].k === 'text') await t.keyboard.press('Enter');
        done.quote++;
      } else if (b.k === 'heading') {
        await fmt('sectionTitle');
        await t.keyboard.insertText(b.text);
        await t.keyboard.press('Enter');          // 소제목 다음 줄은 에디터가 본문 칸으로 만든다
        done.heading++;
      } else if (b.k === 'image') {
        const n0 = await t.evaluate(() => document.querySelectorAll('.se-component.se-image').length);
        const [fc] = await Promise.all([t.waitForEvent('filechooser', { timeout: 10000 }), t.click('.se-image-toolbar-button')]);
        await fc.setFiles(fs.resolvePath(b.file));
        let ok = false;
        for (let w = 0; w < 30 && !ok; w++) {
          await sleep(1000);
          ok = await t.evaluate((n) => document.querySelectorAll('.se-component.se-image').length > n
            && !document.querySelector('.se-image-loading, .se-is-uploading'), n0);
        }
        if (!ok) { MISSING.push(b.file + ' (올리다 멈춤)'); await lastTextPara(); continue; }
        if (b.caption) {
          // 캡션 칸은 그림을 고른 뒤에야 그림 아래에 자리를 잡는다 → 그림 먼저 · 그다음 캡션
          await clickNth('.se-component.se-image img', n0);
          await sleep(700);
          await clickNth('.se-component.se-image .se-caption', n0);
          await t.keyboard.insertText(b.caption);
        }
        await lastTextPara();
        done.image++;
      }
    }
    // 태그 — 위쪽 「발행」은 설정 창만 연다. 창 안의 「✓ 발행」(최종)은 이 코드가 누르지 않는다.
    // 태그 칸에 넣고 Esc 로 창을 닫은 뒤 「저장」하면 태그도 임시저장 글에 남는다 (사람은 열어서 최종 발행만 누르면 된다).
    let tagsIn = [];
    if (TAGS.length) {
      await t.click('button[class*="publish_btn__"]');
      const layer = await t.waitForSelector('#tag-input', { timeout: 8000 }).then(() => true, () => false);
      if (layer) {
        await t.click('#tag-input');
        for (const tag of TAGS.slice(0, 30)) { await t.keyboard.insertText(tag); await t.keyboard.press('Enter'); }
        tagsIn = await t.evaluate(() => Array.from(document.querySelectorAll('[class*="tag_area"] [id^="tag-item"], [class*="tag_area"] [class*="tag_item"]'))
          .map(e => e.textContent.trim().replace(/^#/, '')).filter((v, k, a) => v && a.indexOf(v) === k));
        await t.keyboard.press('Escape');
      }
      const still = await t.evaluate(() => { const e = document.querySelector('#tag-input'); return !!(e && e.offsetWidth); });
      if (still) throw new Error('TAG_LAYER_STUCK');
    }
    await t.click('button[class*="save_btn"]');
    let after = before;
    for (let w = 0; w < 10; w++) {
      await sleep(1000);
      after = await count();
      if (before !== null && after !== null && after > before) break;
    }
    const saved = before !== null && after !== null && after > before;
    res = { ok: saved, saved, why: saved ? undefined : 'SAVE_UNCLEAR', blog, count_before: before, count_after: after,
            title: TITLE, blocks: done, missing: MISSING, tags: TAGS, tags_in: tagsIn,
            tags_missing: TAGS.filter(x => !tagsIn.includes(x)) };
  } catch (e) {
    const m = String(e && e.message || e);
    const known = ['LOGIN_NEEDED', 'DRAFT_OPEN', 'NOT_EMPTY', 'NO_EDITOR', 'NO_BLOG_ID', 'TAG_LAYER_STUCK'].find(k => m.includes(k));
    res = { ok: false, why: known || m.slice(0, 200), missing: MISSING, tags: TAGS };
  }
  try { if (t) await t.close(); } catch (e) {}
  console.log(JSON.stringify(res));
}
'''


def _ensure_utf8_stdout():
    for name in ("stdout", "stderr"):
        s = getattr(sys, name)
        try:
            if (s.encoding or "").lower().replace("-", "") != "utf8":
                s.reconfigure(encoding="utf-8")
        except Exception:
            pass


def plain(s):
    return MD_STRIP.sub(lambda m: m.group(1) or m.group(2) or m.group(3), s).strip()


def parse_md(text):
    """naver.md → (제목, 블록들, 태그). 블록 = text(lines) · heading · quote · image(src, caption)."""
    title, tags, blocks, cur = "", [], [], []

    def flush():
        if cur:
            blocks.append({"k": "text", "lines": list(cur)})
            cur.clear()

    for raw in text.splitlines():
        line = raw.rstrip()
        s = line.strip()
        if not s:
            flush()
            continue
        if not title and re.match(r"^#\s+", s):
            title = plain(re.sub(r"^#\s+", "", s))
            continue
        m = TAG_RE.match(s)
        if m:
            tags += [plain(x).lstrip("#") for x in re.split(r"[,，·\s]+", m.group(1)) if plain(x).lstrip("#")]
            continue
        m = IMG_RE.match(s)
        if m:
            flush()
            inner = m.group(1)
            parts = re.split(r"\s+[—–-]\s+", inner, maxsplit=1)
            blocks.append({"k": "image", "src": parts[0].strip(), "caption": plain(parts[1]) if len(parts) > 1 else ""})
            continue
        if re.match(r"^#{2,4}\s+", s):
            flush()
            blocks.append({"k": "heading", "text": plain(re.sub(r"^#{2,4}\s+", "", s))})
            continue
        if s.startswith(">"):
            flush()
            blocks.append({"k": "quote", "text": plain(s.lstrip("> ").strip())})
            continue
        cur.append(plain(s))
    flush()
    return title, blocks, tags


def cmd_where(a):
    with open(a.out, "w", encoding="utf-8", newline="\n") as f:
        f.write(WHERE_JS)
    print("OK " + a.out.replace("\\", "/"))
    return 0


def cmd_prep(a):
    if not os.path.isfile(a.md):
        print("FAIL naver.md 가 없다: " + a.md.replace("\\", "/"))
        return 3
    with open(a.md, encoding="utf-8") as f:
        title, blocks, tags = parse_md(f.read())
    if not title:
        print("FAIL 제목(# 줄)이 없다")
        return 3
    if not os.path.isdir(a.aside_dir):
        print("FAIL Aside 세션 폴더가 없다: " + a.aside_dir.replace("\\", "/"))
        return 2
    out_blocks, missing, n = [], [], 0
    for b in blocks:
        if b["k"] != "image":
            out_blocks.append(b)
            continue
        src = b["src"]
        p = src if os.path.isabs(src) else os.path.join(a.run, src)
        if not os.path.isfile(p) or os.path.splitext(p)[1].lower() not in IMG_EXT:
            missing.append(src)
            continue
        n += 1
        name = "np-%02d%s" % (n, os.path.splitext(p)[1].lower())
        shutil.copyfile(p, os.path.join(a.aside_dir, name))
        out_blocks.append({"k": "image", "file": name, "caption": b["caption"]})
    j = lambda v: json.dumps(v, ensure_ascii=False)
    code = (POST_JS.replace("__BLOG__", j(a.blog)).replace("__TITLE__", j(title))
            .replace("__BLOCKS__", j(out_blocks)).replace("__TAGS__", j(tags)).replace("__MISSING__", j(missing)))
    with open(a.out, "w", encoding="utf-8", newline="\n") as f:
        f.write(code)
    kinds = {k: sum(1 for b in out_blocks if b["k"] == k) for k in ("text", "heading", "quote", "image")}
    print("OK %s · 제목 %d자 · 문단 %d · 소제목 %d · 인용 %d · 그림 %d · 빠진 그림 %d · 태그 %d"
          % (a.out.replace("\\", "/"), len(title), kinds["text"], kinds["heading"], kinds["quote"], kinds["image"], len(missing), len(tags)))
    return 0


PREVIEW_CSS = """
body{margin:0;background:#f5f6f7;font-family:'Nanum Gothic','Malgun Gothic',sans-serif;color:#222}
.bar{position:sticky;top:0;background:#03c75a;color:#fff;padding:10px 16px;font-size:14px}
.bar b{font-weight:700}.bar .warn{background:#fff3;padding:2px 8px;border-radius:10px;margin-left:8px}
.post{max-width:720px;margin:24px auto;background:#fff;padding:48px 56px;border:1px solid #e5e5e5}
h1{font-size:30px;line-height:1.4;margin:0 0 28px;padding-bottom:24px;border-bottom:1px solid #eee}
p{font-size:16px;line-height:1.9;margin:0 0 22px}
h2{font-size:21px;margin:34px 0 16px}
blockquote{margin:28px 0;padding:6px 0 6px 18px;border-left:3px solid #03c75a;font-size:18px;color:#333}
figure{margin:28px 0;text-align:center}figure img{max-width:100%}
figcaption{font-size:13px;color:#888;margin-top:8px}
.miss{border:2px dashed #e33;color:#e33;padding:30px;text-align:center}
.tags{margin-top:36px;padding-top:20px;border-top:1px solid #eee;color:#0b7cdc;font-size:14px}
.tags span{margin-right:10px}
"""


def cmd_preview(a):
    """naver.md → 네이버 글 모양 미리보기 HTML 한 장 (올리기 전에 사람에게 보여 준다 · 아무 데도 올리지 않는다)"""
    import html as H
    from urllib.request import pathname2url
    if not os.path.isfile(a.md):
        print("FAIL naver.md 가 없다: " + a.md.replace("\\", "/"))
        return 3
    with open(a.md, encoding="utf-8") as f:
        title, blocks, tags = parse_md(f.read())
    if not title:
        print("FAIL 제목(# 줄)이 없다")
        return 3
    out_dir = os.path.dirname(os.path.abspath(a.out))
    body, missing, n_img, chars = [], [], 0, 0
    for b in blocks:
        k = b["k"]
        if k == "text":
            chars += sum(len(re.sub(r"\s", "", x)) for x in b["lines"])
            body.append("<p>" + "<br>".join(H.escape(x) for x in b["lines"]) + "</p>")
        elif k == "heading":
            chars += len(re.sub(r"\s", "", b["text"]))
            body.append("<h2>" + H.escape(b["text"]) + "</h2>")
        elif k == "quote":
            chars += len(re.sub(r"\s", "", b["text"]))
            body.append("<blockquote>" + H.escape(b["text"]) + "</blockquote>")
        else:
            src = b["src"]
            p = src if os.path.isabs(src) else os.path.join(a.run, src)
            cap = "<figcaption>" + H.escape(b["caption"]) + "</figcaption>" if b["caption"] else ""
            if os.path.isfile(p) and os.path.splitext(p)[1].lower() in IMG_EXT:
                n_img += 1
                if getattr(a, "link", False):
                    try:
                        rel = os.path.relpath(p, out_dir).replace("\\", "/")
                        url = "/".join(pathname2url(x) for x in rel.split("/"))
                    except ValueError:   # 다른 드라이브
                        url = "file:" + pathname2url(os.path.abspath(p))
                else:   # 기본 — 그림을 HTML 안에 넣는다 (파일 한 장만 보내도 그림이 보인다 · 2026-12-20 시험: 상대 주소 그림이 안 뜸)
                    import base64
                    mime = mimetypes.guess_type(p)[0] or "image/png"
                    with open(p, "rb") as f:
                        url = "data:%s;base64,%s" % (mime, base64.b64encode(f.read()).decode("ascii"))
                body.append(f'<figure><img src="{url}" alt="">{cap}</figure>')
            else:
                missing.append(src)
                body.append(f'<figure><div class="miss">빠진 그림 — {H.escape(src)}</div>{cap}</figure>')
    warn = f'<span class="warn">빠진 그림 {len(missing)}</span>' if missing else ""
    bar = f"<div class=\"bar\"><b>미리보기</b> · 아직 올리지 않았어요 · 글자 {chars:,}자(공백 뺌) · 그림 {n_img}장 · 태그 {len(tags)}개{warn}</div>"
    tag_html = '<div class="tags">' + "".join(f"<span>#{H.escape(t)}</span>" for t in tags) + "</div>" if tags else ""
    doc = ("<!DOCTYPE html><html lang=\"ko\"><head><meta charset=\"utf-8\"><title>미리보기 — " + H.escape(title) + "</title><style>"
           + PREVIEW_CSS + "</style></head><body>" + bar + "<div class=\"post\"><h1>" + H.escape(title) + "</h1>"
           + "\n".join(body) + tag_html + "</div></body></html>\n")
    with open(a.out, "w", encoding="utf-8", newline="\n") as f:
        f.write(doc)
    opened = ""
    if getattr(a, "open", False):
        try:
            if hasattr(os, "startfile"):
                os.startfile(os.path.abspath(a.out))   # noqa — Windows 기본 브라우저
            else:
                import webbrowser
                webbrowser.open("file://" + os.path.abspath(a.out))
            opened = " · 브라우저로 염"
        except Exception as e:  # 열지 못해도 파일은 있다
            opened = " · 못 엶(%s) — 파일을 직접 여세요" % type(e).__name__
    print("OK %s · 제목 %d자 · 글자 %d · 그림 %d · 빠진 그림 %d · 태그 %d%s"
          % (a.out.replace("\\", "/"), len(title), chars, n_img, len(missing), len(tags), opened))
    return 0


def main():
    _ensure_utf8_stdout()
    ap = argparse.ArgumentParser(description="네이버 블로그 임시저장 코드를 Aside repl 용 파일로 쓴다 (발행은 하지 않는다)")
    sub = ap.add_subparsers(dest="cmd", required=True)
    w = sub.add_parser("where")
    w.add_argument("--out", required=True)
    p = sub.add_parser("prep")
    p.add_argument("--md", required=True)
    p.add_argument("--run", required=True)
    p.add_argument("--aside-dir", required=True)
    p.add_argument("--blog", default="auto")
    p.add_argument("--out", required=True)
    v = sub.add_parser("preview")
    v.add_argument("--md", required=True)
    v.add_argument("--run", required=True)
    v.add_argument("--out", required=True)
    v.add_argument("--open", action="store_true", help="다 쓰면 기본 브라우저로 연다 (사람이 있을 때만)")
    v.add_argument("--link", action="store_true", help="그림을 HTML 안에 넣지 않고 상대 주소로 잇는다 (기본은 안에 넣는다)")
    a = ap.parse_args()
    return {"where": cmd_where, "prep": cmd_prep, "preview": cmd_preview}[a.cmd](a)


if __name__ == "__main__":
    sys.exit(main())
