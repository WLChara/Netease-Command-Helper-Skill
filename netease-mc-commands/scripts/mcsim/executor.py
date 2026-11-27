# -*- coding: utf-8 -*-
"""指令执行：在虚拟世界中模拟各指令的效果，输出与游戏一致的中文反馈。"""
import math
import re

from . import data
from .parser import parse_command, CommandError, Parsed, _legacy_block
from .reader import UnsupportedSimulationError
from .reader import Position, Coord, Reader, ParseError
from .selector import select, read_selector, GAMEMODES
from .validate import check_block, check_rawtext
from .world import (ItemStack, GM_NAMES, ARMOR_SLOTS, local_to_world, look_rotation, fmt_block)

ORIGIN_PERMS = {"player": 4, "op": 1, "commandblock": 1, "function": 2, "server": 4}
TIME_SPEC = {"sunrise": 23000, "day": 1000, "noon": 6000, "sunset": 12000, "night": 13000, "midnight": 18000}


class Context(object):
    __slots__ = ("world", "executor", "pos", "rot", "dim", "anchor", "perm", "origin", "depth", "initiator",
                 "func_counter")

    def __init__(self, world, executor=None, pos=(0.0, 0.0, 0.0), rot=(0.0, 0.0), dim="overworld",
                 perm=4, origin="player", anchor="feet"):
        self.world = world
        self.executor = executor
        self.pos = [float(pos[0]), float(pos[1]), float(pos[2])]
        self.rot = [float(rot[0]), float(rot[1])]
        self.dim = dim
        self.anchor = anchor
        self.perm = perm
        self.origin = origin
        self.depth = 0
        self.initiator = None
        self.func_counter = [0]

    def fork(self, **kw):
        c = Context(self.world, self.executor, self.pos, self.rot, self.dim, self.perm, self.origin, self.anchor)
        c.depth = self.depth
        c.initiator = self.initiator
        c.func_counter = self.func_counter
        for k, v in kw.items():
            setattr(c, k, v)
        return c

    @staticmethod
    def of_entity(world, e, perm=4, origin="player"):
        return Context(world, e, e.pos, e.rot, e.dim, perm, origin)


class Result(object):
    def __init__(self, count=0, messages=None):
        self.count = count
        self.messages = messages or []   # [(ok, text)]

    @property
    def ok(self):
        return self.count > 0

    def add(self, ok, text):
        self.messages.append((ok, text))
        return self

    def merge(self, other):
        self.count += other.count
        self.messages.extend(other.messages)
        return self


def fail(text):
    return Result(0, [(False, text)])


def success(text, count=1):
    return Result(count, [(True, text)] if text else [])


class ExecError(Exception):
    pass


def strict_stop(ctx, reason):
    """--strict 模式下遇到没有可靠模型的行为，停止整个验证（sim.py 返回 2）。"""
    if getattr(ctx.world, "strict", False):
        raise UnsupportedSimulationError(reason)


def legacy_block(ctx, name, data_value):
    """旧颜色方块 + 数据值（如 wool 14）：中国版仍保留数据值参数，但旧方块名是否可用未实测。
    普通模式按颜色换算成新 ID 继续模拟，--strict 模式停止。"""
    if name in data.blocks():
        return name
    new = _legacy_block(name, data_value if isinstance(data_value, int) else 0)
    if new is None or new == name:
        return name
    strict_stop(ctx, "旧方块名 %s（数据值 %s）在网易版能否使用未实测" % (name, data_value))
    ctx.world.change("note", "旧方块名 %s %s 按颜色换算为 %s 模拟（推测，未实测）" % (name, data_value, new))
    return new


# ---------------- 坐标与目标 ----------------

def resolve_vec(pos, ctx, center=False):
    if pos.local:
        base = list(ctx.pos)
        if ctx.anchor == "eyes" and ctx.executor is not None:
            base[1] += ctx.executor.eye_height()
        return local_to_world(base, ctx.rot, pos.x.value, pos.y.value, pos.z.value)
    out = []
    for i, c in enumerate((pos.x, pos.y, pos.z)):
        if c.kind == "rel":
            out.append(ctx.pos[i] + c.value)
        else:
            v = c.value
            if center and i != 1 and float(v).is_integer():
                v += 0.5
            out.append(v)
    return out


def block_pos(pos, ctx):
    v = resolve_vec(pos, ctx)
    return [int(math.floor(x)) for x in v]


def resolve_rot(c, base):
    if c is None:
        return base
    return base + c.value if c.kind == "rel" else c.value


def targets(sel, ctx, player_only=False, need=True):
    ents = select(sel, ctx, player_only)
    if player_only:
        for e in ents:
            if not e.is_player:
                raise ExecError(data.fmt("commands.generic.targetNotPlayer"))
    if need and not ents:
        if sel.kind == "name":
            raise ExecError(data.fmt("commands.generic.player.notFound"))
        raise ExecError(data.fmt("commands.generic.noTargetMatch"))
    return ents


def names(ents):
    return ", ".join(e.display_name() for e in ents)


def default_self(p, name, ctx, player_only=False):
    sel = p.get(name)
    if sel is None:
        if ctx.executor is None:
            raise ExecError(data.fmt("commands.generic.noTargetMatch"))
        if player_only and not ctx.executor.is_player:
            raise ExecError(data.fmt("commands.generic.targetNotPlayer"))
        return [ctx.executor]
    return targets(sel, ctx, player_only)


def holders(sel, ctx, obj=None):
    """记分板持有者：选择器 → 实体；名字 → 玩家或假名；* → 该目标中所有已跟踪者。"""
    w = ctx.world
    if sel.kind == "*":
        if obj is not None:
            return list(w.scoreboard.scores.get(obj, {}).keys())
        hs = set()
        for sc in w.scoreboard.scores.values():
            hs.update(sc.keys())
        return sorted(hs)
    if sel.kind == "name":
        return [w.fake_holder(sel.name)]
    return [w.holder_of(e) for e in targets(sel, ctx)]


def item_zh(i):
    return (data.items().get(i) or {}).get("zh") or i


def effect_zh(i):
    return (data.effects().get(i) or {}).get("zh") or i


def to_bool(v):
    return v is True or str(v).lower() == "true"


# ---------------- 文本 ----------------

SEL_IN_TEXT = re.compile(r"@(?:initiator|[parescv])(?:\[[^\]]*\])?")


def expand_message(text, ctx):
    def rep(m):
        try:
            sel = read_selector(Reader(m.group(0)))
            return names(select(sel, ctx))
        except (ParseError, ExecError):
            return m.group(0)
    return SEL_IN_TEXT.sub(rep, text)


_POS_ARG = re.compile(r"%([1-9])")


def format_translate(template, args, notes=None):
    """按基岩版规则填充 translate 模板（指令里写的 %% 先还原为 %）。

    - %s：从左到右依次取 with 中的参数；Java 风格的 %1$s 也接受。
    - %1～%9：位置参数，取“尚未被 %s 取走的参数”中的第 N 个（没有 %s 时就是 with 的第 N 项）。
    - 按分数选文本：模板 "%%%%s"（还原后为 "%%s"）里，%s 先换成第一项（分数），与前面的 % 组成 "%N"，
      再按位置参数取剩余参数的第 N 项，即“分数为 N 时显示分数后面的第 N 项”。
      这个模型与 Bedrock Wiki（Raw Text > Conditional Rawtext With translate / Ordering with %%#）的
      三个示例一致；分数为 0、负数、缺失、≥10 或超出选项数时的游戏表现未经验证，记入 notes。
    """
    text = template.replace("%%", "%")
    for i, a in enumerate(args):
        text = text.replace("%%%d$s" % (i + 1), a)
    out, used, i = [], 0, 0
    while i < len(text):
        if text.startswith("%s", i) and used < len(args):
            a = args[used]
            if out and out[-1] == "%" and notes is not None:     # “按分数选文本”技巧
                rest_n = len(args) - used - 1
                if not (a.isdigit() and 1 <= int(a) <= min(9, rest_n)):
                    notes.append("translate 按分数选文本：读到的分数是 %s（共 %d 个选项），只有 1～%d 有确定的显示，"
                                 "游戏中实际显示什么未知" % (a or "空（没有分数）", rest_n, min(9, rest_n)))
            out.append(a)
            used += 1
            i += 2
        else:
            out.append(text[i])
            i += 1
    text = "".join(out)
    rest = args[used:]

    def rep(m):
        n = int(m.group(1))
        return rest[n - 1] if n <= len(rest) else m.group(0)
    return _POS_ARG.sub(rep, text)


