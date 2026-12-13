"""Make the two pages of ゆびタイプ from _src/index.html.

  index.html       the main page: keeps the /*@main*/ <!--@main--> blocks, drops the @majo ones
  majo/index.html  the hidden course's own page: keeps the @majo blocks, drops the @main ones
  qwerty/index.html, pc/index.html
                   the pages a shared result links to when it was typed with QWERTY on the screen or on a real
                   keyboard: a link card of their own (ogp-qwerty.png, ogp-pc.png), then straight on to the game.
                   テンキー results link to the main page, whose card (ogp.png) says フリック入力.
                   The cards are drawn by _tools/ogp-card.html; the addresses are SHARE_KB in _src/index.html.

A block is a marker line, the lines it keeps, and its closing marker line, e.g.
  /*@majo*/  ...  /*/@majo*/      (in <style> and <script>)
  <!--@main-->  ...  <!--/@main-->  (in the HTML)
Edit _src/index.html only, then run:  python _tools/build.py
(_src and _tools start with "_", so GitHub Pages does not publish them.)
"""
import pathlib, re, sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
SRC = ROOT / '_src' / 'index.html'
MARK = re.compile(r'^\s*(?:/\*(/?)@(main|majo)\*/|<!--(/?)@(main|majo)-->)\s*$')
# the main page knows the hidden course's key only as this number (FNV-1a over UTF-16 code units, as in nameKey)
KEY = '月代ユキ'
# words of the hidden course that must never be on the main page (the page with ads)
NEVER_ON_MAIN = ['魔女', 'まのさば', '月代', '牢屋敷', 'ファンメイド', '魔法少女', 'ゴクチョー', '桜羽', '二階堂', '告発']

SITE = 'https://gi-to-yt.github.io/yubi-type/'
# folder: (the way of typing as the card says it, og:description)
SHARE_PAGES = {
    'qwerty': ('ローマ字入力', 'ローマ字入力の速さに、段位と朱印がつく日本語タイピングゲーム。フリック入力と PC のキーボードでも遊べます。登録なし・無料。'),
    'pc': ('PCキーボード', 'PCキーボードで打つ速さに、段位と朱印がつく日本語タイピングゲーム。スマホのフリック入力とローマ字入力でも遊べます。登録なし・無料。'),
}
SHARE_PAGE = '''<!doctype html>
<html lang="ja">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>ゆびタイプ｜@@WAY@@、1分で何文字？</title>
<meta name="robots" content="noindex">
<meta name="description" content="@@DESC@@">
<meta property="og:title" content="ゆびタイプ｜@@WAY@@、1分で何文字？">
<meta property="og:image" content="@@SITE@@ogp-@@DIR@@.png">
<meta property="og:image:type" content="image/png">
<meta property="og:image:width" content="1200">
<meta property="og:image:height" content="630">
<meta property="og:image:alt" content="ゆびタイプ：@@WAY@@、1分で何文字？ 速さに段位と朱印がつく、日本語タイピングゲーム">
<meta property="og:site_name" content="ゆびタイプ">
<meta property="og:locale" content="ja_JP">
<meta property="og:description" content="@@DESC@@">
<meta property="og:type" content="website">
<meta property="og:url" content="@@SITE@@@@DIR@@/">
<meta name="twitter:card" content="summary_large_image">
<meta name="twitter:image" content="@@SITE@@ogp-@@DIR@@.png">
<meta name="twitter:image:alt" content="ゆびタイプ：@@WAY@@、1分で何文字？ 速さに段位と朱印がつく、日本語タイピングゲーム">
<meta name="theme-color" content="#F1EBDD">
<link rel="apple-touch-icon" href="../icon-180.png">
<script>location.replace('../');</script>
<style>body{margin:0;min-height:100vh;display:grid;place-items:center;background:#F1EBDD;color:#1D1A16;font:16px/1.6 sans-serif}a{color:inherit;text-decoration:underline #C0412A 2px;text-underline-offset:5px}</style>
</head>
<body>
<p><a href="../">ゆびタイプを開く</a></p>
</body>
</html>
'''


def fnv(s):
    h = 0x811c9dc5
    b = s.encode('utf-16-le')
    for i in range(0, len(b), 2):
        h ^= int.from_bytes(b[i:i + 2], 'little')
        h = (h * 0x01000193) & 0xffffffff
    return format(h, 'x')


def build(text, keep):
    out, stack = [], []
    for n, line in enumerate(text.split('\n'), 1):
        m = MARK.match(line)
        if m:
            close = (m.group(1) or m.group(3)) == '/'
            name = m.group(2) or m.group(4)
            if close:
                if not stack or stack[-1] != name:
                    sys.exit(f'line {n}: closing @{name} without an opening one')
                stack.pop()
            else:
                if stack:
                    sys.exit(f'line {n}: @{name} inside @{stack[-1]} (blocks do not nest)')
                stack.append(name)
            continue
        if stack and stack[-1] != keep:
            continue
        out.append(line)
    if stack:
        sys.exit(f'@{stack[-1]} is never closed')
    return '\n'.join(out)


def main():
    text = SRC.read_text(encoding='utf-8').replace('\r\n', '\n')
    main_page = build(text, 'main').replace('@@KEY@@', fnv(KEY))
    majo_page = build(text, 'majo')
    left = [w for w in NEVER_ON_MAIN if w in main_page]
    if left:
        sys.exit('the main page still has: ' + ', '.join(left))
    if 'adsbygoogle' in majo_page or 'google-adsense-account' in majo_page:
        sys.exit('the hidden page has an AdSense tag')
    (ROOT / 'index.html').write_text(main_page, encoding='utf-8', newline='\n')
    (ROOT / 'majo').mkdir(exist_ok=True)
    (ROOT / 'majo' / 'index.html').write_text(majo_page, encoding='utf-8', newline='\n')
    for d, (way, desc) in SHARE_PAGES.items():
        if f"SHARE_URL + '{d}/'" not in main_page:
            sys.exit(f'the main page does not link shared results to {d}/ (SHARE_KB)')
        if not (ROOT / f'ogp-{d}.png').exists():
            sys.exit(f'ogp-{d}.png is missing (draw it with _tools/ogp-card.html?kb={d})')
        (ROOT / d).mkdir(exist_ok=True)
        page = SHARE_PAGE.replace('@@WAY@@', way).replace('@@DESC@@', desc).replace('@@DIR@@', d).replace('@@SITE@@', SITE)
        (ROOT / d / 'index.html').write_text(page, encoding='utf-8', newline='\n')
    print(f'index.html {len(main_page):,} chars / majo/index.html {len(majo_page):,} chars / ' + ', '.join(d + '/' for d in SHARE_PAGES))


if __name__ == '__main__':
    main()
