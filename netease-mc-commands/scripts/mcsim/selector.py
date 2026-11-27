# -*- coding: utf-8 -*-
"""目标选择器：解析与求值（Bedrock 规则）。"""
import math
import re

from .reader import ParseError, read_coord, Reader, parse_int_range, WORD_END, UnsupportedSimulationError
from . import data

KINDS = ("@p", "@a", "@r", "@e", "@n", "@s", "@initiator", "@c", "@v")
NUM_ARGS = {"x", "y", "z", "dx", "dy", "dz", "r", "rm", "rx", "rxm", "ry", "rym"}
INT_ARGS = {"c", "l", "lm"}
STR_ARGS = {"name", "tag", "type", "family", "m"}
OBJ_ARGS = {"scores", "hasitem", "haspermission", "has_property"}
ALL_ARGS = NUM_ARGS | INT_ARGS | STR_ARGS | OBJ_ARGS
GAMEMODES = {"0": "survival", "s": "survival", "survival": "survival", "1": "creative", "c": "creative",
             "creative": "creative", "2": "adventure", "a": "adventure", "adventure": "adventure",
             "5": "default", "d": "default", "default": "default", "6": "spectator", "spectator": "spectator"}


class Selector(object):
    def __init__(self, kind, text, name=None):
        self.kind = kind          # '@a' 等，或 'name'（玩家名）、'*'（通配）
        self.text = text          # 原文
        self.name = name
        self.args = []            # [(key, value, negated)]
        self.scores = []          # [(记分项, IntRange)]；同一记分项写多次时全部保留，按交集匹配
        self.hasitem = []         # [dict]
        self.haspermission = {}
        self.has_property = {}

    def get(self, key):
        for k, v, n in self.args:
            if k == key and not n:
                return v
        return None

    def all(self, key):
        return [(v, n) for k, v, n in self.args if k == key]

    def __repr__(self):
        return self.text


def _split_top(s):
    """按顶层逗号切分（忽略 {} [] 和引号内的逗号）。"""
    parts, cur, depth, q = [], [], 0, False
    for ch in s:
        if ch == '"':
            q = not q
        if not q and ch in "{[":
            depth += 1
        elif not q and ch in "}]":
            depth -= 1
        if ch == "," and depth == 0 and not q:
            parts.append("".join(cur))
            cur = []
        else:
            cur.append(ch)
    if "".join(cur).strip():
        parts.append("".join(cur))
    return parts


def _unquote(v):
    v = v.strip()
    if len(v) >= 2 and v[0] == '"' and v[-1] == '"':
        return v[1:-1]
    return v


def read_selector(rd, allow_wildcard=False):
    rd.skip_ws()
    s = rd.pos
    if rd.peek() == "@":
        m = re.match(r"@(initiator|[parenscv])", rd.text[rd.pos:])
        if not m:
            raise rd.error("未知的选择器类型", span=rd.word_span())
        kind = "@" + m.group(1)
        if kind in ("@c", "@v"):
            raise ParseError(rd.pos, rd.pos + 2, "%s 是教育版代理机器人（Agent）专用选择器，普通世界不可用" % kind,
                             "commands.generic.invalidAgentType")
        rd.pos += len(m.group(0))
        sel = Selector(kind, None)
        # 允许 @e [type=x]？Bedrock 要求紧贴；这里允许紧贴或中间无空格
        if rd.peek() == "[":
            raw, astart = rd.read_balanced("[", "]")
            _parse_args(sel, raw[1:-1], astart + 1)
        if not rd.eof() and rd.peek() not in WORD_END:
            raise rd.error("选择器后存在多余字符")
        sel.text = rd.text[s:rd.pos]
        return sel
    if rd.peek() == "*" and allow_wildcard:
        rd.pos += 1
        if not rd.eof() and rd.peek() not in WORD_END:
            raise rd.error("“*”后存在多余字符")
        return Selector("*", "*")
    name, ns = rd.read_string()
    if not name:
        raise rd.error("应为目标")
    if re.match(r"^[～＾＠~^]", name):
        raise ParseError(ns, ns + len(name), "此处应为目标（选择器或玩家名），而不是坐标或全角符号“%s”" % name)
    if name.startswith("@"):
        raise ParseError(ns, ns + len(name), "未知的选择器类型")
    return Selector("name", rd.text[ns:rd.pos], name=name)


