# -*- coding: utf-8 -*-
"""字符级读取器与参数值类型。语法规则尽量贴近 Bedrock 指令解析器。"""
import json
import re

NUM_RE = re.compile(r"[+-]?(?:\d+(?:\.\d*)?|\.\d+)")
INT_RE = re.compile(r"[+-]?\d+")
WORD_END = " \t"


class UnsupportedSimulationError(RuntimeError):
    """--strict 模式下遇到没有可靠执行模型的行为（只记录的指令、未验证的网易语义等），整个验证停止。"""


class ParseError(Exception):
    """解析失败：start/end 为出错片段在整条指令中的位置；key/args 为可选的游戏内消息键。"""

    def __init__(self, start, end, reason="", key=None, args=()):
        Exception.__init__(self, reason)
        self.start = start
        self.end = end
        self.reason = reason
        self.key = key
        self.args = args


class Reader(object):
    def __init__(self, text, pos=0):
        self.text = text
        self.pos = pos

    def clone(self):
        return Reader(self.text, self.pos)

    def eof(self):
        return self.pos >= len(self.text)

    def peek(self, n=1):
        return self.text[self.pos:self.pos + n]

    def skip_ws(self):
        while self.pos < len(self.text) and self.text[self.pos] in WORD_END:
            self.pos += 1

    def at_end(self):
        """跳过空白后是否已到行尾。"""
        p = self.pos
        while p < len(self.text) and self.text[p] in WORD_END:
            p += 1
        return p >= len(self.text)

    def word_span(self):
        """当前位置（跳过空白后）下一个“词”的范围，用于报错。"""
        p = self.pos
        while p < len(self.text) and self.text[p] in WORD_END:
            p += 1
        e = p
        while e < len(self.text) and self.text[e] not in WORD_END:
            e += 1
        return p, e

    def error(self, reason, key=None, args=(), span=None):
        s, e = span if span else self.word_span()
        if s == e:  # 行尾：Bedrock 把缺失参数报告为行尾的空串
            s = e = len(self.text)
        return ParseError(s, e, reason, key, args)

    def read_word(self):
        self.skip_ws()
        s = self.pos
        while self.pos < len(self.text) and self.text[self.pos] not in WORD_END:
            self.pos += 1
        return self.text[s:self.pos], s

    def read_string(self):
        """单个词或带双引号的字符串（支持 \\" 转义）。"""
        self.skip_ws()
        s = self.pos
        if self.peek() == '"':
            self.pos += 1
            out = []
            while self.pos < len(self.text):
                ch = self.text[self.pos]
                if ch == "\\" and self.pos + 1 < len(self.text):
                    out.append(self.text[self.pos + 1])
                    self.pos += 2
                    continue
                if ch == '"':
                    self.pos += 1
                    return "".join(out), s
                out.append(ch)
                self.pos += 1
            raise ParseError(s, len(self.text), "引号未闭合")
        w, _ = self.read_word()
        return w, s

    def read_rest(self):
        self.skip_ws()
        s = self.pos
        self.pos = len(self.text)
        return self.text[s:].rstrip(), s

    def read_balanced(self, open_ch, close_ch):
        """读取从 open_ch 开始到配对 close_ch 的片段（考虑字符串）。"""
        self.skip_ws()
        s = self.pos
        if self.peek() != open_ch:
            raise self.error("应为“%s”" % open_ch)
        depth = 0
        in_str = False
        esc = False
        while self.pos < len(self.text):
            ch = self.text[self.pos]
            self.pos += 1
            if in_str:
                if esc:
                    esc = False
                elif ch == "\\":
                    esc = True
                elif ch == '"':
                    in_str = False
                continue
            if ch == '"':
                in_str = True
            elif ch == open_ch:
                depth += 1
            elif ch == close_ch:
                depth -= 1
                if depth == 0:
                    return self.text[s:self.pos], s
        raise ParseError(s, len(self.text), "括号未闭合")


# ---------------- 参数值类型 ----------------

class Coord(object):
    """单个坐标分量。kind: 'abs' | 'rel'(~) | 'local'(^)"""
    __slots__ = ("kind", "value")

    def __init__(self, kind, value):
        self.kind = kind
        self.value = value

    def __repr__(self):
        p = {"abs": "", "rel": "~", "local": "^"}[self.kind]
        if self.kind != "abs" and self.value == 0:
            return p
        return "%s%g" % (p, self.value)


class Position(object):
    __slots__ = ("x", "y", "z", "is_int")

    def __init__(self, x, y, z, is_int=False):
        self.x, self.y, self.z = x, y, z
        self.is_int = is_int

    @property
    def local(self):
        return self.x.kind == "local"

    def __repr__(self):
        return "%r %r %r" % (self.x, self.y, self.z)


