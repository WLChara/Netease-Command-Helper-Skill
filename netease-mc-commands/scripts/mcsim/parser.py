# -*- coding: utf-8 -*-
"""
指令解析：按语法表中的重载逐个尝试，选取第一个完整匹配的重载；
全部失败时，按“解析得最远”的重载生成与游戏一致的语法错误提示。
"""
import re

from . import data
from .reader import (Reader, ParseError, INT_RE, NUM_RE, WORD_END, read_position, read_json,
                     read_block_states, parse_int_range, read_coord)
from .selector import read_selector
from . import validate

INT_MIN, INT_MAX = -2147483648, 2147483647
EXECUTE_KEYWORDS = {"as", "at", "in", "positioned", "rotated", "facing", "align", "anchored", "if", "unless", "run"}
ID_ENUMS = {"Block", "Item", "EntityType", "Effect", "Enchant", "Biome", "features", "featureRules"}
CURRENT_VERSION = None


class Arg(object):
    """解析后的参数值。"""
    __slots__ = ("spec", "value", "text", "start", "end")

    def __init__(self, spec, value, text, start, end):
        self.spec, self.value, self.text, self.start, self.end = spec, value, text, start, end

    def __repr__(self):
        return "%s=%r" % (self.spec.get("name"), self.value)


class Parsed(object):
    def __init__(self, name, cdef, overload_index, args, text):
        self.name = name
        self.cdef = cdef
        self.overload_index = overload_index
        self.args = args                 # [Arg]
        self.text = text
        self.chain = None                # execute: [(keyword, Parsed-like subcommand args)]
        self.warnings = []
        self.errors = []                 # 语义错误（方块状态、组件、rawtext 等），游戏中会执行失败

    def get(self, name, default=None):
        for a in self.args:
            if a.spec.get("name") == name:
                return a.value
        return default

    def has(self, name):
        return any(a.spec.get("name") == name for a in self.args)

    def values(self, name):
        return [a.value for a in self.args if a.spec.get("name") == name]

    def literals(self):
        return [a.value for a in self.args if a.spec.get("kind") in ("literal", "enum")]


class Warning_(object):
    def __init__(self, msg):
        self.msg = msg


def enum_values(spec):
    if spec.get("values"):
        return spec["values"], True
    en = data.enums().get(spec.get("enum"), {})
    vals = en.get("values", [])
    closed = bool(vals) or en.get("closed", False)
    return vals, closed


CASE_FREE_ENUMS = {"BoolGameRule", "IntGameRule", "FloatGameRule"}
LEGACY_IDS = {
    "wool": "羊毛已按颜色拆分为 white_wool、red_wool 等独立 ID，并且不再使用数据值",
    "concrete": "混凝土已拆分为 white_concrete、red_concrete 等",
    "stained_glass": "染色玻璃已拆分为 red_stained_glass 等",
    "carpet": "地毯已拆分为 red_carpet 等",
    "log": "原木已拆分为 oak_log、spruce_log 等", "log2": "原木已拆分为 acacia_log、dark_oak_log 等",
    "planks": "木板已拆分为 oak_planks 等", "stone_slab": "台阶已拆分为 stone_block_slab 等独立 ID",
    "red_flower": "花已拆分为 poppy、blue_orchid 等",
}


def _unknown_id_reason(w, en, vals):
    import difflib
    short = w.lower()[len("minecraft:"):] if w.lower().startswith("minecraft:") else w.lower()
    pool = [v.split(":", 1)[-1] for v in vals]
    sug = difflib.get_close_matches(short, pool, n=4, cutoff=0.6)
    if not sug:
        sug = [v for v in pool if short in v][:4]
    label = {"Block": "方块", "Item": "物品", "EntityType": "实体类型", "Effect": "状态效果", "Enchant": "附魔",
             "Biome": "生物群系", "features": "地物", "featureRules": "地物规则"}.get(en, en)
    msg = "没有名为“%s”的%s" % (w, label)
    if short in LEGACY_IDS:
        msg += "（%s）" % LEGACY_IDS[short]
    if short in COLOR_BLOCKS:
        msg += "；颜色数据值对应：0 white 1 orange 2 magenta 3 light_blue 4 yellow 5 lime 6 pink 7 gray " \
               "8 light_gray 9 cyan 10 purple 11 blue 12 brown 13 green 14 red 15 black，如 %s 14 → red_%s" % (
                   short, COLOR_BLOCKS[short])
    if sug:
        msg += "，你是不是想用：%s" % "、".join(sug)
    if en in ("Block", "Item", "EntityType"):
        msg += "。自定义内容请写完整命名空间，如 mymod:xxx"
    return msg