def render_rawtext(obj, ctx, viewer=None, notes=None):
    if isinstance(obj, str):
        return obj
    if isinstance(obj, list):
        return "".join(render_rawtext(x, ctx, viewer, notes) for x in obj)
    if not isinstance(obj, dict):
        return str(obj)
    if "rawtext" in obj:
        return render_rawtext(obj["rawtext"], ctx, viewer, notes)
    if "text" in obj:
        return str(obj["text"])
    if "selector" in obj:
        try:
            sel = read_selector(Reader(obj["selector"]))
            return names(select(sel, ctx))
        except (ParseError, ExecError):
            return ""
    if "score" in obj:
        sc = obj["score"]
        name = sc.get("name", "")
        o = sc.get("objective", "")
        w = ctx.world
        if name == "*" and viewer is not None:
            hs = [w.holder_of(viewer)]
        else:
            try:
                sel = read_selector(Reader(name))
                hs = [w.fake_holder(sel.name)] if sel.kind == "name" else [w.holder_of(e) for e in select(sel, ctx)]
            except ParseError:
                hs = [w.fake_holder(name)]
        vals = [w.scoreboard.get(o, h) for h in hs]
        return ", ".join(str(v) for v in vals if v is not None)
    if "translate" in obj:
        key = obj["translate"]
        args = obj.get("with", [])
        if isinstance(args, dict):
            args = [render_rawtext(x, ctx, viewer, notes) for x in args.get("rawtext", [])]
        else:
            args = [str(a) for a in args]
        return format_translate(data.messages().get(key, key), args, notes)
    return ""


def rawtext_notes_result(res, notes):
    """把渲染 rawtext 时收集到的提示（去重）附加到指令结果上。"""
    for n in dict.fromkeys(notes):
        res.add(True, "⚠ " + n)
    return res


# 校验函数见 validate.py（方块状态、物品组件、rawtext）


# ---------------- 主入口 ----------------

def run_line(line, ctx):
    """解析并执行一条指令。返回 (Result, Parsed|None, warnings)。"""
    try:
        p = parse_command(line)
    except CommandError as e:
        r = fail(e.message)
        if e.hint:
            r.add(False, "提示：" + e.hint)
        return r, None, []
    return run_parsed(p, ctx), p, p.warnings


def availability_error(name, cdef, ctx):
    av = cdef.get("availability")
    reason = None
    if av == "education":
        reason = "这是教育版指令，网易版普通世界中不可用"
    elif av == "dedicated_server":
        reason = "这是专用服务器控制台指令，只能在服务端控制台执行"
    elif av == "debug":
        reason = "这是开发/调试用指令，普通世界中通常不可用"
    flags = set(cdef.get("flags", []))
    if not reason and ctx.origin == "commandblock" and "HiddenFromCommandBlockOrigin" in flags:
        reason = "该指令不能在命令方块中使用"
    if not reason and ctx.origin in ("player", "op") and "HiddenFromPlayerOrigin" in flags:
        reason = "该指令对玩家隐藏（仅限服务器/自动化来源）"
    perm = cdef.get("permission") or 0
    if not reason and perm > ctx.perm:
        reason = "权限不足：该指令需要权限等级 %d，当前来源（%s）只有 %d" % (perm, ctx.origin, ctx.perm)
    if reason and not (av == "dedicated_server" and ctx.origin == "server"):
        r = fail(data.fmt("commands.generic.unknown", name))
        r.add(False, "提示：" + reason)
        return r
    return None


def run_parsed(p, ctx):
    err = availability_error(p.name, p.cdef, ctx)
    if err:
        return err
    if getattr(p, "errors", None):
        r = Result()
        for m in p.errors:
            r.add(False, m)
        return r
    if p.chain is not None:
        return exec_chain(p, p.chain, 0, ctx)
    if p.cdef.get("availability") == "unconfirmed":
        strict_stop(ctx, "/%s 的可用性未确认（可能需要实验玩法）" % p.name)
    fn = HANDLERS.get(p.name)
    if fn is None:
        strict_stop(ctx, "/%s 的执行效果没有建模，只做了语法检查" % p.name)
        return success("（模拟器未实现 /%s 的执行效果，仅完成了语法检查）" % p.name, 1)
    try:
        return fn(p, ctx)
    except ExecError as e:
        return fail(str(e))


# ---------------- execute ----------------

def exec_chain(p, chain, i, ctx):
    if i >= len(chain):
        return success(data.fmt("commands.execute.trueCondition"), 1)
    sub = chain[i]
    kw = sub.keyword
    w = ctx.world
    try:
        if kw == "as":
            ents = select(sub.get("origin"), ctx)
            res = Result()
            for e in ents:
                res.merge(exec_chain(p, chain, i + 1, ctx.fork(executor=e)))
            if not ents:
                res.add(False, data.fmt("commands.generic.noTargetMatch"))
            return res
        if kw == "at":
            ents = select(sub.get("origin"), ctx)
            res = Result()
            for e in ents:
                res.merge(exec_chain(p, chain, i + 1, ctx.fork(pos=list(e.pos), rot=list(e.rot), dim=e.dim)))
            if not ents:
                res.add(False, data.fmt("commands.generic.noTargetMatch"))
            return res
        if kw == "in":
            return exec_chain(p, chain, i + 1, ctx.fork(dim=sub.get("dimension")))
        if kw == "positioned":
            if sub.secondary == "as":
                ents = select(sub.get("origin"), ctx)
                res = Result()
                for e in ents:
                    res.merge(exec_chain(p, chain, i + 1, ctx.fork(pos=list(e.pos), anchor="feet")))
                if not ents:
                    res.add(False, data.fmt("commands.generic.noTargetMatch"))
                return res
            return exec_chain(p, chain, i + 1, ctx.fork(pos=resolve_vec(sub.get("position"), ctx), anchor="feet"))
        if kw == "rotated":
            if sub.secondary == "as":
                ents = select(sub.get("origin"), ctx)
                res = Result()
                for e in ents:
                    res.merge(exec_chain(p, chain, i + 1, ctx.fork(rot=list(e.rot))))
                return res
            rot = [resolve_rot(sub.get("yaw"), ctx.rot[0]), resolve_rot(sub.get("pitch"), ctx.rot[1])]
            return exec_chain(p, chain, i + 1, ctx.fork(rot=rot))
        if kw == "facing":
            src = list(ctx.pos)
            if ctx.anchor == "eyes" and ctx.executor is not None:
                src[1] += ctx.executor.eye_height()
            if sub.secondary == "entity":
                ents = select(sub.get("origin"), ctx)
                res = Result()
                for e in ents:
                    dst = list(e.pos)
                    if sub.get("anchor") == "eyes":
                        dst[1] += e.eye_height()
                    res.merge(exec_chain(p, chain, i + 1, ctx.fork(rot=look_rotation(src, dst))))
                return res
            dst = resolve_vec(sub.get("position"), ctx)
            return exec_chain(p, chain, i + 1, ctx.fork(rot=look_rotation(src, dst)))
        if kw == "align":
            axes = sub.get("axes") or ""
            if not axes or any(c not in "xyz" for c in axes) or len(set(axes)) != len(axes):
                return fail(data.fmt("commands.execute.align.invalidInput"))
            pos = list(ctx.pos)
            for c in axes:
                k = "xyz".index(c)
                pos[k] = math.floor(pos[k])
            return exec_chain(p, chain, i + 1, ctx.fork(pos=pos))
        if kw == "anchored":
            return exec_chain(p, chain, i + 1, ctx.fork(anchor=sub.get("anchored")))
        if kw in ("if", "unless"):
            ok, count = eval_condition(sub, ctx)
            passed = ok if kw == "if" else not ok
            if not passed:
                return fail(data.fmt("commands.execute.falseCondition", kw, sub.secondary))
            if i + 1 >= len(chain):
                if kw == "if" and sub.secondary in ("entity", "blocks"):
                    return success(data.fmt("commands.execute.trueConditionWithCount", count), max(count, 1))
                return success(data.fmt("commands.execute.trueCondition"), 1)
            return exec_chain(p, chain, i + 1, ctx)
        if kw == "run":
            if ctx.depth > 64:
                return fail("execute 嵌套过深")
            c2 = ctx.fork()
            c2.depth = ctx.depth + 1
            return run_parsed(sub.run, c2)
    except ExecError as e:
        return fail(str(e))
    return fail("未知的 execute 子命令 %s" % kw)