class IntRange(object):
    __slots__ = ("lo", "hi", "invert")

    def __init__(self, lo, hi, invert=False):
        self.lo, self.hi, self.invert = lo, hi, invert

    def test(self, v):
        ok = (self.lo is None or v >= self.lo) and (self.hi is None or v <= self.hi)
        return (not ok) if self.invert else ok

    def __repr__(self):
        s = ""
        if self.lo is not None and self.lo == self.hi:
            s = str(self.lo)
        else:
            s = "%s..%s" % ("" if self.lo is None else self.lo, "" if self.hi is None else self.hi)
        return ("!" if self.invert else "") + s


def parse_int_range(text, start=0):
    t = text.strip()
    inv = False
    if t.startswith("!"):
        inv = True
        t = t[1:]
    m = re.match(r"^([+-]?\d+)?(\.\.)?([+-]?\d+)?$", t)
    if not m or (m.group(1) is None and m.group(3) is None):
        raise ParseError(start, start + len(text), "无效的范围“%s”" % text)
    lo = int(m.group(1)) if m.group(1) is not None else None
    hi = int(m.group(3)) if m.group(3) is not None else None
    if not m.group(2):
        hi = lo
    return IntRange(lo, hi, inv)


def read_coord(rd, allow_local=True):
    """读取一个坐标分量；返回 Coord。支持 ~ ~1 ^ ^-2 1.5 等，~ 与 ^ 前后可不加空格。"""
    s = rd.pos
    ch = rd.peek()
    kind = "abs"
    if ch in ("~", "^"):
        kind = "rel" if ch == "~" else "local"
        if kind == "local" and not allow_local:
            raise rd.error("此处不能使用局部坐标 ^")
        rd.pos += 1
        m = NUM_RE.match(rd.text, rd.pos)
        if m:
            rd.pos = m.end()
            return Coord(kind, float(m.group(0)))
        return Coord(kind, 0.0)
    m = NUM_RE.match(rd.text, rd.pos)
    if not m:
        raise rd.error("应为坐标", span=rd.word_span())
    rd.pos = m.end()
    return Coord("abs", float(m.group(0)))


def read_position(rd, is_int=False):
    rd.skip_ws()
    start = rd.pos
    coords = []
    for i in range(3):
        if i > 0:
            # ~ 和 ^ 可以紧挨着上一个分量；普通数字之间需要空格
            if rd.peek() not in ("~", "^"):
                if rd.peek() not in WORD_END or rd.eof():
                    if rd.eof():
                        raise rd.error("坐标不完整")
                    raise rd.error("坐标之间需要空格")
                rd.skip_ws()
        coords.append(read_coord(rd))
    kinds = set(c.kind for c in coords)
    if "local" in kinds and len(kinds) > 1:
        raise ParseError(start, rd.pos, "局部坐标 ^ 不能与其他坐标混用")
    # 后面必须是空白或行尾
    if not rd.eof() and rd.peek() not in WORD_END:
        raise rd.error("坐标后存在多余字符")
    return Position(coords[0], coords[1], coords[2], is_int)


def read_json(rd):
    rd.skip_ws()
    s = rd.pos
    ch = rd.peek()
    if ch == "{":
        raw, _ = rd.read_balanced("{", "}")
    elif ch == "[":
        raw, _ = rd.read_balanced("[", "]")
    else:
        w, _ = rd.read_word()
        raw = w
    try:
        return json.loads(raw)
    except ValueError as e:
        raise ParseError(s, rd.pos, "JSON 解析失败：%s" % e, "commands.generic.json.invalid", (str(e),))


def read_block_states(rd):
    rd.skip_ws()
    s = rd.pos
    raw, _ = rd.read_balanced("[", "]")
    inner = raw[1:-1].strip()
    states = {}
    if not inner:
        return states
    parts = []
    depth = 0
    cur = []
    in_str = False
    for ch in inner:
        if ch == '"':
            in_str = not in_str
        if ch == "," and not in_str:
            parts.append("".join(cur))
            cur = []
        else:
            cur.append(ch)
    parts.append("".join(cur))
    for p in parts:
        m = re.match(r'^\s*"([^"]+)"\s*([=:])\s*(.+?)\s*$', p)
        if not m:
            raise ParseError(s, rd.pos, "方块状态格式错误：%s（应为 \"名称\"=值）" % p.strip())
        k, sep, v = m.group(1), m.group(2), m.group(3)
        if v.startswith('"') and v.endswith('"') and len(v) >= 2:
            val = v[1:-1]
        elif v in ("true", "false"):
            val = v == "true"
        elif INT_RE.fullmatch(v):
            val = int(v)
        else:
            raise ParseError(s, rd.pos, "方块状态值无效：%s" % v)
        states[k] = val
        if sep == ":":
            states.setdefault("__warn_colon__", True)
    return states
