# -*- coding: utf-8 -*-
"""
运行指令文件 / 指令列表，处理 #sim: 模拟器指令（在游戏中它们只是注释）。完整说明见 reference/simulator.md。

#sim:player <名字> [x y z] [survival|creative|adventure|spectator]   添加玩家；玩家已存在时修改其位置/模式
#sim:respawn [名字]            让死亡的玩家在重生点复活（不写名字则复活全部）
#sim:as <玩家名|@选择器>        之后的指令由该实体执行（权限 4）
#sim:as commandblock <x y z>   之后的指令按命令方块执行（无 @s，权限 1，位置为方块中心）
#sim:as server                 之后的指令按服务器控制台执行（无 @s，权限 4，位置为世界出生点）
#sim:conditional               下一条指令仅在上一条成功时执行（模拟“有条件”的连锁命令方块）
#sim:tick [n]                  推进 n 刻：时间流逝，执行 tick.json 中的函数与到期的 schedule
#sim:loop <n> [verbose] ... #sim:endloop   中间的行重复 n 轮、每轮 1 刻（模拟循环命令方块），可嵌套
#sim:expect [not] success|fail|score|block|count|tag|effect|item|gamemode|pos|output ...
#sim:seed <n>                  设定 @r 等随机数种子
#sim:dump                      打印当前世界状态
"""
import json
import os
import re

from . import data
from .executor import Context, run_line, select, ExecError, holders, block_pos, resolve_vec
from .parser import parse_command, CommandError
from .reader import Reader, ParseError, read_position, read_block_states, parse_int_range
from .selector import read_selector, GAMEMODES
from .world import World, fmt_block

NORMAL_FAIL_KEYS = ("commands.execute.falseCondition", "commands.generic.noTargetMatch")


def _normal_fail_texts():
    out = []
    for k in NORMAL_FAIL_KEYS:
        t = data.messages().get(k, "")
        out.append(re.split(r"%", t)[0][:6] if t else k)
    return [t for t in out if t]


class Line(object):
    def __init__(self, text, source, lineno):
        self.text = text
        self.source = source
        self.lineno = lineno

    @property
    def where(self):
        return "%s:%d" % (self.source, self.lineno)


def read_lines(path=None, text=None, source="<cmd>"):
    if path is not None:
        with open(path, encoding="utf-8-sig") as f:
            text = f.read()
        source = os.path.basename(path)
    out = []
    for i, raw in enumerate(text.splitlines(), 1):
        s = raw.strip()
        if not s:
            continue
        out.append(Line(s, source, i))
    return out


def is_comment(s):
    return s.startswith("#") and not s.lower().startswith("#sim:")


def load_functions(world, root):
    """加载行为包 functions 目录（也可传行为包根目录）。任一行出错，游戏就不会加载该函数。返回报告列表。"""
    if os.path.isdir(os.path.join(root, "functions")) and not any(
            f.endswith(".mcfunction") for f in os.listdir(root)):
        root = os.path.join(root, "functions")
    report = []
    for dp, _, files in os.walk(root):
        for fn in files:
            if not fn.endswith(".mcfunction"):
                continue
            full = os.path.join(dp, fn)
            name = os.path.relpath(full, root)[:-len(".mcfunction")].replace(os.sep, "/")
            lines, errors = [], []
            for ln in read_lines(full):
                if ln.text.startswith("#"):
                    continue
                try:
                    p = parse_command(ln.text)
                    if p.errors:
                        errors.append("第 %d 行：%s" % (ln.lineno, p.errors[0]))
                except CommandError as e:
                    errors.append("第 %d 行：%s" % (ln.lineno, e.message))
                lines.append(ln.text)
            world.functions[name] = {"lines": lines, "errors": errors, "path": full}
            report.append((name, len(lines), errors))
    tick = os.path.join(root, "tick.json")
    if os.path.isfile(tick):
        try:
            vals = json.load(open(tick, encoding="utf-8-sig")).get("values", [])
        except ValueError as e:
            vals = []
            report.append(("tick.json", 0, ["tick.json 不是合法 JSON：%s" % e]))
        world.tick_functions = list(vals)
        for v in vals:
            if v not in world.functions:
                report.append(("tick.json", 0, ["tick.json 引用了不存在的函数 %s" % v]))
    return report


