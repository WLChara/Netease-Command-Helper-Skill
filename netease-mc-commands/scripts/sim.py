# -*- coding: utf-8 -*-
"""
网易版我的世界指令模拟器（基于网易版 1.21.120 指令表）。零依赖，Python 3.7+。

用法（Windows 下用 py -3，其他系统用 python3）：
  sim.py check  <文件...> | -c "<指令>" [-c ...] [--origin player|commandblock|function]
  sim.py run    <文件...> | -c "<指令>" [--functions <行为包functions目录>] [--origin commandblock] [--no-player] [--seed N]
  sim.py syntax [指令名]            查看指令全部可用写法；不带参数列出所有指令
  sim.py find   <关键词>            按中文名或 ID 搜索物品/方块/实体/状态效果/附魔
  sim.py enum   <枚举名>            列出枚举取值（如 GameMode、Block、EntityEquipmentSlot）
退出码：语法错误、断言失败、模拟器指令错误或函数加载错误为 1；
        run --strict 遇到没有可靠模型的行为（只记录的指令、未验证的网易语义等）时停止并返回 2；否则为 0。
"""
import argparse
import io
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

from mcsim import data  # noqa: E402
from mcsim.parser import active_overloads, describe_overload  # noqa: E402
from mcsim.runner import Runner, read_lines, check_lines, load_functions  # noqa: E402
from mcsim.world import World  # noqa: E402
from mcsim.reader import UnsupportedSimulationError  # noqa: E402


def _utf8_stdout():
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except AttributeError:
        sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")


def gather(args):
    lines = []
    for f in args.files or []:
        lines.extend(read_lines(path=f))
    for i, c in enumerate(args.command or [], 1):
        for ln in read_lines(text=c, source="-c%d" % i):
            lines.append(ln)
    return lines


def cmd_check(args):
    lines = gather(args)
    out, nerr, nwarn = check_lines(lines, args.origin)
    print("\n".join(out))
    print("—— 检查完成：%d 条指令，%d 处错误，%d 处警告" % (
        sum(1 for l in lines if not l.text.startswith("#")), nerr, nwarn))
    return 1 if nerr else 0


def cmd_run(args):
    world = World(seed=args.seed)
    world.strict = args.strict
    function_errors = 0
    if args.functions:
        for name, n, errs in load_functions(world, args.functions):
            mark = "✘" if errs else "✔"
            function_errors += len(errs)
            print("函数 %s %s（%d 条）" % (mark, name, n))
            for e in errs:
                print("    " + e + "  ← 游戏不会加载此函数")
    r = Runner(world, default_player=not args.no_player, origin=args.origin, quiet=args.quiet)
    try:
        r.run(gather(args))
    except UnsupportedSimulationError as e:
        print("\n".join(r.out))
        print("—— 严格模式停止：%s。这部分逻辑无法离线确认，请在目标游戏中实测。" % e)
        return 2
    print("\n".join(r.out))
    print("—— " + r.summary())
    if args.dump:
        import json
        print(json.dumps(world.snapshot(), ensure_ascii=False, indent=1))
    return 1 if (r.syntax_errors or r.assert_fail or r.directive_errors or function_errors) else 0


AVAIL = {"standard": "标准", "education": "教育版", "dedicated_server": "专用服务器控制台", "debug": "调试",
         "unconfirmed": "未确认（可能需要实验玩法）"}
PERM = {0: "任何人", 1: "游戏主管(命令方块/OP)", 2: "管理员", 3: "主机", 4: "所有者"}