def _id_match(word, values):
    w = word.lower()
    w_ns = w if ":" in w else "minecraft:" + w
    w_short = w[len("minecraft:"):] if w.startswith("minecraft:") else w
    for v in values:
        lv = v.lower()
        if lv == w or lv == w_ns or lv == w_short:
            return v
    return None


def parse_param(rd, spec, warnings):
    kind = spec["kind"]
    rd.skip_ws()
    start = rd.pos
    if rd.eof():
        raise rd.error("缺少参数 %s" % spec.get("name"))

    def done(value):
        return Arg(spec, value, rd.text[start:rd.pos], start, rd.pos)

    if kind == "literal":
        w, s = rd.read_word()
        if w.lower() != spec["value"].lower():
            raise ParseError(s, s + len(w), "应为“%s”" % spec["value"])
        return done(spec["value"])
    if kind in ("enum", "soft_enum"):
        en = spec.get("enum")
        if kind == "soft_enum":
            w, s = rd.read_string()
        elif en in ID_ENUMS:
            # 方块/物品 ID 后可以紧跟 [方块状态]，不需要空格
            s = rd.pos
            while rd.pos < len(rd.text) and rd.text[rd.pos] not in WORD_END and rd.text[rd.pos] != "[":
                rd.pos += 1
            w = rd.text[s:rd.pos]
        else:
            w, s = rd.read_word()
        vals, closed = enum_values(spec)
        if kind == "soft_enum":
            return done(w)
        if en in ID_ENUMS:
            if re.fullmatch(r"[+-]?\d+", w):
                raise ParseError(s, s + len(w), "%s 需要名称，不能是数字“%s”" % (en, w))
            m = _id_match(w, vals)
            if m is None:
                if not re.match(r"^[A-Za-z0-9_.:\-]+$", w):
                    raise ParseError(s, s + len(w), "无效的标识符“%s”" % w)
                if ":" in w and not w.lower().startswith("minecraft:"):
                    # 带命名空间：附加包 / 网易 mod 注册的自定义内容，无法核对，只给警告
                    warnings.append("“%s”是自定义命名空间的 %s，模拟器无法核对是否存在" % (w, en))
                    return done(w.lower())
                short = w.lower()[len("minecraft:"):] if w.lower().startswith("minecraft:") else w.lower()
                if en == "Block" and (short in LEGACY_IDS or short in COLOR_BLOCKS):
                    # 中国版仍支持 dataValue 参数（中文 Wiki「China Edition:独有特性」），
                    # 但扁平化之前的旧方块名在网易 1.21.120 是否还能用没有实测，所以只警告
                    tip = LEGACY_IDS.get(short, "已拆分为按颜色区分的新 ID")
                    if short in COLOR_BLOCKS:
                        tip += "；颜色数据值 0 white 1 orange 2 magenta 3 light_blue 4 yellow 5 lime 6 pink 7 gray " \
                               "8 light_gray 9 cyan 10 purple 11 blue 12 brown 13 green 14 red 15 black"
                    warnings.append("“%s”是扁平化之前的旧方块名（%s）。中国版的 setblock/fill/testforblock/clone/"
                                    "if block 仍保留数据值参数，但旧方块名能否使用未实测，建议改用新 ID" % (w, tip))
                    return done(short)
                raise ParseError(s, s + len(w), _unknown_id_reason(w, en, vals))
            return done(m.split(":", 1)[1] if (m.startswith("minecraft:") and en not in ("Biome",)) else m)
        if not closed:
            return done(w)
        for v in vals:
            if v.lower() == w.lower():
                if v != w and en not in CASE_FREE_ENUMS:
                    warnings.append("“%s”大小写与标准写法“%s”不同" % (w, v))
                return done(v)
        raise ParseError(s, s + len(w), "“%s”不是 %s 的有效取值（可选：%s）" % (w, en, ", ".join(vals[:20])))
    if kind == "int":
        w, s = rd.read_word()
        if not INT_RE.fullmatch(w):
            raise ParseError(s, s + len(w), "“%s”不是有效的整数" % w, "commands.generic.num.invalid", (w,))
        v = int(w)
        if v < INT_MIN or v > INT_MAX:
            raise ParseError(s, s + len(w), "整数超出范围", "commands.generic.num.tooBig", (v, INT_MAX))
        return done(v)
    if kind == "int_postfix":
        w, s = rd.read_word()
        pf = (spec.get("postfix") or "").lower()
        m = re.fullmatch(r"([+-]?\d+)([A-Za-z]?)", w)
        if not m or (m.group(2) and m.group(2).lower() != pf) or (not m.group(2) and pf):
            raise ParseError(s, s + len(w), "应为“整数%s”形式" % pf)
        return done(int(m.group(1)))
    if kind == "float":
        w, s = rd.read_word()
        if not NUM_RE.fullmatch(w):
            raise ParseError(s, s + len(w), "“%s”不是有效的数字" % w, "commands.generic.num.invalid", (w,))
        return done(float(w))
    if kind == "relative_float":
        c = read_coord(rd, allow_local=False)
        if not rd.eof() and rd.peek() not in WORD_END:
            raise rd.error("数值后存在多余字符")
        return done(c)
    if kind == "wildcard_int":
        w, s = rd.read_word()
        if w == "*":
            return done("*")
        if not INT_RE.fullmatch(w):
            raise ParseError(s, s + len(w), "应为整数或 *", "commands.generic.num.invalid", (w,))
        return done(int(w))
    if kind == "int_range":
        w, s = rd.read_word()
        return done(parse_int_range(w, s))
    if kind in ("position_int", "position_float"):
        return done(read_position(rd, kind == "position_int"))
    if kind in ("target_player", "target_actor", "wildcard_target"):
        sel = read_selector(rd, allow_wildcard=(kind == "wildcard_target"))
        for t in getattr(sel, "unknown_types", []):
            warnings.append("实体类型“%s”不在原版实体列表中（若是附加包/网易 mod 自定义实体可忽略）" % t)
        if sel.kind == "@n":
            warnings.append("@n（最近的实体）是国际版较新加入的选择器，网易 1.21.120 是否支持未核实；稳妥写法是 @e[c=1]")
        if sel.has_property:
            warnings.append("has_property 只检查了格式，模拟器不模拟实体属性（run 时会当作不限制；--strict 会停止）")
        if kind == "target_player" and sel.kind in ("@e", "@n"):
            types = [v for v, n in sel.all("type") if not n]
            if not types or data.strip_ns(types[0]) != "player":
                warnings.append("参数 %s 只接受玩家，@e 选到的非玩家实体会导致“选择器必须为玩家类型”错误"
                                % spec.get("name"))
        return done(sel)
    if kind == "string":
        w, s = rd.read_string()
        return done(w)
    if kind in ("message", "rawtext"):
        t, s = rd.read_rest()
        return done(t)
    if kind == "command":
        t, s = rd.read_rest()
        return done(t)
    if kind == "json":
        return done(read_json(rd))
    if kind == "block_states":
        st = read_block_states(rd)
        if st.pop("__warn_colon__", False):
            warnings.append("方块状态请使用 \"键\"=值；冒号写法属于旧语法")
        return done(st)
    if kind == "filepath":
        w, s = rd.read_string()
        if not re.match(r"^[A-Za-z0-9_./:\-]+$", w):
            raise ParseError(s, s + len(w), "无效的路径“%s”" % w)
        return done(w)
    raise ParseError(start, start, "不支持的参数类型 %s" % kind)