def eval_condition(sub, ctx):
    w = ctx.world
    sec = sub.secondary
    if sec == "entity":
        ents = select(sub.get("target"), ctx)
        return bool(ents), len(ents)
    if sec == "block":
        x, y, z = block_pos(sub.get("position"), ctx)
        name = legacy_block(ctx, data.strip_ns(sub.get("block")), sub.get("data"))
        cur, st = w.get_block(ctx.dim, x, y, z)
        if cur != name:
            return False, 0
        want = sub.get("blockStates") or {}
        for k, v in want.items():
            if st.get(k) != v:
                return False, 0
        return True, 1
    if sec == "blocks":
        b = block_pos(sub.get("begin"), ctx)
        e = block_pos(sub.get("end"), ctx)
        d = block_pos(sub.get("destination"), ctx)
        mode = sub.get("scan mode") or "all"
        lo = [min(b[k], e[k]) for k in range(3)]
        hi = [max(b[k], e[k]) for k in range(3)]
        n = 0
        for x in range(lo[0], hi[0] + 1):
            for y in range(lo[1], hi[1] + 1):
                for z in range(lo[2], hi[2] + 1):
                    src = w.get_block(ctx.dim, x, y, z)
                    if mode == "masked" and src[0] == "air":
                        continue
                    dst = w.get_block(ctx.dim, d[0] + x - lo[0], d[1] + y - lo[1], d[2] + z - lo[2])
                    if src != dst:
                        return False, 0
                    n += 1
        return True, n
    if sec == "score":
        tsel = sub.get("target")
        obj = sub.get("objective")
        if obj not in w.scoreboard.objectives:
            raise ExecError(data.fmt("commands.execute.ifUnlessScore.objectiveNotFound", obj))
        th = holders(tsel, ctx, obj)
        if len(th) != 1:
            if not th:
                return False, 0
            raise ExecError(data.fmt("commands.execute.ifUnlessScore.targets.tooMany", len(th)))
        tv = w.scoreboard.get(obj, th[0])
        if tv is None:
            return False, 0
        rng = sub.get("range")
        if rng is not None:
            return rng.test(tv), 1
        op = sub.get("operation")
        ssel = sub.get("source")
        sobj = sub.get("objective", nth=1)
        if sobj not in w.scoreboard.objectives:
            raise ExecError(data.fmt("commands.execute.ifUnlessScore.objectiveNotFound", sobj))
        sh = holders(ssel, ctx, sobj)
        if len(sh) != 1:
            if not sh:
                return False, 0
            raise ExecError(data.fmt("commands.execute.ifUnlessScore.targets.tooMany", len(sh)))
        sv = w.scoreboard.get(sobj, sh[0])
        if sv is None:
            return False, 0
        return {"<": tv < sv, "<=": tv <= sv, "=": tv == sv, ">=": tv >= sv, ">": tv > sv}[op], 1
    return False, 0


# ---------------- 各指令 ----------------

HANDLERS = {}


def handler(*names_):
    def deco(f):
        for n in names_:
            HANDLERS[n] = f
        return f
    return deco


def sender_name(ctx):
    if ctx.executor is not None:
        return ctx.executor.display_name()
    return {"commandblock": "!", "server": "Server", "function": "!"}.get(ctx.origin, "@")


@handler("say")
def _say(p, ctx):
    msg = "[%s] %s" % (sender_name(ctx), expand_message(p.get("message"), ctx))
    ctx.world.output("chat", "@a", msg)
    return success(msg)


@handler("me")
def _me(p, ctx):
    msg = "* %s %s" % (sender_name(ctx), expand_message(p.get("message"), ctx))
    ctx.world.output("chat", "@a", msg)
    return success(msg)


@handler("tell")
def _tell(p, ctx):
    ents = targets(p.get("target"), ctx, player_only=True)
    msg = expand_message(p.get("message"), ctx)
    for e in ents:
        ctx.world.output("whisper", e.name, "%s 对你悄悄地说：%s" % (sender_name(ctx), msg))
    return success("你对 %s 悄悄地说：%s" % (names(ents), msg), len(ents))


@handler("tellraw")
def _tellraw(p, ctx):
    j = p.get("raw json message")
    ents = targets(p.get("target"), ctx, player_only=True)
    notes = []
    for e in ents:
        ctx.world.output("chat", e.name, render_rawtext(j, ctx, viewer=e, notes=notes))
    return rawtext_notes_result(success(None, len(ents)), notes)


@handler("title", "titleraw")
def _title(p, ctx):
    ents = targets(p.get("player"), ctx, player_only=True)
    lits = p.literals()
    if "clear" in lits or "reset" in lits:
        for e in ents:
            ctx.world.output("title", e.name, "（%s 标题）" % ("清除" if "clear" in lits else "重置"))
        return success(data.fmt("commands.title.success"), len(ents))
    if p.has("fadeIn"):
        return success(data.fmt("commands.title.success"), len(ents))
    loc = p.get("titleLocation")
    if p.name == "titleraw":
        j = p.get("raw json titleText")
        notes = []
        for e in ents:
            ctx.world.output(loc, e.name, render_rawtext(j, ctx, viewer=e, notes=notes))
        return rawtext_notes_result(success(data.fmt("commands.title.success"), len(ents)), notes)
    else:
        text = expand_message(p.get("titleText"), ctx)
        for e in ents:
            ctx.world.output(loc, e.name, text)
    return success(data.fmt("commands.title.success"), len(ents))


@handler("give")
def _give(p, ctx):
    ents = targets(p.get("player"), ctx, player_only=True)
    item = data.strip_ns(p.get("itemName"))
    if item not in data.items():
        return fail(data.fmt("commands.give.item.notFound", item))
    amount = p.get("amount", 1)
    if amount < 1 or amount > 32767:
        return fail(data.fmt("commands.generic.num.tooBig" if amount > 32767 else "commands.generic.num.tooSmall",
                             amount, 32767 if amount > 32767 else 1))
    res = Result()
    for e in ents:
        n = e.give(ItemStack(item, amount, p.get("data", 0), p.get("components")))
        ctx.world.change("item", "%s 获得 %s×%d" % (e.label(), item, n))
        res.merge(success(data.fmt("commands.give.success", item_zh(item), amount, e.display_name())))
    return res


@handler("clear")
def _clear(p, ctx):
    ents = default_self(p, "player", ctx, player_only=True)
    item = data.strip_ns(p.get("itemName")) if p.get("itemName") else None
    dv = p.get("data", -1)
    maxc = p.get("maxCount", -1)
    res = Result()
    for e in ents:
        removed = 0
        slots = [("inv", i) for i in range(36)] + [("off", 0)] + [("armor", k) for k in list(e.armor)]
        for kind, k in slots:
            st = e.inventory[k] if kind == "inv" else (e.offhand if kind == "off" else e.armor.get(k))
            if st is None or (item and st.id != item) or (dv not in (-1, None) and st.data != dv):
                continue
            if maxc == 0:
                removed += st.count
                continue
            take = st.count if maxc in (-1, None) else min(st.count, maxc - removed)
            if take <= 0:
                break
            st.count -= take
            removed += take
            if st.count <= 0:
                if kind == "inv":
                    e.inventory[k] = None
                elif kind == "off":
                    e.offhand = None
                else:
                    e.armor.pop(k, None)
        if maxc == 0:
            res.merge(success(data.fmt("commands.clear.testing", e.display_name(), removed), 1 if removed else 0)
                      if removed else fail(data.fmt("commands.clear.failure.no.items", e.display_name())))
            continue
        if removed == 0:
            res.add(False, data.fmt("commands.clear.failure.no.items", e.display_name()))
        else:
            ctx.world.change("item", "%s 被清除 %d 个物品" % (e.label(), removed))
            res.merge(success(data.fmt("commands.clear.success", e.display_name(), removed)))
    return res


