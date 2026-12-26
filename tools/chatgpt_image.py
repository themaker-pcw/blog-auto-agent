"""blog-auto-agent 그림 코드 만들기 — Aside repl(mcp__aside__repl)에 통째로 보낼 ChatGPT 그림 코드를 파일로 써 준다.

  python chatgpt_image.py --prompt-file <프롬프트.txt> --name 생성-1 --out <폴더>/생성-1.repl.js
  python chatgpt_image.py --prompt "가로 16:9 실사 …" --name 생성-1 --out <폴더>/생성-1.repl.js
  python chatgpt_image.py --resume --name 생성-1 --out <폴더>/생성-1.repl.js      (WAIT 가 나왔을 때 이어 기다리기)

쓰는 법
  1. 이 명령으로 .repl.js 파일을 만든다 → 그 파일을 읽어 내용을 그대로 Aside repl 에 보낸다 (고치지 않는다).
  2. repl 끝 줄이 결과(JSON 한 줄)다.
       {"ok":true,"path":"<Aside 세션 폴더 안 파일>","type":"image/png","bytes":N,"w":W,"h":H}
       {"ok":false,"why":"WAIT"}          → --resume 로 다시 만들어 한 번 더 보낸다 (열어 둔 탭에서 이어 기다린다)
       {"ok":false,"why":"LOGIN_NEEDED"}  → 사용자에게 Aside 에서 ChatGPT 로그인을 부탁한다
       {"ok":false,"why":"LIMIT","retry":"내일 AM 8:28"} → ChatGPT 하루 그림 한도 · 기다리지 않는다 (다시 보내도 안 나온다 · 탭은 닫았다)
       {"ok":false,"why":"NO_INPUT" | "NO_IMAGE" | "<오류 글>"}
  3. ok 면 path 의 파일을 글 폴더 img/ 로 복사한다 (Aside 는 자기 세션 폴더에만 쓸 수 있다).

하는 일: ChatGPT 웹 새 채팅 → 프롬프트 입력 → 그림이 다 나올 때까지 기다림(한 번에 85초 · Aside repl 은 120초까지) → 파일로 저장 → 탭 닫기.
끝나는 값: 0 = 코드 파일을 썼다 · 2 = 인자가 틀렸다.
"""
import argparse
import json
import sys

JS = r'''{
  const PROMPT = __PROMPT__;
  const NAME = __NAME__;
  const RESUME = __RESUME__;

  let t = RESUME ? globalThis.__chatgptImageTab : null;
  let res = null;
  let keepTab = false;
  try {
    if (!t) {
      t = await openTab('https://chatgpt.com/');
      await sleep(6000);
      const sel = '#prompt-textarea, div.ProseMirror[contenteditable="true"]';
      const hasInput = await t.waitForSelector(sel, { timeout: 20000 }).then(() => true, () => false);
      if (!hasInput) {
        const login = await t.evaluate(() => !!Array.from(document.querySelectorAll('button,a'))
          .find(b => ['로그인', 'Log in'].includes(b.textContent.trim())));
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
        r = await t.evaluate(() => {
          const imgs = Array.from(document.querySelectorAll('main img'))
            .filter(i => i.naturalWidth >= 512 && i.complete);
          const txt = document.body.innerText;
          const busy = /이미지 생성 중|이미지 만드는 중|Creating image|Generating image/.test(txt);
          // 하루 한도 — 기다려도 그림이 나오지 않는다 (2026-12-19 시험: 「이미지 생성 한도에 도달했습니다 … 내일 AM 8:28에 다시」)
          const limit = /이미지 생성 한도|한도에 도달|image generation limit|reached (?:your|the) [^.\n]*limit|hit (?:your|the) [^.\n]*limit/i.test(txt);
          const when = limit ? ((txt.match(/(?:내일\s*)?(?:AM|PM|오전|오후)\s*\d{1,2}:\d{2}|\d{1,2}:\d{2}\s*(?:AM|PM)/i) || [''])[0]) : '';
          return { n: imgs.length, busy, limit, when };
        });
        if (r.limit && r.n === 0) break;
        if (r.n > 0 && !r.busy) break;
      }
      if (r && r.limit && r.n === 0) {
        res = { ok: false, why: 'LIMIT', retry: r.when };
      } else if (!r || r.n === 0 || r.busy) {
        globalThis.__chatgptImageTab = t;
        keepTab = true;
        res = { ok: false, why: 'WAIT' };
      } else {
        await sleep(3000);
        const b = await t.evaluate(async () => {
          const img = Array.from(document.querySelectorAll('main img'))
            .filter(i => i.naturalWidth >= 512).pop();
          const blob = await (await fetch(img.src)).blob();
          const buf = new Uint8Array(await blob.arrayBuffer());
          let s = '';
          for (let i = 0; i < buf.length; i += 32768) s += String.fromCharCode.apply(null, buf.subarray(i, i + 32768));
          return { type: blob.type, b64: btoa(s), w: img.naturalWidth, h: img.naturalHeight };
        });
        const ext = b.type.includes('png') ? 'png' : b.type.includes('webp') ? 'webp' : 'jpg';
        const out = fs.resolvePath(NAME + '.' + ext);
        await fs.writeFile(out, Buffer.from(b.b64, 'base64'));
        const st = await fs.stat(out);
        res = { ok: true, path: out, type: b.type, bytes: st.size, w: b.w, h: b.h };
      }
    }
  } catch (e) {
    res = { ok: false, why: String(e && e.message || e).slice(0, 200) };
  }
  if (!keepTab) {
    try { if (t) await t.close(); } catch (e) {}
    globalThis.__chatgptImageTab = null;
  }
  console.log(JSON.stringify(res));
}
'''


def main():
    ap = argparse.ArgumentParser(description="Aside repl 에 보낼 ChatGPT 그림 코드를 파일로 쓴다")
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

    code = (JS.replace("__PROMPT__", json.dumps(prompt, ensure_ascii=False))
              .replace("__NAME__", json.dumps(a.name, ensure_ascii=False))
              .replace("__RESUME__", "true" if a.resume else "false"))
    with open(a.out, "w", encoding="utf-8", newline="\n") as f:
        f.write(code)
    sys.stdout.write("OK " + a.out.encode("ascii", "backslashreplace").decode("ascii") + "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