def _current_version():
    global CURRENT_VERSION
    if CURRENT_VERSION is None:
        CURRENT_VERSION = data.meta().get("current_command_version", 44)
    return CURRENT_VERSION


def active_overloads(cdef, include_legacy=False):
    v = _current_version()
    out = []
    for i, o in enumerate(cdef["overloads"]):
        if include_legacy or (o["version"][0] <= v <= o["version"][1]):
            out.append((i, o))
    return out


def try_overload(rd0, ov, stop_kinds=()):
    """尝试按一个重载解析；成功返回 (args, reader, warnings)。stop_kinds：遇到这些类型的参数时停止（execute 链）。"""
    rd = rd0.clone()
    args = []
    warnings = []
    for spec in ov["params"]:
        if spec["kind"] in stop_kinds:
            return args, rd, warnings, spec
        if rd.at_end():
            if spec["optional"]:
                break
            raise rd.error("缺少参数 <%s>" % spec.get("name"))
        args.append(parse_param(rd, spec, warnings))
    if not rd.at_end():
        raise rd.error("多余的参数")
    return args, rd, warnings, None


class CommandError(Exception):
    """整条指令无法解析。message 为游戏风格提示，hint 为额外说明。"""

    def __init__(self, message, hint=None, start=None, end=None):
        Exception.__init__(self, message)
        self.message = message
        self.hint = hint
        self.start = start
        self.end = end