@handler("effect")
def _effect(p, ctx):
    ents = targets(p.get("player"), ctx)
    res = Result()
    if p.get("Mode") == "clear":
        eff = p.get("effect")
        for e in ents:
            if eff:
                if eff in e.effects:
                    del e.effects[eff]
                    ctx.world.change("effect", "%s 移除效果 %s" % (e.label(), eff))
                    res.merge(success(data.fmt("commands.effect.success.removed", effect_zh(eff), e.display_name())))
                else:
                    res.add(False, data.fmt("commands.effect.failure.notActive", effect_zh(eff), e.display_name()))
            elif e.effects:
                e.effects.clear()
                ctx.world.change("effect", "%s 移除全部效果" % e.label())
                res.merge(success(data.fmt("commands.effect.success.removed.all", e.display_name())))
            else:
                res.add(False, data.fmt("commands.effect.failure.notActive.all", e.display_name()))
        return res
    eff = p.get("effect")
    if eff not in data.effects():
        return fail(data.fmt("commands.effect.notFound", eff))
    infinite = p.get("Mode") == "infinite"
    secs = p.get("seconds", 30)
    amp = p.get("amplifier", 0)
    if amp < 0 or amp > 255:
        return fail(data.fmt("commands.generic.num.tooBig" if amp > 255 else "commands.generic.num.tooSmall",
                             amp, 255 if amp > 255 else 0))
    for e in ents:
        if not infinite and secs == 0:
            if e.effects.pop(eff, None) is not None:
                ctx.world.change("effect", "%s 移除效果 %s" % (e.label(), eff))
                res.merge(success(data.fmt("commands.effect.success.removed", effect_zh(eff), e.display_name())))
            else:
                res.add(False, data.fmt("commands.effect.failure.notActive", effect_zh(eff), e.display_name()))
            continue
        e.effects[eff] = {"amplifier": amp, "seconds": None if infinite else secs,
                          "hide": to_bool(p.get("hideParticles", False))}
        if eff == "instant_health":
            e.health = min(e.max_health, e.health + 4 * (2 ** amp))
        if eff == "instant_damage" and e.gamemode != "creative":
            e.health = max(0, e.health - 6 * (2 ** amp))
        ctx.world.change("effect", "%s 获得 %s %d 级（%s）" % (e.label(), eff, amp + 1,
                                                            "无限" if infinite else "%d 秒" % secs))
        if infinite:
            res.merge(success(data.fmt("commands.effect.success.infinite", effect_zh(eff), amp, e.display_name())))
        else:
            res.merge(success(data.fmt("commands.effect.success", effect_zh(eff), amp, e.display_name(), secs)))
    return res


@handler("enchant")
def _enchant(p, ctx):
    ents = targets(p.get("player"), ctx)
    ench = p.get("enchantmentName")
    note = None
    if ench is None:
        eid = p.get("enchantmentId")
        if not 0 <= eid < len(ENCHANT_IDS):
            return fail("附魔数字 ID %d 无效（基岩版范围 0~%d）" % (eid, len(ENCHANT_IDS) - 1))
        ench = ENCHANT_IDS[eid]
        note = "数字 ID %d = %s（基岩版编号与 Java 版不同，建议直接写名称）" % (eid, ench)
    info = data.enchantments().get(ench)
    if info is None:
        return fail("没有名为 %s 的附魔" % ench)
    lvl = p.get("level", 1)
    if lvl < 1 or lvl > info["max_level"]:
        return fail("附魔等级 %d 无效：%s 的最大等级为 %d" % (lvl, ench, info["max_level"]))
    res = Result()
    for e in ents:
        st = e.mainhand() if e.is_player else None
        if st is None:
            res.add(False, "%s 手中没有物品，无法附魔" % e.display_name())
            continue
        ctx.world.change("item", "%s 的 %s 附魔 %s %d" % (e.label(), st.id, ench, lvl))
        res.merge(success("已附魔 %s 的 %s" % (e.display_name(), item_zh(st.id))))
    if note:
        res.add(True, "提示：" + note)
    return res


# 基岩版附魔数字 ID（0~37 为长期稳定的编号；38~40 为 1.21 新增附魔，顺序未经实测）
ENCHANT_IDS = ["protection", "fire_protection", "feather_falling", "blast_protection", "projectile_protection",
               "thorns", "respiration", "depth_strider", "aqua_affinity", "sharpness", "smite", "bane_of_arthropods",
               "knockback", "fire_aspect", "looting", "efficiency", "silk_touch", "unbreaking", "fortune", "power",
               "punch", "flame", "infinity", "luck_of_the_sea", "lure", "frost_walker", "mending", "binding",
               "vanishing", "impaling", "riptide", "loyalty", "channeling", "multishot", "piercing", "quick_charge",
               "soul_speed", "swift_sneak", "wind_burst", "density", "breach"]


@handler("kill")
def _kill(p, ctx):
    ents = default_self(p, "target", ctx)
    killed = []
    res = Result()
    for e in ents:
        if e.is_player and e.gamemode == "creative":
            res.add(False, data.fmt("commands.kill.attemptKillPlayerCreative"))
            continue
        ctx.world.remove(e)
        ctx.world.change("entity", "%s 被清除" % e.label())
        killed.append(e)
    if killed:
        res.merge(success(data.fmt("commands.kill.successful", names(killed)), len(killed)))
    return res


@handler("summon")
def _summon(p, ctx):
    t = data.strip_ns(p.get("entityType"))
    pos = resolve_vec(p.get("spawnPos"), ctx, center=True) if p.get("spawnPos") is not None else list(ctx.pos)
    if not ctx.world.in_world(ctx.dim, pos[1]):
        return fail(data.fmt("commands.summon.outOfWorld"))
    rot = [resolve_rot(p.get("yRot"), 0.0), resolve_rot(p.get("xRot"), 0.0)]
    if p.get("lookAtPosition") is not None:
        rot = look_rotation(pos, resolve_vec(p.get("lookAtPosition"), ctx))
    elif p.get("lookAtEntity") is not None:
        tgt = targets(p.get("lookAtEntity"), ctx)
        rot = look_rotation(pos, tgt[0].pos)
    if t == "player":
        return fail(data.fmt("commands.summon.failed"))
    e = ctx.world.spawn(t, pos, ctx.dim, rot=rot)
    if p.get("nameTag"):
        e.name_tag = p.get("nameTag")
    ev = p.get("spawnEvent")
    ctx.world.change("entity", "召唤 %s 于 (%.1f, %.1f, %.1f)%s%s" % (
        e.label(), pos[0], pos[1], pos[2], ("，事件 " + ev) if ev else "", ("，命名 " + e.name_tag) if e.name_tag else ""))
    return success(data.fmt("commands.summon.success"))


@handler("teleport")
def _tp(p, ctx):
    victims = targets(p.get("victim"), ctx) if p.get("victim") is not None else default_self(p, "_", ctx)
    dest = p.get("destination")
    res = Result()
    for v in victims:
        if isinstance(dest, Position):
            pos = resolve_vec(dest, ctx, center=True)
            dim = ctx.dim
            label = "%.2f, %.2f, %.2f" % tuple(pos)
        else:
            d = targets(dest, ctx)
            if len(d) > 1:
                return fail(data.fmt("commands.generic.tooManyTargets"))
            pos, dim = list(d[0].pos), d[0].dim
            label = d[0].display_name()
        if not ctx.world.in_world(dim, pos[1]):
            res.add(False, data.fmt("commands.tp.outOfWorld"))
            continue
        rot = list(v.rot)
        if p.get("yRot") is not None or p.get("xRot") is not None:
            rot = [resolve_rot(p.get("yRot"), v.rot[0]), resolve_rot(p.get("xRot"), v.rot[1])]
        if p.get("lookAtPosition") is not None:
            rot = look_rotation(pos, resolve_vec(p.get("lookAtPosition"), ctx))
        elif p.get("lookAtEntity") is not None:
            rot = look_rotation(pos, targets(p.get("lookAtEntity"), ctx)[0].pos)
        if to_bool(p.get("checkForBlocks", False)):
            strict_stop(ctx, "tp 的 checkForBlocks（目的地碰撞检查）没有建模")
        old = list(v.pos)
        v.pos, v.dim, v.rot = [float(x) for x in pos], dim, rot
        ctx.world.change("entity", "%s 传送 (%.1f, %.1f, %.1f) → (%.1f, %.1f, %.1f)%s" % (
            v.label(), old[0], old[1], old[2], pos[0], pos[1], pos[2], "" if dim == "overworld" else "@" + dim))
        if isinstance(dest, Position):
            res.merge(success(data.fmt("commands.tp.success.coordinates", v.display_name(),
                                       "%.2f" % pos[0], "%.2f" % pos[1], "%.2f" % pos[2])))
        else:
            res.merge(success(data.fmt("commands.tp.success", v.display_name(), label)))
    return res