class Runner(object):
    def __init__(self, world=None, default_player=True, origin="player", verbose=True, quiet=False):
        self.world = world or World()
        self.quiet = quiet          # 只输出断言、语法错误、非预期的执行错误与模拟器指令错误
        self.output_mark = 0        # #sim:expect output-new / #sim:clearoutput 的起点
        self.ctx = None
        self.assert_fail = 0
        self.assert_pass = 0
        self.directive_errors = 0
        self.syntax_errors = 0
        self.exec_fail = 0
        self.exec_ok = 0
        self.loop_normal_fail = 0
        self.loop_depth = 0
        self.last_ok = None
        self.pending_conditional = False
        self.out = []
        w = self.world
        if default_player:
            p = w.add_player("Steve")
            self.ctx = Context.of_entity(w, p)
        else:
            self.ctx = Context(w, None, w.world_spawn, origin="server", perm=4)
        if origin == "commandblock":
            self.ctx = Context(w, None, (0.5, -60, 0.5), origin="commandblock", perm=1)
        elif origin == "server":
            self.ctx = Context(w, None, w.world_spawn, origin="server", perm=4)
        elif origin == "function" and self.ctx.executor is not None:
            self.ctx = Context.of_entity(w, self.ctx.executor, perm=2, origin="function")

    def emit(self, s="", important=True):
        """important=False 的行（成功的指令、⚙ 提示、世界变化）在 --quiet 下不输出。"""
        if self.quiet and not important:
            return
        self.out.append(s)

    # ---------- 指令 ----------
    def run_command(self, ln):
        if self.pending_conditional:
            self.pending_conditional = False
            if not self.last_ok:
                self.emit("[%s] ⏭ /%s" % (ln.where, ln.text.lstrip("/")))
                self.emit("    （条件制约：上一条未成功，跳过）")
                self.last_ok = False
                return
        ch_before = len(self.world.changes)
        out_before = len(self.world.outputs)
        ctx = self.ctx
        if ctx.executor is not None and ctx.origin not in ("commandblock", "server"):
            ctx = Context.of_entity(self.world, ctx.executor, ctx.perm, ctx.origin)
        ctx.func_counter = [0]
        res, parsed, warns = run_line(ln.text, ctx)
        ok = res.ok
        if parsed is None:
            self.syntax_errors += 1
            mark = "✘ 语法"
        elif ok:
            self.exec_ok += 1
            mark = "✔"
        else:
            normal = self.loop_depth > 0 and res.messages and all(
                any(t in m for t in _normal_fail_texts()) for _, m in res.messages)
            if normal:
                self.loop_normal_fail += 1
                mark = "✘·"
            else:
                self.exec_fail += 1
                mark = "✘"
        self.last_ok = ok
        imp = mark in ("✘ 语法", "✘")
        self.emit("[%s] %s /%s" % (ln.where, mark, ln.text.lstrip("/")), imp)
        for w in warns:
            self.emit("    ⚠ " + w, imp)
        for good, text in res.messages:
            for t in str(text).split("\n"):
                self.emit("    " + t, imp)
        for ch, tgt, text in self.world.outputs[out_before:]:
            label = {"chat": "聊天", "whisper": "私聊", "title": "标题", "subtitle": "副标题", "actionbar": "动作栏",
                     "effect": "效果"}.get(ch, ch)
            if ch != "effect":
                self.emit("    → %s(%s): %s" % (label, tgt, text), False)
        for kind, text in self.world.changes[ch_before:]:
            self.emit("    Δ " + text, False)

    # ---------- 模拟器指令 ----------
    def directive(self, ln):
        body = ln.text[5:].strip()
        parts = body.split(None, 1)
        if not parts:
            return
        cmd = parts[0].lower()
        arg = parts[1] if len(parts) > 1 else ""
        w = self.world
        try:
            if cmd == "player":
                m = re.match(r"^(\S+)(?:\s+(\S+\s+\S+\s+\S+))?(?:\s+(\w+))?\s*$", arg)
                if not m:
                    raise ValueError("用法：#sim:player <名字> [x y z] [游戏模式]")
                pos = None
                if m.group(2):
                    try:
                        pos = [float(v) for v in m.group(2).split()]
                    except ValueError:
                        raise ValueError("坐标必须是数字：%s" % m.group(2))
                gm = None
                if m.group(3):
                    gm = GAMEMODES.get(m.group(3).lower())
                    if gm is None:
                        raise ValueError("无效的游戏模式“%s”（可用 survival/creative/adventure/spectator）" % m.group(3))
                    if gm == "default":
                        gm = "survival"
                p = w.player(m.group(1))
                if p is None:
                    p = w.add_player(m.group(1), pos)
                elif pos:
                    p.pos = pos
                if gm:
                    p.gamemode = gm
                if self.ctx.executor is None and self.ctx.origin == "server":
                    self.ctx = Context.of_entity(w, p)
                self.emit("[%s] ⚙ 玩家 %s 位于 (%g, %g, %g) %s" % (ln.where, p.name, p.pos[0], p.pos[1], p.pos[2],
                                                                p.gamemode), False)
            elif cmd == "select":
                m = re.match(r"^(\S+)\s+(\d)$", arg.strip())
                if not m or not 0 <= int(m.group(2)) <= 8:
                    raise ValueError("用法：#sim:select <玩家名> <快捷栏格 0-8>")
                p = w.player(m.group(1))
                if p is None:
                    raise ValueError("没有名为 %s 的玩家" % m.group(1))
                p.selected = int(m.group(2))
                held = p.mainhand()
                self.emit("[%s] ⚙ %s 选中快捷栏第 %d 格（主手：%s）" % (ln.where, p.name, p.selected,
                                                                 repr(held) if held else "空"), False)
            elif cmd == "use":
                self.use_item(arg, ln)
            elif cmd == "clearoutput":
                self.output_mark = len(w.outputs)
            elif cmd == "respawn":
                for p in w.players():
                    if arg and p.name != arg.strip():
                        continue
                    if not p.alive:
                        p.alive = True
                        p.health = p.max_health
                        sp = p.spawnpoint[0] if p.spawnpoint else w.world_spawn
                        p.pos = [sp[0] + 0.5, float(sp[1]), sp[2] + 0.5]
                        self.emit("[%s] ⚙ %s 已重生于 (%g, %g, %g)" % (ln.where, p.name, p.pos[0], p.pos[1], p.pos[2]),
                                  False)
            elif cmd == "as":
                a = arg.split()
                if a and a[0].lower() == "commandblock":
                    if len(a) not in (1, 4):
                        raise ValueError("用法：#sim:as commandblock <x y z>")
                    pos = [float(v) for v in a[1:4]] if len(a) == 4 else [0, -60, 0]
                    self.ctx = Context(w, None, (pos[0] + 0.5, pos[1], pos[2] + 0.5), origin="commandblock", perm=1)
                    self.emit("[%s] ⚙ 之后按命令方块 (%g, %g, %g) 执行（权限 1，无 @s）" % (ln.where, pos[0], pos[1], pos[2]),
                              False)
                elif a and a[0].lower() == "server":
                    self.ctx = Context(w, None, w.world_spawn, origin="server", perm=4)
                    self.emit("[%s] ⚙ 之后按服务器控制台执行（无 @s）" % ln.where, False)
                else:
                    sel = read_selector(Reader(arg))
                    ents = select(sel, self.ctx)
                    if not ents:
                        raise ValueError("找不到执行者 %s" % arg)
                    self.ctx = Context.of_entity(w, ents[0])
                    self.emit("[%s] ⚙ 之后由 %s 执行" % (ln.where, ents[0].label()), False)
            elif cmd == "conditional":
                self.pending_conditional = True
            elif cmd == "tick":
                if arg and not arg.strip().isdigit():
                    raise ValueError("用法：#sim:tick [刻数]")
                n = int(arg or 1)
                self._advance(n, ln)
                self.emit("[%s] ⚙ 推进 %d 刻（游戏刻 %d，时间 %d）" % (ln.where, n, w.gametime, w.time), False)
            elif cmd == "expect":
                self.expect(arg, ln)
            elif cmd == "dump":
                self.emit("[%s] ⚙ 世界状态：" % ln.where)
                self.emit(json.dumps(w.snapshot(), ensure_ascii=False, indent=1))
            elif cmd == "seed":
                w.rng.seed(int(arg))
            elif cmd == "endloop":
                raise ValueError("多余的 #sim:endloop（没有对应的 #sim:loop）")
            else:
                raise ValueError("未知的模拟器指令 #sim:%s" % cmd)
        except (ValueError, ParseError, ExecError) as e:
            self.directive_errors += 1
            self.emit("[%s] ⚠ 模拟器指令出错：%s" % (ln.where, getattr(e, "reason", None) or e))

    # ---------- 使用物品 ----------
    PROJECTILES = {"snowball": "snowball", "egg": "egg", "ender_pearl": "ender_pearl", "splash_potion": "splash_potion",
                   "lingering_potion": "lingering_potion", "experience_bottle": "xp_bottle", "trident": "thrown_trident",
                   "wind_charge": "wind_charge_projectile"}

    def use_item(self, arg, ln):
        """#sim:use <玩家> <物品> [飞行刻数]：玩家用主手物品（右键/投掷）。
        非创造模式扣 1 个；投掷物在眼睛位置生成对应实体，飞行若干刻（默认 20）后落地消失。"""
        m = re.match(r"^(\S+)\s+(\S+)(?:\s+(\d+))?$", arg.strip())
        if not m:
            raise ValueError("用法：#sim:use <玩家名> <物品> [飞行刻数]")
        w = self.world
        p = w.player(m.group(1))
        if p is None:
            raise ValueError("没有名为 %s 的玩家" % m.group(1))
        item = data.strip_ns(m.group(2))
        st = p.mainhand()
        if st is None or st.id != item:
            raise ValueError("%s 的主手（快捷栏第 %d 格）是 %s，不是 %s；先用 #sim:select 切换选中格" % (
                p.name, p.selected, repr(st) if st else "空", item))
        ch_before = len(w.changes)
        if p.gamemode != "creative":
            st.count -= 1
            if st.count <= 0:
                p.inventory[p.selected] = None
            w.change("item", "%s 使用 %s，剩余 %d 个" % (p.name, item, max(st.count, 0)))
        else:
            w.change("item", "%s 使用 %s（创造模式不消耗）" % (p.name, item))
        ent_type = self.PROJECTILES.get(item)
        if ent_type:
            eye = [p.pos[0], p.pos[1] + p.eye_height(), p.pos[2]]
            e = w.spawn(ent_type, eye, p.dim, rot=list(p.rot))
            e.ttl = int(m.group(3) or 20)
            e.owner = p.uid
            w.change("entity", "生成投掷物 %s 于 (%.1f, %.1f, %.1f)，%d 刻后落地消失" % (e.label(), eye[0], eye[1], eye[2],
                                                                                 e.ttl))
        self.emit("[%s] ⚙ %s 使用了 %s" % (ln.where, p.name, item), False)
        for kind, text in w.changes[ch_before:]:
            self.emit("    Δ " + text, False)

    # ---------- 时间 ----------
    def _advance(self, n, ln):
        """推进 n 刻：时间流逝，执行 tick.json 中的函数，以及到期的 schedule 函数。"""
        from .executor import _function, _FakeP
        w = self.world
        shown, hidden = 0, 0
        err_seen = set()
        for _ in range(n):
            w.gametime += 1
            if w.gamerules.get("dodaylightcycle", True):
                w.time += 1
                if w.time >= 24000:
                    w.time -= 24000
                    w.day += 1
            for e in list(w.entities):          # 投掷物飞行结束
                ttl = getattr(e, "ttl", None)
                if ttl is not None:
                    e.ttl = ttl - 1
                    if e.ttl <= 0 and e.alive:
                        w.remove(e)
                        w.change("entity", "%s 落地消失" % e.label())
            jobs = [(fn, Context(w, None, w.world_spawn, origin="server", perm=2), "tick.json")
                    for fn in getattr(w, "tick_functions", [])]
            due = [s for s in w.scheduled if s[0] <= w.gametime]
            w.scheduled = [s for s in w.scheduled if s[0] > w.gametime]
            jobs += [(fn, ctx, "schedule") for _, fn, ctx in due]
            for fn, ctx, why in jobs:
                ch_before = len(w.changes)
                out_before = len(w.outputs)
                ctx.func_counter = [0]
                r = _function(_FakeP(fn), ctx)
                changes = w.changes[ch_before:]
                outs = w.outputs[out_before:]
                bad = [t for ok, t in r.messages if not ok and not any(x in t for x in _normal_fail_texts())]
                for t in bad:
                    key = (fn, t.strip())
                    if key not in err_seen:
                        err_seen.add(key)
                        self.emit("[%s] ✘ /function %s（%s）：%s" % (ln.where, fn, why, t.strip()))
                if why == "tick.json" and not changes and not outs:
                    continue
                if why == "tick.json" and shown >= 3:
                    hidden += len(changes) + len(outs)
                    continue
                shown += 1
                self.emit("[%s] ⏰ 第 %d 刻 %s 执行函数 %s" % (ln.where, w.gametime, why, fn), False)
                if why == "schedule":
                    for ok, t in r.messages:
                        if ok:
                            self.emit("    " + t, False)
                for ch, tgt, text in outs:
                    if ch != "effect":
                        self.emit("    → %s(%s): %s" % (ch, tgt, text), False)
                for kind, text in changes:
                    self.emit("    Δ " + text, False)
        if hidden:
            self.emit("[%s] ⏰ tick.json 只展开了前 3 刻，之后的 %d 条变化/输出已省略" % (ln.where, hidden), False)

    # ---------- 循环 ----------
    def run(self, lines):
        i = 0
        while i < len(lines):
            ln = lines[i]
            low = ln.text.lower()
            if re.match(r"^#sim:loop\b", low):
                j, depth = i + 1, 1
                body = []
                while j < len(lines):
                    lj = lines[j].text.lower()
                    if re.match(r"^#sim:loop\b", lj):
                        depth += 1
                    elif lj.startswith("#sim:endloop"):
                        depth -= 1
                        if depth == 0:
                            break
                    body.append(lines[j])
                    j += 1
                if j >= len(lines):
                    self.directive_errors += 1
                    self.emit("[%s] ⚠ 模拟器指令出错：#sim:loop 缺少对应的 #sim:endloop，已跳过该循环" % ln.where)
                    i = len(lines)
                    continue
                args = ln.text[len("#sim:loop"):].split()
                if not args or not args[0].isdigit():
                    self.directive_errors += 1
                    self.emit("[%s] ⚠ 模拟器指令出错：用法 #sim:loop <轮数> [verbose]" % ln.where)
                    i = j + 1
                    continue
                self.run_loop(body, int(args[0]), ln, verbose="verbose" in [a.lower() for a in args[1:]])
                i = j + 1
                continue
            if low.startswith("#sim:"):
                self.directive(ln)
            elif not is_comment(ln.text):
                self.run_command(ln)
            i += 1
        return self

    def run_loop(self, body, n, ln, verbose=False):
        """循环体每轮执行一次并推进 1 刻（循环命令方块 / tick 函数）。默认只展开前 3 轮的明细，
        之后只显示语法错误、真实执行错误（不含条件不满足/无目标）与断言。"""
        self.emit("[%s] 🔁 循环 %d 轮（每轮 1 刻）" % (ln.where, n), False)
        self.loop_depth += 1
        seen_err = set()
        hidden_changes = 0
        try:
            for k in range(1, n + 1):
                start = len(self.out)
                self.run(body)
                produced = self.out[start:]
                del self.out[start:]
                detail = verbose or k <= 3
                keep, cur, show = [], None, False
                for line in produced:
                    if line.startswith("[") or line.startswith("  [") or line.startswith("  ——"):
                        cur = line
                        hard = any(m in line for m in ("✘ 语法", "❌", "✅", "⚠ 模拟器", "🔁"))
                        real_fail = "] ✘ /" in line          # “✘·” 为条件不满足/无目标，属正常
                        key = line.split("] ", 1)[-1]
                        if hard or (real_fail and key not in seen_err):
                            show = True
                            if real_fail:
                                seen_err.add(key)
                            keep.append(line)
                            cur = None
                        else:
                            show = False
                    elif line.strip().startswith(("Δ", "→")):
                        if detail:
                            if cur:
                                keep.append(cur)
                                cur = None
                            keep.append(line)
                        else:
                            hidden_changes += 1
                    elif show:
                        keep.append(line)
                if keep:
                    self.emit("  —— 第 %d 轮（游戏刻 %d）" % (k, self.world.gametime + 1))
                    self.out.extend("  " + x for x in keep)
                self._advance(1, ln)
        finally:
            self.loop_depth -= 1
        tail = "；第 4 轮起省略了 %d 条世界变化（加 verbose 查看全部）" % hidden_changes if hidden_changes else ""
        self.emit("[%s] 🔁 循环结束（游戏刻 %d）%s" % (ln.where, self.world.gametime, tail), False)

    # ---------- 断言 ----------
    def expect(self, arg, ln):
        w = self.world
        neg = False
        m0 = re.match(r"^not\s+(.*)$", arg.strip(), re.I)
        if m0:
            neg = True
            arg = m0.group(1)
        parts = arg.split(None, 1)
        kind = parts[0].lower() if parts else ""
        rest = parts[1] if len(parts) > 1 else ""
        ok, detail = False, ""
        if kind in ("success", "fail"):
            ok = (self.last_ok is True) if kind == "success" else (self.last_ok is False)
            detail = "上一条指令%s" % ("成功" if self.last_ok else "失败")
        elif kind == "score":
            m = re.match(r"^(.+?)\s+(\S+)\s+(\S+)$", rest)
            if not m:
                raise ValueError("用法：#sim:expect score <持有者> <记分项> <值或范围>")
            obj = m.group(2)
            if obj not in w.scoreboard.objectives:
                ok, detail = False, "记分项 %s 不存在" % obj
            else:
                sel = read_selector(Reader(m.group(1)), allow_wildcard=False)
                hs = holders(sel, self.ctx, obj)
                rng = parse_int_range(m.group(3))
                vals = [w.scoreboard.get(obj, h) for h in hs]
                ok = bool(hs) and all(v is not None and rng.test(v) for v in vals)
                detail = "%s 的 [%s] = %s，期望 %s" % (
                    ", ".join(w.holder_label(h) for h in hs) or "（没有匹配的对象）", obj,
                    ", ".join("无分数" if v is None else str(v) for v in vals) or "—", m.group(3))
        elif kind == "block":
            rd = Reader(rest)
            pos = read_position(rd)
            rd.skip_ws()
            s = rd.pos
            while rd.pos < len(rd.text) and rd.text[rd.pos] not in " [":
                rd.pos += 1
            name = data.strip_ns(rd.text[s:rd.pos])
            states = read_block_states(rd) if rd.text[rd.pos:].strip().startswith("[") else {}
            x, y, z = block_pos(pos, self.ctx)
            cur = w.get_block(self.ctx.dim, x, y, z)
            ok = cur[0] == name and all(cur[1].get(k) == v for k, v in states.items())
            detail = "(%d, %d, %d) 是 %s，期望 %s" % (x, y, z, fmt_block(cur), fmt_block((name, states)))
        elif kind == "count":
            m = re.match(r"^(.+?)\s+(\S+)$", rest)
            if not m:
                raise ValueError("用法：#sim:expect count <选择器> <值或范围>")
            ents = select(read_selector(Reader(m.group(1))), self.ctx)
            ok = parse_int_range(m.group(2)).test(len(ents))
            detail = "%s 匹配 %d 个，期望 %s" % (m.group(1), len(ents), m.group(2))
        elif kind in ("tag", "effect", "gamemode"):
            m = re.match(r"^(.+?)\s+(\S+)$", rest)
            if not m:
                raise ValueError("用法：#sim:expect %s <选择器> <值>" % kind)
            ents = select(read_selector(Reader(m.group(1))), self.ctx)
            v = m.group(2)
            if kind == "tag":
                ok = bool(ents) and all(v in e.tags for e in ents)
                detail = "%s（%d 个）都有标签 %s" % (m.group(1), len(ents), v)
            elif kind == "effect":
                v = data.strip_ns(v)
                ok = bool(ents) and all(v in e.effects for e in ents)
                detail = "%s（%d 个）都有效果 %s：%s" % (m.group(1), len(ents), v,
                                                   "; ".join("%s=%s" % (e.label(), sorted(e.effects)) for e in ents))
            else:
                gm = GAMEMODES.get(v.lower())
                ok = bool(ents) and all(e.gamemode == gm for e in ents)
                detail = "%s 的游戏模式为 %s，期望 %s" % (m.group(1), ", ".join(e.gamemode for e in ents), gm)
        elif kind == "item":
            m = re.match(r"^(.+?)\s+(\S+)\s+(\S+)$", rest)
            if not m:
                raise ValueError("用法：#sim:expect item <选择器> <物品> <数量范围>")
            ents = select(read_selector(Reader(m.group(1))), self.ctx)
            item = data.strip_ns(m.group(2))
            rng = parse_int_range(m.group(3))
            counts = [sum(s.count for _, _, s in e.all_slots() if s is not None and s.id == item)
                      - (e.mainhand().count if e.mainhand() is not None and e.mainhand().id == item else 0)
                      for e in ents]
            ok = bool(ents) and all(rng.test(c) for c in counts)
            detail = "%s 持有 %s 数量 %s，期望 %s" % (m.group(1), item, counts, m.group(3))
        elif kind == "pos":
            m = re.match(r"^(\S+)\s+(.+)$", rest)
            if not m:
                raise ValueError("用法：#sim:expect pos <选择器> <x y z>（按方块坐标比较）")
            sel_text, pos_text = m.group(1), m.group(2)
            ents = select(read_selector(Reader(sel_text)), self.ctx)
            want = block_pos(read_position(Reader(pos_text)), self.ctx)
            got = [[int(v // 1) for v in e.pos] for e in ents]
            ok = bool(ents) and all(g == want for g in got)
            detail = "%s 位于 %s，期望 %s" % (sel_text, got, want)
        elif kind in ("output", "output-new"):
            # 可选接收者：#sim:expect output @a[name=Bob] 文本（以 @ 开头的第一个词视为选择器）
            text, who = rest, None
            mo = re.match(r"^(@\S+)\s+(.+)$", rest)
            if mo:
                who = select(read_selector(Reader(mo.group(1))), self.ctx)
                text = mo.group(2)
            start = self.output_mark if kind == "output-new" else 0
            pool = w.outputs[start:]
            if who is not None:
                names_ = set(e.name for e in who if e.is_player)
                pool = [o for o in pool if o[1] in names_ or o[1] == "@a"]
            ok = any(text in t for _, _, t in pool)
            scope = "新输出" if kind == "output-new" else "输出"
            target = ("发给 %s 的" % ", ".join(e.label() for e in who)) if who is not None else ""
            detail = "%s%s中%s包含“%s”" % (target, scope, "" if ok else "不", text)
            if kind == "output-new":
                self.output_mark = len(w.outputs)
        else:
            raise ValueError("未知的断言类型 %s" % kind)
        if neg:
            ok = not ok
            detail = "（取反）" + detail
        if ok:
            self.assert_pass += 1
        else:
            self.assert_fail += 1
        self.emit("[%s] %s 断言：%s" % (ln.where, "✅" if ok else "❌", detail))

    def summary(self):
        s = "共 %d 条指令：成功 %d，执行失败 %d，语法错误 %d" % (
            self.exec_ok + self.exec_fail + self.syntax_errors + self.loop_normal_fail,
            self.exec_ok, self.exec_fail, self.syntax_errors)
        if self.loop_normal_fail:
            s += "（另有循环中条件不满足/无目标 %d 次，属正常）" % self.loop_normal_fail
        if self.assert_pass or self.assert_fail:
            s += "；断言通过 %d，失败 %d" % (self.assert_pass, self.assert_fail)
        if self.directive_errors:
            s += "；模拟器指令错误 %d" % self.directive_errors
        return s


DEFAULT_SELF = {"kill": "target", "gamemode": "player", "clear": "player", "xp": "player", "spawnpoint": "player",
                "clearspawnpoint": "player"}


def _rawtext_self_refs(obj, path="rawtext"):
    """找出 rawtext 中引用 @s 的 selector / score.name，返回位置描述列表。"""
    found = []
    if isinstance(obj, list):
        for x in obj:
            found.extend(_rawtext_self_refs(x, path))
    elif isinstance(obj, dict):
        sel = obj.get("selector")
        if isinstance(sel, str) and re.match(r"^\s*@s(\[|\s*$)", sel):
            found.append("selector")
        sc = obj.get("score")
        if isinstance(sc, dict) and isinstance(sc.get("name"), str) and re.match(r"^\s*@s(\[|\s*$)", sc["name"]):
            found.append("score.name")
        for k in ("rawtext", "with"):
            if k in obj:
                found.extend(_rawtext_self_refs(obj[k], path))
    return found


def _commandblock_self_warnings(p):
    """命令方块来源下 @s / 省略目标（默认 @s）的写法几乎都是错的。execute as/at 之后的 @s 除外。"""
    out = []
    if p.chain is not None:
        has_as = any(s.keyword in ("as",) for s in p.chain)
        for s in p.chain:
            if s.keyword == "as":
                break
            for a in s.args:
                if getattr(a.value, "kind", None) == "@s":
                    out.append("命令方块中没有执行者，execute 中第一个 as 之前的 @s 选不到任何东西")
        if not has_as and p.chain and p.chain[-1].run is not None:
            out.extend(_commandblock_self_warnings(p.chain[-1].run))
        return out
    for a in p.args:
        if getattr(a.value, "kind", None) == "@s":
            out.append("命令方块中没有执行者，@s 选不到任何东西；请改用 @p，或 execute as <目标> run ...")
            break
    for a in p.args:
        kind = a.spec.get("kind")
        if kind in ("message", "rawtext") and isinstance(a.value, str) and re.search(r"@s(?![a-zA-Z])", a.value):
            out.append("消息文本里的 @s 在命令方块中会显示为空（没有执行者）；请改用 @p 或玩家选择器")
        elif kind == "json" and a.spec.get("name") in ("raw json message", "raw json titleText"):
            for where in _rawtext_self_refs(a.value):
                out.append("rawtext 的 %s 写了 @s，命令方块中没有执行者，会显示为空；请改用 @p，"
                           "或先 execute as <玩家> run ...（分数显示给每个读者自己可用 \"name\":\"*\"）" % where)
    key = DEFAULT_SELF.get(p.name)
    if key and not p.has(key):
        out.append("省略目标时默认是 @s，而命令方块没有执行者；请写明目标（如 @p）")
    if p.name == "teleport" and not p.has("victim"):
        out.append("tp 省略被传送者时默认是 @s，命令方块中会失败；请写成 tp <目标> <位置>")
    return out


def check_lines(lines, origin="player"):
    """仅语法与语义检查（不执行）。返回 (输出行, 错误数, 警告数)。"""
    from .executor import availability_error
    out, nerr, nwarn = [], 0, 0
    ctx = Context(World(), None, (0, 0, 0), perm={"commandblock": 1, "function": 2}.get(origin, 4), origin=origin)
    for ln in lines:
        if ln.text.lower().startswith("#sim:") or is_comment(ln.text):
            continue
        try:
            p = parse_command(ln.text)
        except CommandError as e:
            nerr += 1
            out.append("[%s] ✘ %s" % (ln.where, ln.text))
            out.append("    " + e.message)
            if e.hint:
                out.append("    提示：" + e.hint)
            continue
        msgs = list(p.errors)
        inner = p
        while inner.chain and inner.chain[-1].run is not None:
            inner = inner.chain[-1].run
        for q in {id(p): p, id(inner): inner}.values():
            av = availability_error(q.name, q.cdef, ctx)
            if av:
                msgs.extend(t for _, t in av.messages)
        warns = list(p.warnings)
        for q in {id(p): p, id(inner): inner}.values():
            if q.cdef.get("availability") == "unconfirmed":
                warns.append("/%s 在官方 1.21.120 公开语法表里没有，可能需要开启实验玩法；"
                             "网易版能否使用未确认，交付前请实测或换用其他写法" % q.name)
        if origin == "commandblock":
            warns.extend(_commandblock_self_warnings(p))
        if msgs:
            nerr += 1
            out.append("[%s] ✘ %s" % (ln.where, ln.text))
            out.extend("    " + m for m in msgs)
        elif warns:
            nwarn += 1
            out.append("[%s] ⚠ %s" % (ln.where, ln.text))
        else:
            out.append("[%s] ✔ %s" % (ln.where, ln.text))
        for w_ in warns:
            out.append("    ⚠ " + w_)
    return out, nerr, nwarn