def syntax_message(text, err):
    s, e = err.start, err.end
    if err.key and err.key != "commands.generic.syntax":
        msg = data.fmt(err.key, *err.args)
    else:
        msg = data.fmt("commands.generic.syntax", text[:s], text[s:e], text[e:])
    return msg


def split_command(line):
    """去掉前导 / 与空白，返回 (指令名, 起始位置)。"""
    t = line
    p = 0
    while p < len(t) and t[p] in " \t":
        p += 1
    if p < len(t) and t[p] == "/":
        p += 1
    m = re.match(r"[^\s]+", t[p:])
    return (m.group(0), p) if m else ("", p)


FULLWIDTH = "“”‘’，：［］｛｝＠～＾＝！（）　"


def parse_command(line, depth=0):
    """解析一条指令，返回 Parsed；失败抛 CommandError。全角符号导致的失败会附加提示。"""
    try:
        return _parse_command(line, depth)
    except CommandError as e:
        bad = sorted(set(ch for ch in line if ch in FULLWIDTH))
        if bad and depth == 0:
            tip = "指令中含有全角符号 %s，选择器/JSON/坐标必须使用半角符号（\" , [ ] { } @ ~ ^ =）" % " ".join(bad)
            e.hint = tip + ("；" + e.hint if e.hint else "")
        raise


def _parse_command(line, depth=0):
    if depth > 64:
        raise CommandError("execute 嵌套过深")
    name, p = split_command(line)
    if not name:
        raise CommandError("空指令")
    cname, cdef = data.find_command(name)
    if cdef is None:
        raise CommandError(data.fmt("commands.generic.unknown", name),
                           hint=_suggest(name), start=p, end=p + len(name))
    rd = Reader(line, p + len(name))
    if not rd.eof() and rd.peek() not in WORD_END:
        raise CommandError(data.fmt("commands.generic.unknown", name))
    if cname == "execute":
        return _parse_execute(line, rd, cname, cdef, depth)
    best = None
    for idx, ov in active_overloads(cdef):
        try:
            args, _, warns, _ = try_overload(rd, ov)
        except ParseError as e:
            if best is None or e.start > best.start:
                best = e
            continue
        res = Parsed(cname, cdef, idx, args, line)
        errs, w2 = validate.check_args(args)
        res.errors = errs
        res.warnings = warns + w2
        return res
    hint = _legacy_hint(cname, cdef, rd)
    if best is None:
        raise CommandError("该指令在当前版本没有可用的语法", hint=hint)
    reason = None if best.key else best.reason    # 带游戏消息键的错误，消息本身已说明原因
    if best.key == "commands.generic.json.invalid" and cname in ("give", "replaceitem"):
        reason = ("基岩版不支持物品 NBT；最后一个参数只接受组件 JSON，如 {\"minecraft:can_destroy\":{\"blocks\":[\"stone\"]}}，"
                  "附魔请用 /enchant")
    raise CommandError(syntax_message(line, best), hint=hint or reason, start=best.start, end=best.end)