@handler("tag")
def _tag(p, ctx):
    ents = targets(p.get("entity"), ctx)
    action = p.get("action")
    if action == "list" or p.get("action") is None:
        all_tags = sorted(set(t for e in ents for t in e.tags))
        if len(ents) == 1:
            e = ents[0]
            if not e.tags:
                return success(data.fmt("commands.tag.list.single.empty", e.display_name()))
            return success(data.fmt("commands.tag.list.single.success", e.display_name(), len(e.tags),
                                    ", ".join(sorted(e.tags))))
        return success(data.fmt("commands.tag.list.multiple.success", len(ents), len(all_tags), ", ".join(all_tags)))
    name = p.get("name")
    changed = []
    for e in ents:
        if action == "add":
            if name in e.tags:
                continue
            e.tags.add(name)
            ctx.world.change("tag", "%s +标签 %s" % (e.label(), name))
        else:
            if name not in e.tags:
                continue
            e.tags.discard(name)
            ctx.world.change("tag", "%s -标签 %s" % (e.label(), name))
        changed.append(e)
    if not changed:
        return fail(data.fmt("commands.tag.add.failed" if action == "add" else "commands.tag.remove.failed"))
    if action == "add":
        if len(changed) == 1:
            return success(data.fmt("commands.tag.add.success.single", name, changed[0].display_name()))
        return success(data.fmt("commands.tag.add.success.multiple", name, len(changed)), len(changed))
    if len(changed) == 1:
        return success(data.fmt("commands.tag.remove.success.single", name, changed[0].display_name()))
    return success(data.fmt("commands.tag.remove.success.multiple", name, len(changed)), len(changed))


@handler("scoreboard")
def _scoreboard(p, ctx):
    sb = ctx.world.scoreboard
    cat = p.get("category")
    action = p.get("action")
    if cat == "objectives":
        obj = p.get("objective")
        if action == "add":
            if obj in sb.objectives:
                return fail(data.fmt("commands.scoreboard.objectives.add.alreadyExists", obj))
            crit = p.get("criteria")
            if crit != "dummy":
                return fail(data.fmt("commands.scoreboard.objectives.add.wrongType", crit))
            sb.add_objective(obj, crit, p.get("displayName"))
            ctx.world.change("score", "新建记分项 %s" % obj)
            return success(data.fmt("commands.scoreboard.objectives.add.success", obj))
        if action == "remove":
            if obj not in sb.objectives:
                return fail(data.fmt("commands.scoreboard.objectiveNotFound", obj))
            sb.remove_objective(obj)
            ctx.world.change("score", "删除记分项 %s" % obj)
            return success(data.fmt("commands.scoreboard.objectives.remove.success", obj))
        if action == "list":
            if not sb.objectives:
                return success(data.fmt("commands.scoreboard.objectives.list.empty"))
            lines = [data.fmt("commands.scoreboard.objectives.list.count", len(sb.objectives))]
            lines += [data.fmt("commands.scoreboard.objectives.list.entry", k, v["display"], v["criteria"])
                      for k, v in sb.objectives.items()]
            return success("\n".join(lines))
        if action == "setdisplay":
            slot = p.get("displaySlot")
            if obj is None:
                sb.display.pop(slot, None)
                return success(data.fmt("commands.scoreboard.objectives.setdisplay.successCleared", slot))
            if obj not in sb.objectives:
                return fail(data.fmt("commands.scoreboard.objectiveNotFound", obj))
            sb.display[slot] = (obj, p.get("sortOrder") or "descending")
            ctx.world.change("score", "显示位置 %s ← %s" % (slot, obj))
            return success(data.fmt("commands.scoreboard.objectives.setdisplay.successSet", slot, obj))
    # players
    if action == "list":
        sel = p.get("playername")
        if sel is None:
            hs = sorted(set(h for sc in sb.scores.values() for h in sc))
            if not hs:
                return success(data.fmt("commands.scoreboard.players.list.empty"))
            return success(data.fmt("commands.scoreboard.players.list.count", len(hs)) + " " +
                           ", ".join(ctx.world.holder_label(h) for h in hs))
        res = Result()
        for h in holders(sel, ctx):
            ent = [(o, sc[h]) for o, sc in sb.scores.items() if h in sc]
            if not ent:
                res.add(False, data.fmt("commands.scoreboard.players.list.player.empty", ctx.world.holder_label(h)))
            else:
                res.merge(success(data.fmt("commands.scoreboard.players.list.player.count", len(ent),
                                           ctx.world.holder_label(h)) + " " +
                                  "; ".join("%s=%d" % (o, v) for o, v in ent)))
        return res
    if action == "reset":
        obj = p.get("objective")
        if obj is not None and obj not in sb.objectives:
            return fail(data.fmt("commands.scoreboard.objectiveNotFound", obj))
        hs = holders(p.get("player"), ctx, obj)
        for h in hs:
            sb.reset(h, obj)
        return success(data.fmt("commands.scoreboard.players.reset.success", ", ".join(ctx.world.holder_label(h) for h in hs)), len(hs))
    obj = p.get("objective") if action != "operation" else p.get("targetObjective")
    if obj not in sb.objectives:
        return fail(data.fmt("commands.scoreboard.objectiveNotFound", obj))
    if action in ("set", "add", "remove"):
        hs = holders(p.get("player"), ctx, obj)
        if not hs:
            return fail(data.fmt("commands.generic.noTargetMatch"))
        n = p.get("count")
        res = Result()
        for h in hs:
            cur = sb.get(obj, h) or 0
            new = n if action == "set" else (cur + n if action == "add" else cur - n)
            new = ((new + 2 ** 31) % 2 ** 32) - 2 ** 31
            sb.set(obj, h, new)
            key = {"set": "commands.scoreboard.players.set.success",
                   "add": "commands.scoreboard.players.add.success",
                   "remove": "commands.scoreboard.players.remove.success"}[action]
            if action == "set":
                res.merge(success(data.fmt(key, obj, ctx.world.holder_label(h), new)))
            else:
                res.merge(success(data.fmt(key, n, obj, ctx.world.holder_label(h), new)))
        return res
    if action == "test":
        hs = holders(p.get("player"), ctx, obj)
        lo, hi = p.get("min"), p.get("max", "*")
        lo = -2 ** 31 if lo == "*" else lo
        hi = 2 ** 31 - 1 if hi == "*" else hi
        res = Result()
        for h in hs:
            v = sb.get(obj, h)
            if v is None:
                res.add(False, data.fmt("commands.scoreboard.players.score.notFound", obj, ctx.world.holder_label(h)))
            elif lo <= v <= hi:
                res.merge(success(data.fmt("commands.scoreboard.players.test.success", v, lo, hi)))
            else:
                res.add(False, data.fmt("commands.scoreboard.players.test.failed", v, lo, hi))
        return res
    if action == "random":
        lo, hi = p.get("min"), p.get("max")
        if lo >= hi:
            return fail(data.fmt("commands.scoreboard.players.random.invalidRange", lo, hi))
        hs = holders(p.get("player"), ctx, obj)
        for h in hs:
            sb.set(obj, h, ctx.world.rng.randint(lo, hi))
        return success(data.fmt("commands.scoreboard.players.set.multiple.success", obj, len(hs), 0)
                       .replace("0", "随机值", 1) if len(hs) > 1 else
                       data.fmt("commands.scoreboard.players.set.success", obj, ctx.world.holder_label(hs[0]),
                                sb.get(obj, hs[0])), len(hs))
    if action == "operation":
        sobj = p.get("objective")
        if sobj not in sb.objectives:
            return fail(data.fmt("commands.scoreboard.objectiveNotFound", sobj))
        op = p.get("operation")
        ths = holders(p.get("targetName"), ctx, obj)
        shs = holders(p.get("selector"), ctx, sobj)
        if not ths or not shs:
            return fail(data.fmt("commands.generic.noTargetMatch"))
        # 记分板运算语义：目标无分数时先置 0；来源无分数则报 notFound 并跳过；
        # += -= *= 溢出时报 integerOverflow 且不写入；/= 为 C 截断除法、%= 余数符号随被除数，除数为 0 时不变。
        res = Result()
        missing = []
        for th in ths:
            if sb.get(obj, th) is None:
                sb.set(obj, th, 0)
            for sh in shs:
                sv = sb.get(sobj, sh)
                if sv is None:
                    if sh not in missing:
                        missing.append(sh)
                    continue
                tv = sb.get(obj, th)
                if op in ("=", "><"):
                    new = sv
                elif op in ("+=", "-=", "*="):
                    new = tv + sv if op == "+=" else (tv - sv if op == "-=" else tv * sv)
                    if not (-2 ** 31 <= new < 2 ** 31):
                        return res.merge(fail(data.fmt("commands.scoreboard.players.operation.integerOverflow")))
                elif op == "/=":
                    if tv == -2 ** 31 and sv == -1:
                        return res.merge(fail(data.fmt("commands.scoreboard.players.operation.integerOverflow")))
                    new = tv if sv == 0 else int(tv / sv)   # 32 位整数的浮点商截断是精确的
                elif op == "%=":
                    if tv == -2 ** 31 and sv == -1:
                        return res.merge(fail(data.fmt("commands.scoreboard.players.operation.integerOverflow")))
                    new = tv if sv == 0 else tv - sv * int(tv / sv)
                elif op == "<":
                    new = min(tv, sv)
                elif op == ">":
                    new = max(tv, sv)
                else:
                    return fail(data.fmt("commands.scoreboard.players.operation.invalidOperation", op))
                if op == "><":
                    sb.set(sobj, sh, tv)
                sb.set(obj, th, new)
        for sh in missing:
            res.add(False, data.fmt("commands.scoreboard.players.operation.notFound", sobj, ctx.world.holder_label(sh)))
        res.merge(success(data.fmt("commands.scoreboard.players.operation.success", obj, len(ths)), len(ths)))
        return res
    return success(None)


