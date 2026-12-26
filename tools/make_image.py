"""blog-auto-agent 그림 만들기 — HTML 한 장을 PNG 그림으로 찍는다 (도식 · 표 · 카드).

쓰는 법
  python make_image.py <그림.html> <그림.png> [--size 1200x675]

  PC 에 깔린 브라우저(Edge · Chrome)를 화면 없이 켜서 찍는다. 따로 깔 것이 없다.
  HTML 은 --size 크기의 한 화면에 다 들어오게 그린다 (넘치는 곳은 잘린다).
  인터넷에서 불러오는 글꼴 · 그림은 쓰지 않는다 — 꺼진 곳에서도 같은 그림이 나오게.

끝나는 값
  0 = PNG 를 만들었다 · 1 = 찍지 못했다 · 2 = 쓰는 법이 틀렸거나 브라우저를 찾지 못했다
  (2 면 HTML 파일은 그대로 두고, 사용자에게 브라우저로 열어 직접 저장하라고 알린다)
"""
import os
import shutil
import subprocess
import sys
import tempfile
import time

WINDOWS = [
    r"%ProgramFiles(x86)%\Microsoft\Edge\Application\msedge.exe",
    r"%ProgramFiles%\Microsoft\Edge\Application\msedge.exe",
    r"%ProgramFiles%\Google\Chrome\Application\chrome.exe",
    r"%ProgramFiles(x86)%\Google\Chrome\Application\chrome.exe",
    r"%LocalAppData%\Google\Chrome\Application\chrome.exe",
]
MAC = [
    "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
    "/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge",
]
NAMES = ["google-chrome", "chromium", "chromium-browser", "microsoft-edge", "chrome", "msedge"]


def _ensure_utf8_stdout():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")


def browser():
    for p in WINDOWS:
        p = os.path.expandvars(p)
        if os.path.isfile(p):
            return p
    for p in MAC:
        if os.path.isfile(p):
            return p
    for n in NAMES:
        p = shutil.which(n)
        if p:
            return p
    return None


def shoot(html, png, width, height):
    exe = browser()
    if not exe:
        return 2, "브라우저(Edge · Chrome)를 찾지 못했다 — HTML 을 그대로 두고 사용자에게 알린다"
    html, png = os.path.abspath(html), os.path.abspath(png)
    os.makedirs(os.path.dirname(png), exist_ok=True)
    if os.path.exists(png):
        os.remove(png)
    url = "file:///" + html.replace("\\", "/").lstrip("/")
    with tempfile.TemporaryDirectory(prefix="blog-auto-agent-shot-") as prof:
        cmd = [exe, "--headless", "--disable-gpu", "--hide-scrollbars", "--no-first-run", "--no-default-browser-check",
               "--user-data-dir=" + prof, "--window-size=%d,%d" % (width, height), "--screenshot=" + png, url]
        try:
            subprocess.run(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=90)
        except subprocess.TimeoutExpired:
            return 1, "브라우저가 90초 안에 끝나지 않았다"
        except OSError as e:
            return 1, "브라우저를 켜지 못했다 (%s)" % e
    # Edge 는 명령이 끝난 뒤에 PNG 를 쓰기도 한다 (2026-12-20 시험: 파일을 만들고도 1을 냄) → 10초까지 기다린다
    for _ in range(20):
        if os.path.isfile(png) and os.path.getsize(png) > 0:
            break
        time.sleep(0.5)
    if not os.path.isfile(png) or os.path.getsize(png) == 0:
        return 1, "PNG 가 만들어지지 않았다 (%s)" % os.path.basename(exe)
    return 0, "PASS — %s · %dx%d · %d KB" % (png, width, height, os.path.getsize(png) // 1024)


def main():
    _ensure_utf8_stdout()
    args = sys.argv[1:]
    width, height = 1200, 675
    if "--size" in args:
        i = args.index("--size")
        try:
            w, h = args[i + 1].lower().split("x")
            width, height = int(w), int(h)
        except (IndexError, ValueError):
            print(__doc__)
            sys.exit(2)
        args = args[:i] + args[i + 2:]
    if len(args) != 2 or not os.path.isfile(args[0]):
        print(__doc__)
        sys.exit(2)
    code, msg = shoot(args[0], args[1], width, height)
    print(msg)
    sys.exit(code)


if __name__ == "__main__":
    main()