JAVA_HINTS = {
    "distance": "基岩版用 r（最大半径）/ rm（最小半径），如 @e[r=10] 或 @e[rm=5,r=10]",
    "limit": "基岩版用 c，如 @e[c=1]；负数表示从最远开始",
    "sort": "基岩版没有 sort，c 为正按最近排序、为负按最远排序；随机用 @r",
    "gamemode": "基岩版用 m，如 @a[m=c] 或 @a[m=!survival]",
    "level": "基岩版用 l（上限）/ lm（下限），如 @a[lm=10]",
    "x_rotation": "基岩版用 rx（上限）/ rxm（下限）",
    "y_rotation": "基岩版用 ry（上限）/ rym（下限）",
    "nbt": "基岩版选择器不支持 nbt，可改用 tag、scores、hasitem、has_property",
    "team": "基岩版没有队伍（team），可用 tag 或记分板代替",
    "predicate": "基岩版没有 predicate",
    "advancements": "基岩版没有进度（advancements）",
}


def _split_top_pos(s):
    """按顶层逗号切分，返回 [(片段, 片段在 s 中的偏移)]。"""
    parts, start, depth, q = [], 0, 0, False
    for i, ch in enumerate(s):
        if ch == '"':
            q = not q
        if not q and ch in "{[":
            depth += 1
        elif not q and ch in "}]":
            depth -= 1
        if ch == "," and depth == 0 and not q:
            parts.append((s[start:i], start))
            start = i + 1
    if s[start:].strip():
        parts.append((s[start:], start))
    return parts