def _place(ctx, x, y, z, name, states, mode):
    w = ctx.world
    if not w.in_world(ctx.dim, y):
        raise ExecError(data.fmt("commands.setblock.outOfWorld"))
    cur = w.get_block(ctx.dim, x, y, z)
    if mode == "keep" and cur[0] != "air":
        return False
    if mode == "destroy" and cur[0] != "air":
        w.change("block", "(%d, %d, %d) 破坏 %s（掉落物品）" % (x, y, z, cur[0]))
    return w.set_block(ctx.dim, x, y, z, name, states)


@handler("setblock")
def _setblock(p, ctx):
    if p.get("tileName") is None:
        strict_stop(ctx, "网易特有的 setblock <position> <dimension: int> 重载语义未验证")
        return success("（网易特有的 setblock <position> <dimension: int> 重载，模拟器不执行）")
    name = legacy_block(ctx, data.strip_ns(p.get("tileName")), p.get("tileData"))
    states = p.get("blockStates") or {}
    if name not in data.blocks():
        return fail(data.fmt("commands.setblock.notFound", name))
    msg = check_block(name, states)
    if msg:
        return fail(msg)
    x, y, z = block_pos(p.get("position"), ctx)
    mode = p.get("oldBlockHandling") or "replace"
    if mode == "delete":
        strict_stop(ctx, "网易特有的 setblock … delete 模式语义未验证")
    if not _place(ctx, x, y, z, name, states, "replace" if mode == "delete" else mode):
        return fail(data.fmt("commands.setblock.noChange"))
    r = success(data.fmt("commands.setblock.success"))
    if mode == "delete":
        r.add(True, "提示：delete 是网易版特有的模式，模拟器按 replace 处理")
    return r


@handler("fill")
def _fill(p, ctx):
    name = legacy_block(ctx, data.strip_ns(p.get("tileName")), p.get("tileData"))
    states = p.get("blockStates") or {}
    if name not in data.blocks():
        return fail(data.fmt("commands.fill.notFound" if "commands.fill.notFound" in data.messages()
                             else "commands.setblock.notFound", name))
    msg = check_block(name, states)
    if msg:
        return fail(msg)
    a = block_pos(p.get("from"), ctx)
    b = block_pos(p.get("to"), ctx)
    lo = [min(a[k], b[k]) for k in range(3)]
    hi = [max(a[k], b[k]) for k in range(3)]
    vol = (hi[0] - lo[0] + 1) * (hi[1] - lo[1] + 1) * (hi[2] - lo[2] + 1)
    if vol > 32768:
        return fail(data.fmt("commands.fill.tooManyBlocks", vol, 32768))
    mode = p.get("oldBlockHandling") or "replace"
    rep = data.strip_ns(p.get("replaceTileName")) if p.get("replaceTileName") else None
    rep_states = p.get("replaceBlockStates") or None
    w = ctx.world
    n = 0
    for x in range(lo[0], hi[0] + 1):
        for y in range(lo[1], hi[1] + 1):
            for z in range(lo[2], hi[2] + 1):
                if not w.in_world(ctx.dim, y):
                    continue
                cur = w.get_block(ctx.dim, x, y, z)
                edge = x in (lo[0], hi[0]) or y in (lo[1], hi[1]) or z in (lo[2], hi[2])
                if mode == "replace" and rep and (cur[0] != rep or (rep_states and any(cur[1].get(k) != v for k, v in rep_states.items()))):
                    continue
                if mode == "keep" and cur[0] != "air":
                    continue
                if mode == "outline" and not edge:
                    continue
                if mode == "hollow" and not edge:
                    if w.set_block(ctx.dim, x, y, z, "air", None, record=False):
                        n += 1
                    continue
                if w.set_block(ctx.dim, x, y, z, name, states, record=False):
                    n += 1
    if n == 0:
        return fail(data.fmt("commands.fill.failed") if "commands.fill.failed" in data.messages() else "没有方块被填充")
    w.change("block", "填充 (%d,%d,%d)~(%d,%d,%d) 为 %s：%d 个方块改变" % (lo[0], lo[1], lo[2], hi[0], hi[1], hi[2],
                                                                    fmt_block((name, states)), n))
    return success(data.fmt("commands.fill.success", n), n)


@handler("clone")
def _clone(p, ctx):
    a, b, d = block_pos(p.get("begin"), ctx), block_pos(p.get("end"), ctx), block_pos(p.get("destination"), ctx)
    lo = [min(a[k], b[k]) for k in range(3)]
    hi = [max(a[k], b[k]) for k in range(3)]
    vol = (hi[0] - lo[0] + 1) * (hi[1] - lo[1] + 1) * (hi[2] - lo[2] + 1)
    if vol > 32768:
        return fail(data.fmt("commands.clone.tooManyBlocks", vol, 32768))
    mask = p.get("maskMode") or "replace"
    cmode = p.get("cloneMode") or "normal"
    filt = data.strip_ns(p.get("tileName")) if p.get("tileName") else None
    w = ctx.world
    src = {}
    for x in range(lo[0], hi[0] + 1):
        for y in range(lo[1], hi[1] + 1):
            for z in range(lo[2], hi[2] + 1):
                src[(x, y, z)] = w.get_block(ctx.dim, x, y, z)
    dlo = d
    overlap = all(dlo[k] <= hi[k] and dlo[k] + (hi[k] - lo[k]) >= lo[k] for k in range(3))
    if overlap and cmode != "force":
        return fail(data.fmt("commands.clone.noOverlap"))
    n = 0
    for (x, y, z), blk in src.items():
        if mask == "masked" and blk[0] == "air":
            continue
        if mask == "filtered" and blk[0] != filt:
            continue
        if cmode == "move":
            w.set_block(ctx.dim, x, y, z, "air", None, record=False)
        if w.set_block(ctx.dim, d[0] + x - lo[0], d[1] + y - lo[1], d[2] + z - lo[2], blk[0], blk[1], record=False):
            n += 1
    w.change("block", "克隆 (%d,%d,%d)~(%d,%d,%d) → (%d,%d,%d)：%d 个方块" % (lo[0], lo[1], lo[2], hi[0], hi[1], hi[2],
                                                                          d[0], d[1], d[2], n))
    return success(data.fmt("commands.clone.success", n), max(n, 1))


@handler("testfor")
def _testfor(p, ctx):
    ents = targets(p.get("victim"), ctx)
    return success(data.fmt("commands.testfor.success", names(ents)), len(ents))