def _legacy_hint(cname, cdef, rd):
    for idx, ov in enumerate(cdef["overloads"]):
        if not ov.get("legacy"):
            continue
        try:
            try_overload(rd, ov)
        except ParseError:
            continue
        if cname == "execute":
            return "这是旧版 execute 语法（仅指令版本 1~24 可用），网易当前版本应改为：" + _rewrite_legacy_execute(rd, ov)
        return "这条写法只在旧指令版本 %s 中有效，当前版本已不可用。" % ov["version"]
    return None


def _rewrite_legacy_execute(rd, ov):
    """把旧版 execute 改写成等价的新语法。"""
    try:
        args, _, _, _ = try_overload(rd, ov)
    except ParseError:
        return "execute as <目标> at @s run <指令>"
    a = {x.spec.get("name"): x for x in args}
    parts = ["execute", "as", a["origin"].text.strip(), "at", "@s"]
    pos = a["position"].text.strip()
    if re.sub(r"\s+", " ", pos) not in ("~ ~ ~", "~~~"):
        parts += ["positioned", pos]
    inner = a["command"].text.strip()
    note = ""
    m = re.match(r"^detect\s+((?:[~^]?-?[\d.]*\s*){3}?)\s*(\S+)\s+(-?\d+)\s+(.+)$", inner)
    if m:
        dpos, blk, dv, inner = m.group(1).strip(), m.group(2), int(m.group(3)), m.group(4).strip()
        new_blk = _legacy_block(blk, dv)
        parts += ["if", "block", dpos, new_blk or blk]
        if new_blk is None and dv not in (-1, 0):
            note = "（数据值 %d 在新版本已无效，请把 %s 换成对应的新方块 ID 或 [方块状态]）" % (dv, blk)
    parts += ["run", inner]
    return " ".join(parts) + note


COLORS = ["white", "orange", "magenta", "light_blue", "yellow", "lime", "pink", "gray", "light_gray", "cyan",
          "purple", "blue", "brown", "green", "red", "black"]
COLOR_BLOCKS = {"wool": "wool", "concrete": "concrete", "concrete_powder": "concrete_powder", "concretepowder":
                "concrete_powder", "carpet": "carpet", "stained_glass": "stained_glass",
                "stained_glass_pane": "stained_glass_pane", "stained_hardened_clay": "terracotta",
                "shulker_box": "shulker_box"}


def _legacy_block(blk, dv):
    """旧版“方块 + 颜色数据值”换算成新 ID，如 wool 14 → red_wool；无法换算返回 None。"""
    b = blk.lower()
    if b.startswith("minecraft:"):
        b = b[len("minecraft:"):]
    if b in COLOR_BLOCKS and 0 <= dv < 16:
        return "%s_%s" % (COLORS[dv], COLOR_BLOCKS[b])
    if b in data.blocks() and dv in (-1, 0):
        return b
    return None


def _suggest(name):
    import difflib
    names = list(data.commands().keys())
    m = difflib.get_close_matches(name.lower(), names, n=3, cutoff=0.6)
    if m:
        return "你是不是想用：%s" % "、".join("/" + x for x in m)
    return None


# ---------------- execute 子命令链 ----------------

class Sub(object):
    """execute 的一个子命令：keyword（as/at/if...）、secondary（block/entity/score...）与参数。"""

    def __init__(self, keyword, args, ov_index):
        self.keyword = keyword
        self.args = args
        self.ov_index = ov_index
        self.secondary = None
        for a in args[1:]:
            if a.spec.get("name") == "secondary subcommand":
                self.secondary = a.value
        self.run = None  # run 子命令解析后的内部指令（Parsed）

    def get(self, name, default=None, nth=0):
        k = 0
        for a in self.args:
            if a.spec.get("name") == name:
                if k == nth:
                    return a.value
                k += 1
        return default

    def __repr__(self):
        return "%s(%s)" % (self.keyword, " ".join(a.text for a in self.args[1:]))