def _parse_args(sel, inner, base):
    seen = {}
    for part, off in _split_top_pos(inner):
        if not part.strip():
            continue
        lead = len(part) - len(part.lstrip())
        ps = base + off + lead
        pe = base + off + len(part.rstrip())

        def err(msg, key=None, args=()):
            return ParseError(ps, pe, msg, key, args)

        m = re.match(r"^\s*([A-Za-z_]+)\s*=\s*(.*?)\s*$", part, re.S)
        if not m:
            raise err("选择器参数格式错误：%s（应为 参数=值）" % part.strip())
        key, val = m.group(1), m.group(2)
        if key not in ALL_ARGS:
            hint = JAVA_HINTS.get(key)
            if hint is None and re.match(r"^score_\w+?(_min)?$", key):
                hint = "旧版写法 score_X / score_X_min 已废弃，基岩版用 scores={X=最小..最大}"
            raise err("未知的选择器参数“%s”%s" % (key, ("：" + hint) if hint else ""),
                      None if hint else "commands.generic.invalidType")
        neg = False
        if key in STR_ARGS and val.startswith("!"):
            neg = True
            val = val[1:].strip()
        if key in NUM_ARGS:
            if key in ("x", "y", "z"):
                rd = Reader(val)
                try:
                    c = read_coord(rd, allow_local=False)
                except ParseError:
                    raise err("选择器参数 %s 的值无效：%s" % (key, val))
                if not rd.eof():
                    raise err("选择器参数 %s 的值无效：%s" % (key, val))
                v = c
            else:
                try:
                    v = float(val)
                except ValueError:
                    raise err("选择器参数 %s 需要数字：%s" % (key, val), "commands.generic.num.invalid", (val,))
                if key in ("r", "rm") and v < 0:
                    raise err("半径不能为负数", "commands.generic.radiusNegative")
        elif key in INT_ARGS:
            if not re.match(r"^[+-]?\d+$", val):
                raise err("选择器参数 %s 需要整数：%s" % (key, val), "commands.generic.num.invalid", (val,))
            v = int(val)
        elif key == "scores":
            if not (val.startswith("{") and val.endswith("}")):
                raise err("scores 需要 {记分项=范围,...}")
            for sp in _split_top(val[1:-1]):
                mm = re.match(r"^\s*(\"[^\"]*\"|[^=\s]+)\s*=\s*(.+?)\s*$", sp)
                if not mm:
                    raise err("scores 格式错误：%s" % sp)
                try:
                    sel.scores.append((_unquote(mm.group(1)), parse_int_range(mm.group(2), ps)))
                except ParseError:
                    raise err("scores 中“%s”的范围“%s”无效（只能是整数范围，如 5、1..10、5..、!0）"
                              % (_unquote(mm.group(1)), mm.group(2)))
            v = val
        elif key == "hasitem":
            objs = []
            if val.startswith("["):
                for sp in _split_top(val[1:-1]):
                    objs.append(sp.strip())
            else:
                objs.append(val)
            for o in objs:
                if not (o.startswith("{") and o.endswith("}")):
                    raise err("hasitem 需要 {item=...}")
                d = {}
                for sp in _split_top(o[1:-1]):
                    mm = re.match(r"^\s*(\w+)\s*=\s*(.+?)\s*$", sp)
                    if not mm:
                        raise err("hasitem 格式错误：%s" % sp)
                    k2, v2 = mm.group(1), _unquote(mm.group(2))
                    if k2 not in ("item", "quantity", "location", "slot", "data"):
                        raise err("hasitem 不支持的键：%s（可用 item quantity location slot data）" % k2)
                    try:
                        if k2 in ("quantity", "slot"):
                            d[k2] = parse_int_range(v2, ps)
                        elif k2 == "data":
                            d[k2] = int(v2)
                        else:
                            d[k2] = v2
                    except (ParseError, ValueError):
                        key2 = {"quantity": "commands.hasitem.fail.invalidQuantity",
                                "slot": "commands.hasitem.fail.invalidSlot",
                                "data": "commands.hasitem.fail.invalidData"}.get(k2)
                        raise err("hasitem 中 %s 的值“%s”无效" % (k2, v2), key2)
                if "item" not in d:
                    raise err("hasitem 必须包含 item", "commands.hasitem.fail.noItem")
                if "slot" in d and "location" not in d:
                    # 游戏中会报错（commands.hasitem.fail.slotNoLocation）：slot 必须与 location 一起写
                    raise err("hasitem 写了 slot 却没写 location，例如应写成 "
                              "{item=snowball,location=slot.hotbar,slot=8}", "commands.hasitem.fail.slotNoLocation")
                sel.hasitem.append(d)
            v = val
        elif key == "haspermission":
            for sp in _split_top(val.strip("{}")):
                mm = re.match(r"^\s*(\w+)\s*=\s*(enabled|disabled)\s*$", sp)
                if not mm:
                    raise err("haspermission 格式错误：%s（值只能是 enabled/disabled）" % sp)
                sel.haspermission[mm.group(1)] = mm.group(2)
            v = val
        elif key == "has_property":
            for sp in _split_top(val.strip("{}")):
                mm = re.match(r"^\s*(\S+?)\s*=\s*(.+?)\s*$", sp)
                if mm:
                    sel.has_property[mm.group(1)] = mm.group(2)
            v = val
        else:
            v = _unquote(val)
            if key == "m" and v.lower() not in GAMEMODES:
                raise err("无效的游戏模式：%s" % v)
            if key == "type":
                if not re.match(r"^[A-Za-z0-9_.:\-]+$", v):
                    raise err("实体类型“%s”无效" % v, "commands.generic.entity.invalidType", (v,))
                short = data.strip_ns(v)
                custom = ":" in v and not v.lower().startswith("minecraft:")
                if short not in data.entities() and short != "player":
                    if custom:
                        sel.unknown_types = getattr(sel, "unknown_types", []) + [v]
                    else:
                        raise err("实体类型“%s”无效" % v, "commands.generic.entity.invalidType", (v,))
        # 重复参数检查（tag/family 可重复；type/name 仅可重复取反形式）
        if key not in ("tag", "family") and not (key in ("type", "name") and neg):
            if key in seen:
                raise err("重复的 %s 选择器参数" % key, "commands.generic.duplicateSelectorArgument", (key,))
            seen[key] = True
        sel.args.append((key, v, neg))
    for lo, hi in (("rm", "r"), ("lm", "l"), ("rxm", "rx"), ("rym", "ry")):
        a, b = sel.get(lo), sel.get(hi)
        if a is not None and b is not None and a > b:
            raise ParseError(base, base + len(inner), "%s 不能大于 %s" % (lo, hi), "commands.generic.radiusError")


# ---------------- 求值 ----------------

def _dist2(a, b):
    return (a[0] - b[0]) ** 2 + (a[1] - b[1]) ** 2 + (a[2] - b[2]) ** 2


def _resolve_coord(c, base):
    if c is None:
        return base
    return base + c.value if c.kind == "rel" else c.value