@handler("testforblock")
def _testforblock(p, ctx):
    x, y, z = block_pos(p.get("position"), ctx)
    name = legacy_block(ctx, data.strip_ns(p.get("tileName")), p.get("dataValue"))
    cur, st = ctx.world.get_block(ctx.dim, x, y, z)
    want = p.get("blockStates") or {}
    if cur == name and all(st.get(k) == v for k, v in want.items()):
        return success(data.fmt("commands.testforblock.success", x, y, z))
    return fail(data.fmt("commands.testforblock.failed.tile", x, y, z, cur, name))


@handler("testforblocks")
def _testforblocks(p, ctx):
    class S(object):
        secondary = "blocks"

        def get(self, k, default=None, nth=0):
            return {"begin": p.get("begin"), "end": p.get("end"), "destination": p.get("destination"),
                    "scan mode": p.get("mode") or "all"}.get(k, default)
    ok, n = eval_condition(S(), ctx)
    if ok:
        return success(data.fmt("commands.compare.success", n), n)
    return fail(data.fmt("commands.compare.failed"))


@handler("gamemode")
def _gamemode(p, ctx):
    gm = p.get("gameMode")
    gm = GAMEMODES.get(str(gm).lower())
    if gm is None:
        return fail(data.fmt("commands.gamemode.fail.invalid", p.get("gameMode")))
    ents = default_self(p, "player", ctx, player_only=True)
    res = Result()
    for e in ents:
        if gm == "default":
            gm2 = "survival"
        else:
            gm2 = gm
        if e.gamemode != gm2:
            ctx.world.change("player", "%s 游戏模式 %s → %s" % (e.name, e.gamemode, gm2))
        e.gamemode = gm2
        if e is ctx.executor:
            res.merge(success(data.fmt("commands.gamemode.success.self", GM_NAMES[gm])))
        else:
            res.merge(success(data.fmt("commands.gamemode.success.other", GM_NAMES[gm], e.name)))
    return res


@handler("gamerule")
def _gamerule(p, ctx):
    w = ctx.world
    rule = p.get("rule")
    if rule is None:
        return success(", ".join("%s = %s" % (k, str(v).lower()) for k, v in sorted(w.gamerules.items())))
    key = rule.lower()
    val = p.get("value")
    if val is None:
        return success("%s = %s" % (rule, str(w.gamerules.get(key)).lower()))
    if isinstance(w.gamerules.get(key), bool):
        val = to_bool(val)
    w.gamerules[key] = val
    w.change("gamerule", "%s = %s" % (rule, str(val).lower()))
    return success(data.fmt("commands.gamerule.success", rule, str(val).lower()))


@handler("time")
def _time(p, ctx):
    w = ctx.world
    lits = p.literals()
    if "query" in lits:
        q = p.get("time")
        v = {"daytime": w.time, "gametime": w.gametime, "day": w.day}[q]
        return success(data.fmt("commands.time.query." + q, v), max(v, 1))
    amount = p.get("amount")
    if amount is None:
        amount = TIME_SPEC[p.get("time")]
    if "add" in lits:
        total = w.time + amount
        w.day += total // 24000
        w.time = total % 24000
        w.change("time", "时间 +%d → %d" % (amount, w.time))
        return success(data.fmt("commands.time.added", amount))
    w.time = amount % 24000
    w.change("time", "时间设为 %d" % w.time)
    return success(data.fmt("commands.time.set", amount))


@handler("weather")
def _weather(p, ctx):
    w = ctx.world
    if p.get("query"):
        return success(data.fmt("commands.weather.query", data.fmt("commands.weather.query." + w.weather)))
    t = p.get("type")
    w.weather = t
    w.change("weather", "天气 → %s" % t)
    return success(data.fmt("commands.weather." + t))


@handler("toggledownfall")
def _toggledownfall(p, ctx):
    w = ctx.world
    w.weather = "clear" if w.weather != "clear" else "rain"
    w.change("weather", "天气 → %s" % w.weather)
    return success(data.fmt("commands.downfall.success") if "commands.downfall.success" in data.messages() else "已切换天气")


@handler("difficulty")
def _difficulty(p, ctx):
    d = p.get("difficulty")
    m = {"p": "peaceful", "e": "easy", "n": "normal", "h": "hard", "0": "peaceful", "1": "easy", "2": "normal", "3": "hard"}
    d = m.get(str(d).lower(), str(d).lower())
    if d not in ("peaceful", "easy", "normal", "hard"):
        return fail(data.fmt("commands.difficulty.usage") if False else "无效的难度：%s" % p.get("difficulty"))
    ctx.world.difficulty = d
    ctx.world.change("difficulty", "难度 → %s" % d)
    return success(data.fmt("commands.difficulty.success", d))


@handler("xp")
def _xp(p, ctx):
    ents = default_self(p, "player", ctx, player_only=True)
    amount = p.get("amount")
    levels = p.args[0].spec.get("kind") == "int_postfix"
    res = Result()
    for e in ents:
        if levels:
            e.xp_level = max(0, e.xp_level + amount)
            ctx.world.change("player", "%s 等级 → %d" % (e.name, e.xp_level))
            key = "commands.xp.success.levels" if amount >= 0 else "commands.xp.success.negative.levels"
            res.merge(success(data.fmt(key, abs(amount), e.name)))
        else:
            if amount < 0:
                return fail(data.fmt("commands.xp.failure.widthdrawXp"))
            e.xp_points += amount
            ctx.world.change("player", "%s 经验 +%d" % (e.name, amount))
            res.merge(success(data.fmt("commands.xp.success", amount, e.name)))
    return res


@handler("spawnpoint")
def _spawnpoint(p, ctx):
    ents = default_self(p, "player", ctx, player_only=True)
    pos = block_pos(p.get("spawnPos"), ctx) if p.get("spawnPos") is not None else [int(math.floor(v)) for v in ctx.pos]
    for e in ents:
        e.spawnpoint = (pos, ctx.dim)
        ctx.world.change("player", "%s 重生点 → %s" % (e.name, pos))
    return success(data.fmt("commands.spawnpoint.success.single", names(ents), pos[0], pos[1], pos[2]), len(ents))


@handler("clearspawnpoint")
def _clearspawnpoint(p, ctx):
    ents = default_self(p, "player", ctx, player_only=True)
    for e in ents:
        e.spawnpoint = None
    return success(data.fmt("commands.clearspawnpoint.success.single", names(ents)), len(ents))


@handler("setworldspawn")
def _setworldspawn(p, ctx):
    pos = block_pos(p.get("spawnPoint"), ctx) if p.get("spawnPoint") is not None else [int(math.floor(v)) for v in ctx.pos]
    ctx.world.world_spawn = tuple(pos)
    ctx.world.change("world", "世界出生点 → %s" % pos)
    return success(data.fmt("commands.setworldspawn.success", pos[0], pos[1], pos[2]))


@handler("damage")
def _damage(p, ctx):
    ents = targets(p.get("target"), ctx)
    amount = p.get("amount")
    if amount < 0:
        return fail(data.fmt("commands.damage.invalidAmount") if "commands.damage.invalidAmount" in data.messages() else "伤害值不能为负")
    res = Result()
    for e in ents:
        if e.is_player and e.gamemode == "creative":
            res.add(False, "%s 处于创造模式，不受伤害" % e.display_name())
            continue
        e.health = max(0, e.health - amount)
        ctx.world.change("entity", "%s 受到 %d 点伤害（%s），剩余生命 %s" % (e.label(), amount, p.get("cause") or "none", e.health))
        if e.health <= 0:
            ctx.world.remove(e)
            ctx.world.change("entity", "%s 死亡" % e.label())
        res.merge(success(data.fmt("commands.damage.success", names([e])) if "commands.damage.success" in data.messages() else "已对 %s 造成伤害" % e.display_name()))
    return res