def _parse_execute(line, rd, cname, cdef, depth):
    ovs = active_overloads(cdef)
    chain = []
    warnings = []
    errors = []
    while True:
        if rd.at_end():
            if chain and chain[-1].keyword in ("if", "unless"):
                break
            hint = _legacy_hint(cname, cdef, Reader(line, rd.pos)) if not chain else None
            raise CommandError(syntax_message(line, rd.error("execute 缺少子命令")), hint=hint)
        kw, ks = Reader(line, rd.pos).read_word()
        cands = [(i, o) for i, o in ovs if kw.lower() in [v.lower() for v in o["params"][0].get("values", [])]]
        if not cands:
            err = ParseError(ks, ks + len(kw), "未知的 execute 子命令“%s”（可用：as at in positioned rotated "
                                               "facing align anchored if unless run）" % kw)
            hint = _legacy_hint(cname, cdef, Reader(line, ks)) if not chain else None
            raise CommandError(syntax_message(line, err), hint=hint or err.reason, start=err.start, end=err.end)
        best = None
        matched = None
        for idx, ov in cands:
            try:
                args, rd2, warns, stop = try_overload(rd, ov, stop_kinds=("chained",))
            except ParseError as e:
                if best is None or e.start > best.start:
                    best = e
                continue
            if stop is None and not rd2.at_end():
                continue
            if stop is not None and not rd2.at_end():
                nxt, ns = Reader(line, rd2.pos).read_word()
                if nxt.lower() not in EXECUTE_KEYWORDS:
                    e = ParseError(ns, ns + len(nxt), "此处应为 execute 子命令或行尾")
                    if best is None or e.start > best.start:
                        best = e
                    continue
            # 多个重载都能接上时，取吃掉文本最多的（例如带方块状态的 if block）
            if matched is None or rd2.pos > matched[3].pos:
                matched = (idx, ov, args, rd2, warns, stop)
        if matched is None:
            raise CommandError(syntax_message(line, best), hint=best.reason, start=best.start, end=best.end)
        idx, ov, args, rd2, warns, stop = matched
        args[0].value = kw.lower()
        sub = Sub(kw.lower(), args, idx)
        warnings.extend(warns)
        e2, w2 = validate.check_args(args)
        errors.extend(e2)
        warnings.extend(w2)
        if sub.keyword == "run":
            inner_text = sub.get("command") or ""
            if not inner_text.strip():
                raise CommandError(syntax_message(line, rd2.error("run 后缺少指令")))
            if inner_text.lstrip().startswith("/"):
                warnings.append("run 后面的指令不要加 /（模拟器按去掉 / 处理，游戏中可能报错）")
            off = line.find(inner_text, args[-1].start)
            try:
                sub.run = parse_command(inner_text, depth + 1)
            except CommandError as ce:
                hint = ce.hint
                msg = ce.message
                if ce.start is not None:
                    s, e = ce.start + off, ce.end + off
                    msg = data.fmt("commands.generic.syntax", line[:s], line[s:e], line[e:]) \
                        if "语法错误" in ce.message else ce.message
                raise CommandError(msg, hint=hint, start=ce.start, end=ce.end)
            chain.append(sub)
            break
        chain.append(sub)
        rd = rd2
        if stop is None:
            break
    res = Parsed(cname, cdef, None, [], line)
    res.chain = chain
    res.warnings = warnings
    res.errors = errors
    if chain and chain[-1].run is not None:
        res.errors.extend(chain[-1].run.errors)
        res.warnings.extend(chain[-1].run.warnings)
    return res


def describe_overload(cname, ov):
    parts = ["/" + cname]
    for p in ov["params"]:
        k = p["kind"]
        if k == "literal":
            t = p["value"]
            parts.append("[%s]" % t if p["optional"] else t)
            continue
        if k == "enum" and p.get("values"):
            t = "|".join(p["values"])
            parts.append("[%s]" % t if p["optional"] else t)
            continue
        label = {"target_player": "target", "target_actor": "target", "wildcard_target": "target|*",
                 "position_int": "x y z", "position_float": "x y z", "relative_float": "value",
                 "int_postfix": "int%s" % (p.get("postfix") or ""), "chained": "execute 子命令…",
                 "block_states": "方块状态", "wildcard_int": "int|*", "int_range": "范围",
                 "command": "指令"}.get(k)
        if label is None:
            label = p.get("enum") or k
        s = "%s: %s" % (p["name"], label)
        parts.append("[%s]" % s if p["optional"] else "<%s>" % s)
    return " ".join(parts)
