"""Turn the page built from _src/index.html into the English one, with the words of _src/en.txt.

build.py calls translate(). To see what is still in Japanese (after the source was changed, say):
  python _tools/en.py          every string without an English one, with its line in _src/index.html
  python _tools/en.py --stale  the entries of _src/en.txt that nothing uses any more

_src/en.txt has two kinds of entries.
  Words, one a line:                日本語 ⇒ English
    The left side is the string exactly as it stands in the source, between its quotes (for a `template`, with its
    ${...}); in markup, it is the text between two tags, or the value of an attribute. The right side goes in its
    place, so a template's ${...} may move, change or go. "js:" or "html:" or "css:" before the left side limits the
    entry to that place. "=" alone on the right keeps the Japanese (a seal, a key of saved data).
    Names that are needed in both languages (they go to other players, or into the saved data, or on a seal):
    "name:" changes the string to English, "data:" leaves it in Japanese, and both put the pair in the table
    /*@names*/ of the page, for its enName() and jaName().
  Code, when the words alone are not enough (word order across tags, a different calculation):
    <<<
    the source, exactly
    ===
    what the English page has there
    >>>
    It must be found exactly once ("<<< x3": exactly three times), or the build stops.
  Lines that start with "#" are notes.

What is never translated: comments, regular expressions, one kana alone ('ん'), the problems (`よみ|かな` lines), and
everything between /*@keep*/ and /*/@keep*/ (<!--@keep--> in the HTML).
"""
import json, pathlib, re, sys

sys.dont_write_bytecode = True

JA = re.compile('[\u3000-\u303f\u3040-\u30ff\u3400-\u9fff\uff01-\uff60\uffe0-\uffe6]')
KANA_KANJI = re.compile('[\u3041-\u3096\u30a1-\u30fa\u30fc\u3400-\u9fff\u3005]')
PROBLEMS = re.compile('[^\n|]+\\|[\u3041-\u3096\u30a1-\u30fa\u30fc_、。！？ ]+$')
PUNCT = {'・': ' · ', '（': ' (', '）': ')', '：': ': ', '　': ' ', '〜': '–', '、': ', ', '。': '. ', '！': '!', '？': '?', '「': '“', '」': '”'}


class Missing(Exception):
    pass


# ---------- reading _src/en.txt ----------
def load(path):
    words, code, names = {}, [], {}
    text = path.read_text(encoding='utf-8').replace('\r\n', '\n').split('\n')
    i = 0
    while i < len(text):
        line = text[i]
        m = re.match(r'<<<(?: x(\d+))?$', line)
        if m:
            j = text.index('===', i)
            k = text.index('>>>', j)
            code.append(('\n'.join(text[i + 1:j]), '\n'.join(text[j + 1:k]), int(m.group(1) or 1), i + 1))
            i = k + 1
            continue
        i += 1
        if not line.strip() or line.startswith('#'):
            continue
        if ' ⇒ ' not in line and not line.endswith(' ⇒'):
            sys.exit(f'{path.name} line {i}: no " ⇒ "')
        a, b = line.split(' ⇒', 1)
        b = b[1:] if b.startswith(' ') else b
        m = re.match('(name|data):(.*)', a)
        if m:
            kind, a = m.groups()
            if names.get(a, b) != b or (b in names.values() and a not in names):
                sys.exit(f'{path.name} line {i}: "{a}" or "{b}" is a name already')
            names[a] = b
            a, b = 'js:' + a, b if kind == 'name' else a
        elif b == '=':
            b = re.sub('^(js|html|css):', '', a)
        if words.get(a, b) != b:
            sys.exit(f'{path.name} line {i}: "{a}" has two English ones')
        words[a] = b
    return words, code, names


# ---------- walking through the page ----------
REGEX_AFTER = set('(,=:[!&|?{};+-*%~^<>\n')
REGEX_WORD = {'return', 'typeof', 'case', 'in', 'of', 'delete', 'void', 'throw', 'new', 'else', 'do', 'yield', 'await'}


