"""Make the two pages of ゆびタイプ from _src/index.html.

  index.html       the main page: keeps the /*@main*/ <!--@main--> blocks, drops the @majo ones
  majo/index.html  the hidden course's own page: keeps the @majo blocks, drops the @main ones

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
    print(f'index.html {len(main_page):,} chars / majo/index.html {len(majo_page):,} chars')


if __name__ == '__main__':
    main()
