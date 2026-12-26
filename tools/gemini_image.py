"""blog-auto-agent 그림 코드 만들기 (Gemini) — Aside repl(mcp__aside__repl)에 통째로 보낼 Gemini 그림 코드를 파일로 써 준다.

  python gemini_image.py --prompt-file <프롬프트.txt> --name 생성-1 --out <폴더>/생성-1.repl.js
  python gemini_image.py --prompt "가로 16:9 실사 …" --name 생성-1 --out <폴더>/생성-1.repl.js
  python gemini_image.py --resume --name 생성-1 --out <폴더>/생성-1.repl.js      (WAIT 가 나왔을 때 이어 기다리기)

쓰는 법 — chatgpt_image 와 같다
  1. 이 명령으로 .repl.js 파일을 만든다 → 그 파일을 읽어 내용을 그대로 Aside repl 에 보낸다 (고치지 않는다).
  2. repl 끝 줄이 결과(JSON 한 줄)다.
       {"ok":true,"path":"<Aside 세션 폴더 안 파일>","type":"image/png","bytes":N,"w":W,"h":H}
       {"ok":false,"why":"WAIT"}          → --resume 로 다시 만들어 한 번 더 보낸다 (열어 둔 탭에서 이어 기다린다)
       {"ok":false,"why":"LOGIN_NEEDED"}  → 사용자에게 Aside 에서 Gemini(구글) 로그인을 부탁한다
       {"ok":false,"why":"LIMIT","retry":"…"} → Gemini 그림 한도 · 기다리지 않는다 (탭은 닫았다)
       {"ok":false,"why":"NO_INPUT" | "NO_IMAGE" | "REFUSED" | "<오류 글>"}
  3. ok 면 path 의 파일을 글 폴더 img/ 로 복사한다 (Aside 는 자기 세션 폴더에만 쓸 수 있다).

하는 일: Gemini 웹 새 채팅 → 프롬프트 입력 → 그림이 다 나올 때까지 기다림(한 번에 85초) → 그림을 캔버스로 PNG 저장 → 탭 닫기.
  - Gemini 그림은 blob 주소라 fetch 가 막힌다 (2026-12-20 시험) → 같은 출처 캔버스로 그린다.
  - Gemini 그림 오른쪽 아래에 작은 별 표시(✦)가 들어 있다.
끝나는 값: 0 = 코드 파일을 썼다 · 2 = 인자가 틀렸다.
"""
import argparse
import json
import sys