class Page:
    def __init__(self, words):
        self.words = words
        self.used = set()
        self.missing = []       # (what, where)
        self.keep = False
        self.line = 0

    # one unit: a whole string, or the text between two tags
    def look(self, raw, where):
        for key in (where + ':' + raw, raw):
            if key in self.words:
                self.used.add(key)
                return self.words[key]
        return None

    def miss(self, raw, where):
        self.missing.append((raw, where))
        return raw

    # ---- javascript ----
    def js(self, s):
        out, i, n = [], 0, len(s)
        prev = '\n'          # the last character that means something, to tell a regex from a division
        word = ''
        while i < n:
            c = s[i]
            if c == '/' and s.startswith('//', i):
                j = s.find('\n', i)
                j = n if j < 0 else j
                out.append(s[i:j]); i = j
                continue
            if c == '/' and s.startswith('/*', i):
                j = s.index('*/', i + 2) + 2
                com = s[i:j]
                if com == '/*@keep*/':
                    self.keep = True
                elif com == '/*/@keep*/':
                    self.keep = False
                out.append(com); i = j
                continue
            if c in '\'"':
                j = i + 1
                while s[j] != c:
                    j += 2 if s[j] == '\\' else 1
                out.append(c + self.string(s[i + 1:j], c) + c)
                i = j + 1; prev = c; word = ''
                continue
            if c == '`':
                j = self.template_end(s, i)
                out.append('`' + self.template(s[i + 1:j - 1]) + '`')
                i = j; prev = '`'; word = ''
                continue
            if c == '/' and (prev in REGEX_AFTER or word in REGEX_WORD):
                j = self.regex_end(s, i)
                out.append(s[i:j]); i = j; prev = '/'; word = ''
                continue
            if c.isalnum() or c in '_$':
                j = i + 1
                while j < n and (s[j].isalnum() or s[j] in '_$'):
                    j += 1
                word = s[i:j]
                out.append(word); i = j; prev = 'a'
                continue
            if not c.isspace():
                prev = c; word = ''
            out.append(c); i += 1
        return ''.join(out)

    @staticmethod
    def regex_end(s, i):
        j, cls = i + 1, False
        while True:
            c = s[j]
            if c == '\\':
                j += 2
                continue
            if c == '\n':
                raise ValueError('a regular expression that does not end: ' + s[i:i + 60])
            if c == '[':
                cls = True
            elif c == ']':
                cls = False
            elif c == '/' and not cls:
                break
            j += 1
        j += 1
        while j < len(s) and s[j].isalpha():
            j += 1
        return j

    def template_end(self, s, i):
        j = i + 1
        while s[j] != '`':
            if s[j] == '\\':
                j += 2
            elif s.startswith('${', j):
                j = self.brace_end(s, j + 2)
            else:
                j += 1
        return j + 1

    # from just inside "${" to just after its "}"
    def brace_end(self, s, j):
        depth, prev, word = 0, '(', ''
        while True:
            c = s[j]
            if c in '\'"':
                k = j + 1
                while s[k] != c:
                    k += 2 if s[k] == '\\' else 1
                j = k + 1; prev = c; word = ''
                continue
            if c == '`':
                j = self.template_end(s, j); prev = '`'; word = ''
                continue
            if s.startswith('/*', j):
                j = s.index('*/', j + 2) + 2
                continue
            if c == '/' and (prev in REGEX_AFTER or word in REGEX_WORD):
                j = self.regex_end(s, j); prev = '/'; word = ''
                continue
            if c.isalnum() or c in '_$':
                k = j + 1
                while s[k].isalnum() or s[k] in '_$':
                    k += 1
                word = s[j:k]; j = k; prev = 'a'
                continue
            if c == '{':
                depth += 1
            elif c == '}':
                if depth == 0:
                    return j + 1
                depth -= 1
            if not c.isspace():
                prev = c; word = ''
            j += 1

    # a template cut into its fixed parts and its ${...}: [(is_code, text)]
    def parts(self, raw):
        out, i, start = [], 0, 0
        while i < len(raw):
            if raw[i] == '\\':
                i += 2
            elif raw.startswith('${', i):
                if i > start:
                    out.append((False, raw[start:i]))
                j = self.brace_end(raw, i + 2)
                out.append((True, raw[i:j]))
                i = start = j
            else:
                i += 1
        if start < len(raw):
            out.append((False, raw[start:]))
        return out

    def string(self, raw, q):
        if self.keep:
            self.used.add('js:' + raw)
        if self.keep or not JA.search(raw):
            return raw
        if len(raw) == 1 and '\u3041' <= raw <= '\u30fc' and raw != '・':
            return raw
        got = self.look(raw, 'js')
        if got is not None:
            return re.sub(r'(?<!\\)' + q, '\\\\' + q, got)
        if '<' in raw or '>' in raw:
            return re.sub(r'(?<!\\)' + q, '\\\\' + q, self.markup(raw, 'js', False))
        return self.miss(raw, 'js')

    def template(self, raw):
        if self.keep or not JA.search(raw):
            return raw
        got = self.look(raw, 'js')
        if got is not None:
            return got
        bits = self.parts(raw)
        fixed = ''.join(t for code, t in bits if not code)
        if not JA.search(fixed):
            return self.inside(bits)
        if len(bits) == 1 and all(PROBLEMS.match(x.strip()) for x in raw.split('\n') if x.strip()):
            return raw
        if '<' in fixed or '>' in fixed:
            return self.markup(raw, 'js', True)
        if not KANA_KANJI.search(fixed):
            return ''.join(t if code else self.punct(t) for code, t in self.each(bits))
        return self.miss(raw, 'js')

    @staticmethod
    def punct(t):
        return ''.join(PUNCT.get(c, c) for c in t)

    def each(self, bits):
        return [(code, '${' + self.js(t[2:-1]) + '}' if code else t) for code, t in bits]

    def inside(self, bits):
        return ''.join(t for _, t in self.each(bits))

    # ---- markup: the HTML of the page (where = html), or pieces of it inside a string (where = js) ----
    def markup(self, raw, where, tpl):
        out, i, n = [], 0, len(raw)
        while i < n:
            if raw.startswith('<!--', i):
                j = raw.index('-->', i) + 3
                com = raw[i:j]
                if com == '<!--@keep-->':
                    self.keep = True
                elif com == '<!--/@keep-->':
                    self.keep = False
                out.append(com); i = j
                continue
            if raw[i] == '<' and i + 1 < n and (raw[i + 1].isalpha() or raw[i + 1] in '/!'):
                j = self.tag_end(raw, i, tpl)
                out.append(self.tag(raw[i:j], where, tpl)); i = j
                continue
            j = i
            while j < n and not (raw[j] == '<' and j + 1 < n and (raw[j + 1].isalpha() or raw[j + 1] in '/!')):
                j = self.brace_end(raw, j + 2) if tpl and raw.startswith('${', j) else j + 1
            out.append(self.text(raw[i:j], where, tpl)); i = j
        return ''.join(out)

    def tag_end(self, raw, i, tpl):
        j, q = i + 1, ''
        while j < len(raw):
            if tpl and raw.startswith('${', j):
                j = self.brace_end(raw, j + 2)
                continue
            c = raw[j]
            if q:
                if c == q:
                    q = ''
            elif c in '"\'':
                q = c
            elif c == '>':
                return j + 1
            j += 1
        return j

    def text(self, t, where, tpl):
        if self.keep or not JA.search(t):
            return t
        lead = t[:len(t) - len(t.lstrip(' \n\t'))]
        tail = t[len(t.rstrip(' \n\t')):]
        core = t.strip(' \n\t')
        got = self.look(core, where)
        if got is not None:
            return lead + got + tail
        if tpl:
            bits = self.parts(t)
            fixed = ''.join(x for code, x in bits if not code)
            if not JA.search(fixed):
                return self.inside(bits)
            if len(bits) > 1 and not KANA_KANJI.search(fixed):
                return ''.join(x if code else self.punct(x) for code, x in self.each(bits))
        return lead + self.miss(core, where) + tail

    def tag(self, t, where, tpl):
        if self.keep or not JA.search(t):
            return t
        out, i = [], 0
        for m in re.finditer(r'([\w:-]+)="', t):
            if m.start() < i:
                continue
            j = m.end()
            while j < len(t) and t[j] != '"':
                j = self.brace_end(t, j + 2) if tpl and t.startswith('${', j) else j + 1
            out.append(self.loose(t[i:m.end()], tpl))
            out.append(self.text(t[m.end():j], where, tpl))
            i = j
        out.append(self.loose(t[i:], tpl))
        return ''.join(out)

    # the rest of a tag: only the code inside ${...} can hold words
    def loose(self, t, tpl):
        if not JA.search(t):
            return t
        if tpl:
            return ''.join('${' + self.js(x[2:-1]) + '}' if code else (self.miss(x, 'js') if JA.search(x) else x) for code, x in self.parts(t))
        return self.miss(t, 'js')

    # ---- css: only the strings ----
    def css(self, s):
        def one(m):
            t = m.group(0)
            if t.startswith('/*') or not JA.search(t):
                return t
            got = self.look(t[1:-1], 'css')
            return t[0] + (self.miss(t[1:-1], 'css') if got is None else got) + t[0]
        return re.sub(r'/\*.*?\*/|"(?:\\.|[^"\\\n])*"|\'(?:\\.|[^\'\\\n])*\'', one, s, flags=re.S)

    # ---- the whole page ----
    def page(self, text):
        out, i = [], 0
        for m in re.finditer(r'<(style|script)\b([^>]*)>(.*?)</\1>', text, flags=re.S):
            out.append(self.markup(text[i:m.start()], 'html', False))
            kind, attrs, body = m.group(1), m.group(2), m.group(3)
            if kind == 'style':
                body = self.css(body)
            elif 'application/ld+json' not in attrs:
                body = self.js(body)
            elif JA.search(body) and not self.keep:
                self.miss(body, 'html')
            out.append(f'<{kind}{attrs}>{body}</{kind}>')
            i = m.end()
        out.append(self.markup(text[i:], 'html', False))
        return ''.join(out)


