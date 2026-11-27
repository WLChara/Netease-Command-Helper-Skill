# -*- coding: utf-8 -*-
"""命令方块方案生成器（雪球菜单专题自带，也适用于其他“多条链”的命令方块系统）。

用法（路径相对于本 Skill 目录）：
  py -3 scenarios/snowball-menu/build.py <方块源文件.src> [--tpl 场景模板.tpl] [--out 输出目录（源文件在 Skill 目录里时必填）] [--run]

输出（文件名前缀 = 源文件名）：
  <名>_check.mcfunction     全部方块指令，给 sim.py check --origin commandblock
  <名>_scenario.mcfunction  场景模板展开宏之后的结果（给了 --tpl 才生成）
  <名>_blocks.md            逐块摆放表：位置、朝向、类型、条件、红石、刻延迟、指令、备注
  --run                     生成后自动执行语法检查和场景，只打印汇总、断言失败和警告

源文件格式：
  ## CHAIN <名字> | <首块类型：脉冲/循环> | <红石> | <刻延迟> | <起点 x y z> | <说明>
  之后每行一条指令 = 一个方块；首行是首块，其余都是“连锁·无条件·保持开启·0 刻”（本格式不用“有条件”方块）
  "# " 开头的注释行作为备注挂到下一个方块上；空行和其他 # 行忽略
  摆放：蛇形，每行 16 块，偶数行向东 (+X)、奇数行向西 (-X)，每行最后一块朝上 (+Y)

场景模板里的宏：
  @@INIT@@          运行所有“脉冲”链一次
  @@TICKS n@@       运行 n 刻：每刻按源文件顺序运行所有“刻延迟 0 的循环”链
  @@TIMER n@@       运行 n 次所有“刻延迟 > 0 的循环”链（每次代表一个延迟周期）
  @@CHAIN 名字@@    单独运行某条链一次
  @@THROW 玩家@@    扔出主手里的雪球（#sim:use：生存模式扣 1 个、创造模式不扣，在眼睛处生成雪球实体）+ 1 刻
  @@UP 玩家@@ / @@DOWN 玩家@@   抬头/低头 1 刻，再回到平视 1 刻
  @@PITCH 玩家 角度@@           只改俯仰角（-90 朝上，90 朝下）
场景模板里直接写 #sim:select <玩家> 8，让玩家手持快捷栏最右格的菜单雪球；方案原文不做任何替换。
"""
import argparse
import io
import os
import re
import subprocess
import sys

try:
    sys.stdout.reconfigure(encoding="utf-8")
except AttributeError:  # Python < 3.7
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")

ROW = 16


def die(msg):
    print("错误：" + msg)
    sys.exit(2)

HERE = os.path.dirname(os.path.abspath(__file__))
SIM = os.path.join(os.path.dirname(os.path.dirname(HERE)), "scripts", "sim.py")


def parse(path):
    chains, cur, note = [], None, []
    for raw in io.open(path, encoding="utf-8"):
        line = raw.rstrip("\n")
        if line.startswith("## CHAIN"):
            parts = [s.strip() for s in line[len("## CHAIN"):].split("|")]
            if len(parts) != 6:
                die("链头格式错误（应有 6 段，用 | 分隔）：" + line)
            name, kind, rs, delay, pos, desc = parts
            cur = {"name": name, "kind": kind, "rs": rs, "delay": int(delay),
                   "pos": [int(v) for v in pos.split()], "desc": desc, "blocks": []}
            chains.append(cur)
            note = []
        elif line.startswith("#") or not line.strip():
            if cur is not None and line.startswith("# "):
                note.append(line[2:].strip())
        elif cur is not None:
            cur["blocks"].append({"cmd": line.strip(), "note": " ".join(note)})
            note = []
    return chains