@handler("replaceitem")
def _replaceitem(p, ctx):
    item = data.strip_ns(p.get("itemName"))
    if item not in data.items():
        return fail(data.fmt("commands.give.item.notFound", item))
    slot = p.get("slotType")
    sid = p.get("slotId")
    amount = p.get("amount", 1)
    mode = p.get("oldItemHandling") or "destroy"
    if p.get("position") is not None:
        x, y, z = block_pos(p.get("position"), ctx)
        ctx.world.change("item", "容器 (%d,%d,%d) 槽位 %d → %s×%d" % (x, y, z, sid, item, amount))
        return success(data.fmt("commands.replaceitem.success", slot, sid, item_zh(item), amount, "(%d,%d,%d)" % (x, y, z))
                       if "commands.replaceitem.success" in data.messages() else "已替换")
    ents = targets(p.get("target"), ctx)
    res = Result()
    for e in ents:
        st = ItemStack(item, amount, p.get("data", 0), p.get("components"))
        if slot in ARMOR_SLOTS:
            if mode == "keep" and e.armor.get(ARMOR_SLOTS[slot]):
                continue
            e.armor[ARMOR_SLOTS[slot]] = st
        elif slot == "slot.weapon.mainhand":
            if mode == "keep" and e.inventory[e.selected]:
                continue
            e.inventory[e.selected] = st
        elif slot == "slot.weapon.offhand":
            if mode == "keep" and e.offhand:
                continue
            e.offhand = st
        elif slot == "slot.hotbar":
            if not 0 <= sid <= 8:
                res.add(False, "快捷栏槽位必须在 0~8 之间")
                continue
            if mode == "keep" and e.inventory[sid]:
                continue
            e.inventory[sid] = st
        elif slot == "slot.inventory":
            if not 0 <= sid <= 26:
                res.add(False, "背包槽位必须在 0~26 之间")
                continue
            if mode == "keep" and e.inventory[9 + sid]:
                continue
            e.inventory[9 + sid] = st
        ctx.world.change("item", "%s 的 %s[%d] → %s×%d" % (e.label(), slot, sid, item, amount))
        res.merge(success("已将 %s 的 %s 槽位 %d 替换为 %s * %d" % (e.display_name(), slot, sid, item_zh(item), amount)))
    return res


@handler("function")
def _function(p, ctx):
    name = p.get("name")
    w = ctx.world
    fn = w.functions.get(name)
    if fn is None:
        return fail(data.fmt("commands.function.functionNameNotFound", name))
    if fn.get("errors"):
        return fail(data.fmt("commands.function.functionNameNotFound", name) +
                    "（该函数文件存在语法错误，游戏不会加载它：%s）" % fn["errors"][0])
    res = Result()
    n = 0
    limit = w.gamerules.get("functioncommandlimit", 10000)
    for line in fn["lines"]:
        ctx.func_counter[0] += 1
        if ctx.func_counter[0] > limit:
            res.add(False, "函数指令数超过 functionCommandLimit（%d），其余指令被跳过" % limit)
            break
        c2 = ctx.fork(perm=max(ctx.perm, ORIGIN_PERMS["function"]) if ctx.origin != "commandblock" else ctx.perm)
        r, _, _ = run_line(line, c2)
        n += 1
        for ok, text in r.messages:
            res.messages.append((ok, "  [%s] %s" % (name, text)))
    res.count = 1
    res.add(True, data.fmt("commands.function.success", n))
    return res


@handler("schedule")
def _schedule(p, ctx):
    w = ctx.world
    fn = p.get("function")
    lits = p.literals()
    if "clear" in lits:
        before = len(w.scheduled)
        w.scheduled = [s for s in w.scheduled if s[1] != fn]
        return success("已清除 %d 个计划的 %s" % (before - len(w.scheduled), fn))
    if "on_area_loaded" in lits:
        strict_stop(ctx, "schedule on_area_loaded 依赖区块加载，模拟器没有区块加载模型")
        return success("（on_area_loaded 计划需区块加载，模拟器视为立即满足）\n" + _function(_FakeP(fn), ctx).messages[-1][1])
    t = p.get("time")
    unit = p.args[[a.spec.get("name") for a in p.args].index("time")].spec.get("postfix") if p.has("time") else None
    ticks = t * {"t": 1, "s": 20, "d": 24000}.get((unit or "t").lower(), 1)
    due = w.gametime + ticks
    if (p.get("DelayMode") or "replace") == "replace":
        w.scheduled = [s for s in w.scheduled if s[1] != fn]
    w.scheduled.append((due, fn, ctx.fork()))
    w.change("schedule", "计划在第 %d 刻执行 %s" % (due, fn))
    return success("已计划 %s 在 %d 刻后执行" % (fn, ticks))


class _FakeP(object):
    def __init__(self, fn):
        self.fn = fn

    def get(self, k, d=None):
        return self.fn if k == "name" else d


@handler("list")
def _list(p, ctx):
    ps = ctx.world.players()
    return success("当前有 %d/%d 个玩家在线：\n%s" % (len(ps), 10, ", ".join(e.name for e in ps)))


@handler("inputpermission")
def _inputpermission(p, ctx):
    ents = targets(p.get("targets"), ctx, player_only=True)
    perm = p.get("permission")
    st = p.get("state")
    if "query" in p.literals():
        n = sum(1 for e in ents if st is None or e.input_permissions.get(perm, "enabled") == st)
        return success("%d 名玩家的 %s 为 %s" % (n, perm, st or "（查询）"), n)
    for e in ents:
        e.input_permissions[perm] = st
        ctx.world.change("player", "%s 输入权限 %s → %s" % (e.name, perm, st))
    return success("已设置 %d 名玩家的 %s 为 %s" % (len(ents), perm, st), len(ents))


@handler("daylock")
def _daylock(p, ctx):
    lock = to_bool(p.get("lock", True))
    ctx.world.gamerules["dodaylightcycle"] = not lock
    if lock:
        ctx.world.time = 5000
    ctx.world.change("gamerule", "doDayLightCycle = %s" % str(not lock).lower())
    return success("昼夜循环已%s" % ("锁定" if lock else "解锁"))


def _log_handler(fmt_):
    def f(p, ctx):
        strict_stop(ctx, "/%s 只记录调用，没有模拟实际效果" % p.name)
        desc = fmt_(p, ctx)
        ctx.world.output("effect", "-", desc)
        return success(desc)
    return f


HANDLERS["playsound"] = _log_handler(lambda p, c: "播放声音 %s 给 %s" % (p.get("sound"), p.get("player") or "@s"))
HANDLERS["stopsound"] = _log_handler(lambda p, c: "停止 %s 的声音 %s" % (p.get("player"), p.get("sound") or "（全部）"))
HANDLERS["particle"] = _log_handler(lambda p, c: "生成粒子 %s" % p.get("effect"))
HANDLERS["camerashake"] = _log_handler(lambda p, c: "镜头晃动 %s" % (" ".join(a.text for a in p.args)))
HANDLERS["camera"] = _log_handler(lambda p, c: "相机：%s" % (" ".join(a.text for a in p.args)))
HANDLERS["fog"] = _log_handler(lambda p, c: "迷雾：%s" % (" ".join(a.text for a in p.args)))
HANDLERS["hud"] = _log_handler(lambda p, c: "HUD：%s" % (" ".join(a.text for a in p.args)))
HANDLERS["music"] = _log_handler(lambda p, c: "音乐：%s" % (" ".join(a.text for a in p.args)))
HANDLERS["playanimation"] = _log_handler(lambda p, c: "播放动画 %s" % p.get("animation"))
HANDLERS["event"] = _log_handler(lambda p, c: "触发实体事件 %s" % p.get("eventName"))
HANDLERS["ride"] = _log_handler(lambda p, c: "骑乘：%s" % (" ".join(a.text for a in p.args)))
HANDLERS["dialogue"] = _log_handler(lambda p, c: "NPC 对话：%s" % (" ".join(a.text for a in p.args)))
HANDLERS["scriptevent"] = _log_handler(lambda p, c: "脚本事件 %s：%s" % (p.get("messageId"), p.get("message")))
HANDLERS["mobevent"] = _log_handler(lambda p, c: "生物事件 %s = %s" % (p.get("event"), p.get("value")))
HANDLERS["recipe"] = _log_handler(lambda p, c: "配方：%s" % (" ".join(a.text for a in p.args)))
HANDLERS["tickingarea"] = _log_handler(lambda p, c: "常加载区域：%s" % (" ".join(a.text for a in p.args)))
HANDLERS["structure"] = _log_handler(lambda p, c: "结构：%s" % (" ".join(a.text for a in p.args)))
HANDLERS["bossbar"] = _log_handler(lambda p, c: "Boss 栏：%s" % (" ".join(a.text for a in p.args)))
HANDLERS["locate"] = _log_handler(lambda p, c: "（模拟器无地形，无法定位 %s）" % (" ".join(a.text for a in p.args)))
HANDLERS["help"] = lambda p, c: success("（帮助：请用 sim.py syntax <指令> 查看语法）")