KEEP_LINE = re.compile(r'^\s*(?:/\*/?@keep\*/|<!--/?@keep-->)\s*$')


def translate(text, path):
    """text: the page after build(), with its @keep lines. Returns (the English page, what is missing, stale entries)."""
    words, code, names = load(path)
    for old, new, times, at in code:
        n = text.count(old)
        if n != times:
            sys.exit(f'{path.name} line {at}: this code is in the source {n} times, not {times}:\n{old[:400]}')
        text = text.replace(old, new)
    p = Page(words)
    out = p.page(text)
    if p.keep:
        sys.exit('@keep is never closed')
    out = '\n'.join(x for x in out.split('\n') if not KEEP_LINE.match(x))
    if out.count('/*@names*/{}') != 1:
        sys.exit('the page has no /*@names*/{}, or two')
    out = out.replace('/*@names*/{}', json.dumps(names, ensure_ascii=False, separators=(',', ':')))
    return out, p.missing, [k for k in words if k not in p.used]


if __name__ == '__main__':
    import build
    sys.stdout.reconfigure(errors='replace')      # a Windows console cannot show every character
    page = build.build(build.source(), build.EN)
    got, missing, stale = translate(page, build.EN_WORDS)
    if '--stale' in sys.argv:
        print('\n'.join(stale) or 'nothing is stale')
        sys.exit()
    src = build.source().split('\n')
    at = 0
    for raw, where in missing:
        first = raw.split('\n')[0]
        for k in list(range(at, len(src))) + list(range(at)):
            if first in src[k]:
                at = k
                break
        print(f'{at + 1}\t{where}\t{raw}')
    print(f'{len(missing)} without English', file=sys.stderr)