def layout(chain):
    x0, y0, z0 = chain["pos"]
    n = len(chain["blocks"])
    for i, b in enumerate(chain["blocks"]):
        row, col = divmod(i, ROW)
        east = row % 2 == 0
        b["x"], b["y"], b["z"] = x0 + (col if east else ROW - 1 - col), y0 + row, z0
        if i == n - 1:
            b["facing"] = "任意（末尾）"
        elif col == ROW - 1:
            b["facing"] = "上 (+Y)"
        else:
            b["facing"] = "东 (+X)" if east else "西 (-X)"
        if i == 0:
            b["type"], b["rs"], b["delay"] = chain["kind"], chain["rs"], str(chain["delay"])
        else:
            b["type"], b["rs"], b["delay"] = "连锁", "保持开启", "0"


def main():
    ap = argparse.ArgumentParser(description="命令方块方案生成器")
    ap.add_argument("src")
    ap.add_argument("--tpl")
    ap.add_argument("--out")
    ap.add_argument("--run", action="store_true")
    a = ap.parse_args()

    chains = parse(a.src)
    for c in chains:
        layout(c)
    by = {c["name"]: c for c in chains}
    stem = os.path.splitext(os.path.basename(a.src))[0]
    skill_dir = os.path.dirname(os.path.dirname(HERE))
    src_dir = os.path.dirname(os.path.abspath(a.src))
    if not a.out and os.path.normcase(src_dir).startswith(os.path.normcase(skill_dir)):
        die("源文件在 Skill 目录里：请用 --out 指定输出目录（例如用户工程或临时目录），"
                         "不要把生成文件写进 Skill。")
    out_dir = a.out or src_dir
    if not os.path.isdir(out_dir):
        os.makedirs(out_dir)
    p_check = os.path.join(out_dir, stem + "_check.mcfunction")
    p_scen = os.path.join(out_dir, stem + "_scenario.mcfunction")
    p_md = os.path.join(out_dir, stem + "_blocks.md")

    with io.open(p_check, "w", encoding="utf-8") as f:
        for c in chains:
            f.write("# ==== %s ====\n" % c["name"])
            for b in c["blocks"]:
                f.write(b["cmd"] + "\n")

    def body(c):
        x, y, z = c["pos"]
        return ["#sim:as commandblock %d %d %d" % (x, y, z)] + [b["cmd"] for b in c["blocks"]]

    ticking = [c for c in chains if c["kind"] == "循环" and c["delay"] == 0]
    timers = [c for c in chains if c["kind"] == "循环" and c["delay"] > 0]
    pulses = [c for c in chains if c["kind"] != "循环"]

    def tick_body():
        out = []
        for c in ticking:
            out += body(c)
        return out

    def expand(line):
        m = re.match(r"\s*@@(\w+)\s*(.*?)@@\s*$", line)
        if not m:
            return [line]
        mac, arg = m.group(1), m.group(2).strip()
        if mac == "INIT":
            return sum((body(c) for c in pulses), [])
        if mac == "CHAIN":
            if arg not in by:
                die("场景模板引用了不存在的链：" + arg)
            return body(by[arg])
        if mac == "TICKS":
            return ["#sim:loop %s" % (arg or "1")] + tick_body() + ["#sim:endloop"]
        if mac == "TIMER":
            return ["#sim:loop %s" % (arg or "1")] + sum((body(c) for c in timers), []) + ["#sim:endloop"]
        if mac == "THROW":
            return ["#sim:use %s snowball" % arg] + expand("@@TICKS 1@@")
        if mac in ("UP", "DOWN"):
            pitch = -80 if mac == "UP" else 80
            return (["#sim:as server", "execute as %s at @s run tp @s ~ ~ ~ ~ %d" % (arg, pitch)]
                    + expand("@@TICKS 1@@")
                    + ["#sim:as server", "execute as %s at @s run tp @s ~ ~ ~ ~ 0" % arg]
                    + expand("@@TICKS 1@@"))
        if mac == "PITCH":
            who, p = arg.split()
            return ["#sim:as server", "execute as %s at @s run tp @s ~ ~ ~ ~ %s" % (who, p)]
        die("未知宏 @@%s@@" % mac)

    if a.tpl:
        out = []
        for line in io.open(a.tpl, encoding="utf-8"):
            out += expand(line.rstrip("\n"))
        with io.open(p_scen, "w", encoding="utf-8") as f:
            f.write("\n".join(out) + "\n")

    total = sum(len(c["blocks"]) for c in chains)
    with io.open(p_md, "w", encoding="utf-8") as f:
        f.write("# %s：逐块摆放表\n\n" % stem)
        f.write("由 `build.py` 从 `%s` 生成，共 %d 个命令方块。坐标是示例；整体平移时所有坐标一起平移，"
                "并同步修改指令里写死的坐标（如 `tickingarea`）。\n\n" % (os.path.basename(a.src), total))
        f.write("蛇形排布：每行 16 块，偶数行向东 (+X)，奇数行向西 (-X)，每行最后一块朝上 (+Y) 接到上一层。"
                "除首块外全部是 **连锁 · 无条件 · 保持开启 · 0 刻**，不使用“有条件”方块。\n\n")
        for c in chains:
            f.write("## 链 `%s`（%d 块）：%s\n\n" % (c["name"], len(c["blocks"]), c["desc"]))
            f.write("| # | 位置 | 朝向 | 类型 | 条件 | 红石 | 刻延迟 | 指令 | 备注 |\n|---|---|---|---|---|---|---|---|---|\n")
            for i, b in enumerate(c["blocks"], 1):
                f.write("| %d | %d %d %d | %s | %s | 无条件 | %s | %s | `%s` | %s |\n" % (
                    i, b["x"], b["y"], b["z"], b["facing"], b["type"], b["rs"], b["delay"],
                    b["cmd"].replace("|", "\\|"), b["note"].replace("|", "\\|")))
            f.write("\n")
    print("链：" + "，".join("%s %d 块" % (c["name"], len(c["blocks"])) for c in chains) + "；合计 %d 块" % total)
    print("已生成：%s、%s%s" % (p_check, p_md, ("、" + p_scen) if a.tpl else ""))

    if a.run:
        env = dict(os.environ, PYTHONIOENCODING="utf-8")
        rc = 0
        r = subprocess.run([sys.executable, SIM, "check", p_check, "--origin", "commandblock"],
                           stdout=subprocess.PIPE, stderr=subprocess.STDOUT, env=env)
        lines = r.stdout.decode("utf-8", "replace").splitlines()
        for ln in lines:
            if not re.search(r"\] ✔ ", ln):
                print("[check] " + ln)
        rc |= r.returncode
        if a.tpl:
            r = subprocess.run([sys.executable, SIM, "run", p_scen], stdout=subprocess.PIPE,
                               stderr=subprocess.STDOUT, env=env)
            text = r.stdout.decode("utf-8", "replace")
            with io.open(p_scen.replace(".mcfunction", ".log"), "w", encoding="utf-8") as f:
                f.write(text)
            for ln in text.splitlines():
                if "❌" in ln or "⚠ 模拟器" in ln or "✘ 语法" in ln or ln.startswith("—— 共"):
                    print("[run] " + ln)
            warns = sorted(set(l.strip() for l in text.splitlines() if l.strip().startswith("⚠ ")))
            for w in warns:
                print("[run] " + w)
            tl = text.splitlines()
            kinds = {}
            for i, ln in enumerate(tl):
                if "] ✘ /" in ln:
                    nxt = tl[i + 1] if i + 1 < len(tl) else ""
                    msg = nxt.strip()
                    if not nxt.startswith("    ") or msg.startswith(("[", "→", "Δ")):
                        msg = "（没有给出原因）"
                    kinds[msg] = kinds.get(msg, 0) + 1
            if kinds:
                print("[run] 执行失败的原因（逐条看，确认都是预期的空操作）：" +
                      "；".join("%s ×%d" % (k, n) for k, n in sorted(kinds.items(), key=lambda x: -x[1])))
            print("[run] 完整输出：" + p_scen.replace(".mcfunction", ".log"))
            rc |= r.returncode
        sys.exit(rc)


if __name__ == "__main__":
    main()