def cmd_syntax(args):
    if not args.name:
        groups = {}
        for n, c in data.commands().items():
            groups.setdefault(c["availability"], []).append(n)
        for k in ("standard", "education", "dedicated_server", "debug", "unconfirmed"):
            print("【%s】%s" % (AVAIL[k], " ".join(sorted(groups.get(k, [])))))
        ne = [n for n, c in data.commands().items() if c.get("netease_only")]
        print("【网易特有】%s" % " ".join(sorted(ne)))
        return 0
    name, c = data.find_command(args.name.lstrip("/"))
    if c is None:
        print("未知的指令：%s" % args.name)
        return 1
    print("/%s  — %s" % (name, c.get("description") or ""))
    print("别名：%s；权限：%s；可用性：%s%s；命令方块可用：%s；需要作弊：%s" % (
        ", ".join(c["aliases"]) or "无", PERM.get(c["permission"], c["permission"]), AVAIL[c["availability"]],
        "（网易特有）" if c.get("netease_only") else "", "是" if c["usable_in_command_block"] else "否",
        "是" if c["requires_cheats"] else "否"))
    for i, ov in active_overloads(c, include_legacy=args.all):
        tag = "  [旧版 v%s]" % ov["version"] if ov.get("legacy") else ""
        print("  " + describe_overload(name, ov) + tag)
    if args.verbose:
        seen = set()
        for i, ov in active_overloads(c, include_legacy=args.all):
            for p in ov["params"]:
                if p["kind"] == "enum" and not p.get("values") and p["enum"] not in seen:
                    seen.add(p["enum"])
                    en = data.enums().get(p["enum"], {})
                    vals = en.get("values", [])
                    if vals and len(vals) <= 40:
                        print("    %s = %s" % (p["enum"], " | ".join(vals)))
    return 0


def cmd_find(args):
    kw = args.keyword.lower()
    found = 0
    for label, table in (("物品", data.items()), ("方块", data.blocks()), ("实体", data.entities()),
                         ("状态效果", data.effects()), ("附魔", data.enchantments())):
        for k, v in table.items():
            zh = (v or {}).get("zh") or ""
            if kw in k.lower() or (zh and kw in zh.lower()):
                extra = ""
                if label == "附魔":
                    extra = "  最高 %s 级" % v.get("max_level")
                if label == "方块" and v.get("states"):
                    extra = "  状态：" + ", ".join("%s=%s" % (s, "|".join(map(str, vals[:6])) + ("…" if len(vals) > 6 else ""))
                                                for s, vals in v["states"].items())
                print("%s  %-36s %s%s" % (label, k, zh, extra))
                found += 1
                if found >= args.limit:
                    print("…（结果过多，已截断；用 --limit 调整）")
                    return 0
    if not found:
        print("没有找到“%s”" % args.keyword)
    return 0


def cmd_enum(args):
    en = data.enums().get(args.name)
    if en is None:
        cands = [n for n in data.enums() if args.name.lower() in n.lower()]
        print("没有名为 %s 的枚举。相近：%s" % (args.name, ", ".join(cands[:20])))
        return 1
    vals = en.get("values", [])
    print("%s（%d 个取值%s）" % (args.name, len(vals), "，动态" if en.get("dynamic") else ""))
    print(" ".join(vals))
    return 0


def main(argv=None):
    _utf8_stdout()
    ap = argparse.ArgumentParser(description="网易版我的世界指令模拟器")
    sub = ap.add_subparsers(dest="sub")
    for nm in ("check", "run"):
        s = sub.add_parser(nm)
        s.add_argument("files", nargs="*")
        s.add_argument("-c", "--command", action="append", help="直接给出一条指令，可多次使用")
        s.add_argument("--origin", default="player", choices=["player", "commandblock", "function", "server"])
        if nm == "run":
            s.add_argument("--functions", help="行为包 functions 目录（供 /function 与 schedule 使用）")
            s.add_argument("--no-player", action="store_true", help="不自动添加默认玩家 Steve")
            s.add_argument("--seed", type=int, default=0)
            s.add_argument("--dump", action="store_true", help="结束后打印世界状态")
            s.add_argument("--strict", action="store_true",
                           help="遇到没有可靠模型的行为（只记录的指令、未验证的网易语义等）时停止验证，退出码 2")
            s.add_argument("--quiet", action="store_true",
                           help="只输出断言结果、语法错误、非预期的执行错误和模拟器指令错误")
    s = sub.add_parser("syntax")
    s.add_argument("name", nargs="?")
    s.add_argument("--all", action="store_true", help="同时显示旧版本语法")
    s.add_argument("-v", "--verbose", action="store_true", help="展开枚举取值")
    s = sub.add_parser("find")
    s.add_argument("keyword")
    s.add_argument("--limit", type=int, default=60)
    s = sub.add_parser("enum")
    s.add_argument("name")
    args = ap.parse_args(argv)
    if args.sub == "check":
        return cmd_check(args)
    if args.sub == "run":
        return cmd_run(args)
    if args.sub == "syntax":
        return cmd_syntax(args)
    if args.sub == "find":
        return cmd_find(args)
    if args.sub == "enum":
        return cmd_enum(args)
    ap.print_help()
    return 0


if __name__ == "__main__":
    sys.exit(main())