JS = r'''{
  const PROMPT = __PROMPT__;
  const NAME = __NAME__;
  const RESUME = __RESUME__;
  const IMG = 'generated-image img, single-image img';

  let t = RESUME ? globalThis.__geminiImageTab : null;
  let res = null;
  let keepTab = false;
  try {
    if (!t) {
      t = await openTab('https://gemini.google.com/app');
      await sleep(6000);
      const sel = 'rich-textarea .ql-editor[contenteditable="true"]';
      const hasInput = await t.waitForSelector(sel, { timeout: 20000 }).then(() => true, () => false);
      if (!hasInput) {
        const login = await t.evaluate(() => /accounts\.google\.com/.test(location.href) || !!Array.from(document.querySelectorAll('button,a'))
          .find(b => ['로그인', 'Sign in'].includes(b.textContent.trim())));
        res = { ok: false, why: login ? 'LOGIN_NEEDED' : 'NO_INPUT' };
      } else {
        await t.click(sel);
        await t.keyboard.press('Control+A');
        for (let i = 0; i < 4; i++) await t.keyboard.press('Backspace');
        await sleep(400);
        await t.keyboard.insertText('이미지를 만들어 줘: ' + PROMPT);
        await sleep(800);
        await t.keyboard.press('Enter');
      }
    }
    if (!res) {
      let r = null;
      for (let i = 0; i < 17; i++) {
        await sleep(5000);
        r = await t.evaluate((IMG) => {
          const imgs = Array.from(document.querySelectorAll(IMG)).filter(i => i.naturalWidth >= 400 && i.complete);
          const txt = document.body.innerText.slice(-3000);
          const busy = /이미지를 (?:만드는|생성하는) 중|생성 중|Creating|Generating/.test(txt) && imgs.length === 0;
          const limit = /한도에 도달|한도를 초과|더 이상 (?:이미지를 )?(?:만들|생성할) 수 없|limit (?:reached|for today)|reached (?:your|the) [^.\n]*limit|try again (?:later|tomorrow)/i.test(txt);
          const refused = /만들어 드릴 수 없|생성할 수 없습니다|can't (?:create|generate)|cannot (?:create|generate)/i.test(txt);
          const when = limit ? ((txt.match(/(?:내일\s*)?(?:AM|PM|오전|오후)\s*\d{1,2}:\d{2}|\d{1,2}:\d{2}\s*(?:AM|PM)|\d+\s*시간/i) || [''])[0]) : '';
          return { n: imgs.length, busy, limit, refused, when };
        }, IMG);
        if (r.n > 0 && !r.busy) break;
        if ((r.limit || r.refused) && r.n === 0) break;
      }
      if (r && r.limit && r.n === 0) {
        res = { ok: false, why: 'LIMIT', retry: r.when };
      } else if (r && r.refused && r.n === 0) {
        res = { ok: false, why: 'REFUSED' };
      } else if (!r || r.n === 0) {
        globalThis.__geminiImageTab = t;
        keepTab = true;
        res = { ok: false, why: 'WAIT' };
      } else {
        await sleep(2500);
        const b = await t.evaluate((IMG) => {
          const img = Array.from(document.querySelectorAll(IMG)).filter(i => i.naturalWidth >= 400).pop();
          if (!img) return { err: 'NO_IMAGE' };
          const c = document.createElement('canvas');
          c.width = img.naturalWidth; c.height = img.naturalHeight;
          c.getContext('2d').drawImage(img, 0, 0);
          try { return { b64: c.toDataURL('image/png').split(',')[1], w: c.width, h: c.height }; }
          catch (e) { return { err: String(e).slice(0, 150) }; }
        }, IMG);
        if (b.err) {
          res = { ok: false, why: b.err };
        } else {
          const out = fs.resolvePath(NAME + '.png');
          await fs.writeFile(out, Buffer.from(b.b64, 'base64'));
          const st = await fs.stat(out);
          res = { ok: true, path: out, type: 'image/png', bytes: st.size, w: b.w, h: b.h };
        }
      }
    }
  } catch (e) {
    res = { ok: false, why: String(e && e.message || e).slice(0, 200) };
  }
  if (!keepTab) {
    try { if (t) await t.close(); } catch (e) {}
    globalThis.__geminiImageTab = null;
  }
  console.log(JSON.stringify(res));
}
'''


def build(prompt, name, resume):
    return (JS.replace("__PROMPT__", json.dumps(prompt, ensure_ascii=False))
              .replace("__NAME__", json.dumps(name, ensure_ascii=False))
              .replace("__RESUME__", "true" if resume else "false"))


def main():
    ap = argparse.ArgumentParser(description="Aside repl 에 보낼 Gemini 그림 코드를 파일로 쓴다")
    ap.add_argument("--prompt", default="")
    ap.add_argument("--prompt-file", default="")
    ap.add_argument("--name", required=True, help="저장할 파일 이름 (확장자 빼고) 예: 생성-1")
    ap.add_argument("--resume", action="store_true", help="WAIT 뒤에 이어 기다리는 코드")
    ap.add_argument("--out", required=True, help="코드를 쓸 파일 (.repl.js)")
    a = ap.parse_args()

    prompt = a.prompt
    if a.prompt_file:
        with open(a.prompt_file, encoding="utf-8") as f:
            prompt = f.read()
    prompt = " ".join(prompt.split())
    if not prompt and not a.resume:
        sys.stderr.write("prompt is empty: give --prompt or --prompt-file (or --resume)\n")
        return 2

    with open(a.out, "w", encoding="utf-8", newline="\n") as f:
        f.write(build(prompt, a.name, a.resume))
    sys.stdout.write("OK " + a.out.encode("ascii", "backslashreplace").decode("ascii") + "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