def select(sel, ctx, player_only=False):
    """返回匹配的实体列表（按 Bedrock 规则排序与截断）。名字形式匹配同名玩家。"""
    world = ctx.world
    if sel.kind == "*":
        return [e for e in world.entities if e.is_player]
    if sel.kind == "name":
        return [e for e in world.entities if e.is_player and e.name == sel.name]
    if sel.kind == "@s":
        cands = [ctx.executor] if ctx.executor is not None else []
    elif sel.kind == "@r" and any(not n for v, n in sel.all("type")):
        cands = [e for e in world.entities if e.alive]      # @r 加 type= 时可以随机选非玩家实体
    elif sel.kind in ("@a", "@p", "@r"):
        cands = [e for e in world.entities if e.is_player]
    elif sel.kind == "@initiator":
        cands = [ctx.initiator] if getattr(ctx, "initiator", None) is not None else []
    else:  # @e @n @c @v（@n 为最近的存活实体，下面按 c=1 处理）
        cands = [e for e in world.entities if e.alive]
    if sel.kind in ("@p",):
        cands = [e for e in cands if e.alive]
    if sel.kind == "@r" and not sel.all("type"):
        cands = [e for e in cands if e.is_player]
    if sel.has_property and getattr(world, "strict", False):
        raise UnsupportedSimulationError("选择器 has_property 只检查了格式，实体属性筛选没有建模")
    base = list(ctx.pos)
    base = [_resolve_coord(sel.get("x"), base[0]), _resolve_coord(sel.get("y"), base[1]),
            _resolve_coord(sel.get("z"), base[2])]
    positional = any(sel.get(k) is not None for k in ("x", "y", "z", "r", "rm", "dx", "dy", "dz")) or \
        sel.kind in ("@p", "@n") or sel.get("c") is not None
    out = []
    for e in cands:
        if positional and e.dim != ctx.dim and sel.kind != "@s":
            continue
        if not _match(e, sel, ctx, base):
            continue
        out.append(e)
    c = sel.get("c")
    if sel.kind == "@r":
        world.rng.shuffle(out)
        n = c if c is not None else 1
        return out[:abs(n)]
    if sel.kind in ("@p", "@n") or c is not None:
        out.sort(key=lambda e: _dist2(e.pos, base), reverse=(c is not None and c < 0))
        n = c if c is not None else 1
        return out[:abs(n)]
    return out


def _match(e, sel, ctx, base):
    r, rm = sel.get("r"), sel.get("rm")
    if r is not None or rm is not None:
        d = math.sqrt(_dist2(e.pos, base))
        if r is not None and d > r:
            return False
        if rm is not None and d < rm:
            return False
    dx, dy, dz = sel.get("dx"), sel.get("dy"), sel.get("dz")
    if dx is not None or dy is not None or dz is not None:
        # 体积选择：实体碰撞箱与 [基准, 基准+d+1) 的长方体相交即选中
        w_, h_ = e.hitbox()
        ebox = ((e.pos[0] - w_ / 2, e.pos[0] + w_ / 2), (e.pos[1], e.pos[1] + h_), (e.pos[2] - w_ / 2, e.pos[2] + w_ / 2))
        for axis, dv in enumerate((dx, dy, dz)):
            dv = dv or 0.0
            b0 = math.floor(base[axis])
            lo = min(b0, b0 + dv)
            hi = max(b0, b0 + dv) + 1
            if ebox[axis][1] <= lo or ebox[axis][0] >= hi:
                return False
    for v, neg in sel.all("type"):
        t = data.strip_ns(v)
        if (e.type == t) == neg:
            return False
    for v, neg in sel.all("name"):
        if (e.display_name() == v) == neg:
            return False
    for v, neg in sel.all("tag"):
        if v == "":
            has = bool(e.tags)
            if has != neg:  # tag= 表示没有任何标签；tag=! 表示至少有一个
                return False
            continue
        if (v in e.tags) == neg:
            return False
    for v, neg in sel.all("family"):
        if (v in e.families()) == neg:
            return False
    for v, neg in sel.all("m"):
        if not e.is_player:
            return False
        gm = GAMEMODES[str(v).lower()]
        if (e.gamemode == gm) == neg:
            return False
    lv, lm = sel.get("l"), sel.get("lm")
    if lv is not None or lm is not None:
        if not e.is_player:
            return False
        if lv is not None and e.xp_level > lv:
            return False
        if lm is not None and e.xp_level < lm:
            return False
    for k_lo, k_hi, idx in (("rxm", "rx", 1), ("rym", "ry", 0)):
        lo, hi = sel.get(k_lo), sel.get(k_hi)
        if lo is not None and e.rot[idx] < lo:
            return False
        if hi is not None and e.rot[idx] > hi:
            return False
    for obj, rng in sel.scores:
        v = ctx.world.scoreboard.get(obj, ctx.world.holder_of(e))
        if v is None or not rng.test(v):
            return False
    for req in sel.hasitem:
        if not e.has_item(req):
            return False
    for k, v in sel.haspermission.items():
        if not e.is_player or e.input_permissions.get(k, "enabled") != v:
            return False
    return True
