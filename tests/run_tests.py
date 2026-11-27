# -*- coding: utf-8 -*-
"""
回归测试：py -3 tests/run_tests.py
1) 解析用例：每条 (指令, 是否应解析成功)
2) 场景用例：tests/scenarios/*.mcfunction 中的 #sim:expect 断言必须全部通过
"""
import io
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "netease-mc-commands", "scripts"))
try:
    sys.stdout.reconfigure(encoding="utf-8")
except AttributeError:
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")

from mcsim.parser import parse_command, CommandError  # noqa: E402
from mcsim.runner import Runner, read_lines, load_functions  # noqa: E402
from mcsim.world import World  # noqa: E402

PARSE_CASES = [
    # (指令, 应成功)
    ("give @p diamond_sword", True),
    ("give @p minecraft:diamond 64 0", True),
    ('give @a iron_pickaxe 1 0 {"minecraft:can_destroy":{"blocks":["stone"]}}', True),
    ("tp @s ~ ~10 ~", True),
    ("tp @s ~~10~", True),
    ("tp @s ^ ^ ^5", True),
    ("tp @s ^ ~ ^5", False),                       # ^ 与 ~ 混用
    ("tp @e[type=zombie] @p", True),
    ("tp @s 0 64 0 facing @p", True),
    ("teleport @s 0 64 0 90 0", True),
    ("execute as @a at @s run tp ~ ~1 ~", True),
    ("execute as @a at @s anchored eyes positioned ^ ^ ^3 run particle minecraft:basic_flame_particle ~ ~ ~", True),
    ("execute if block ~ ~-1 ~ stone run say yes", True),
    ('execute if block ~ ~-1 ~ oak_log ["pillar_axis"="y"] run say 1', True),
    ('execute if block ~ ~-1 ~ wool ["color"="red"] run say 1', True),    # 旧方块名：中国版保留数据值，只警告
    ('execute if block ~ ~ ~ stone ["foo"="bar"] run say x', False),        # 方块状态不存在
    ("setblock ~ ~ ~ wool 14", True),                                       # 同上，只警告
    ("setblock ~ ~ ~ wol 14", False),                                       # 拼错的 ID 仍报错
    ("testfor @a[scores={kills=1..,kills=..5}]", True),                    # 同一记分项多次：取交集
    ("testfor @n[type=zombie]", True),                                      # @n 可解析（网易未核实，警告）
    ("setblock ~ ~ ~ red_wool", True),
    ("enchant @s 9 5", True),                                               # 数字附魔 ID
    ('give @p diamond_sword 1 0 {"ench":[{"id":16,"lvl":5}]}', False),     # 不支持 NBT
    ('give @p diamond_pickaxe 1 0 {"minecraft:can_destroy":{"blocks":["stone"]},"minecraft:item_lock":{"mode":"lock_in_slot"}}', True),
    ('tellraw @a {"text":"hi"}', False),                                    # Java 写法
    ('tellraw @a {"rawtext":[{"text":"hi","color":"gold"}]}', True),       # 只警告
    ("tp @c ~ ~1 ~", False),                                                # 教育版选择器
    ("testfor @a[hasitem={item=apple,data=abc}]", False),
    ("testfor @a[hasitem={item=snowball,slot=8,quantity=0}]", False),            # slot 必须配 location
    ("testfor @a[hasitem={item=snowball,location=slot.hotbar,slot=8,quantity=0}]", True),
    ("scoreboard players set @a[scores={kills=5.5..}] rank 1", False),
    ("scoreboard players set @a[score_kills_min=5] rank 1", False),
    ("kill @e[type=zombiee]", False),
    ("kill @e[type=mymod:boss]", True),
    ("give @p mymod:magic_wand", True),
    ("execute unless entity @e[type=zombie,r=10] run say safe", True),
    ("execute if entity @a[tag=vip]", True),           # 末尾的 if 可以终止
    ("execute as @a", False),                        # as 后缺子命令
    ("execute if score @s a = @s b run say eq", True),
    ("execute if score @s a matches ..-1 run say neg", True),
    ("execute if score @s a == @s b run say x", False),
    ("execute store result score @s a run say x", False),   # Bedrock 没有 store
    ("execute @a ~ ~ ~ say old", False),              # 旧语法
    ("execute in nether run tp @s 0 64 0", True),
    ("execute in dm5 run say 网易自定义维度", True),
    ("execute rotated as @p run tp @s ^ ^ ^1", True),
    ("execute facing entity @p eyes run tp @s ^ ^ ^0.5", True),
    ("execute align xz run summon armor_stand ~0.5 ~ ~0.5", True),
    ("scoreboard objectives add kills dummy", True),
    ('scoreboard objectives add kills dummy "击杀"', True),
    ("scoreboard objectives setdisplay sidebar kills ascending", True),
    ("scoreboard objectives setdisplay belowname kills", True),
    ("scoreboard objectives setdisplay belowname kills ascending", False),
    ("scoreboard players set @a kills 0", True),
    ("scoreboard players set * kills 0", True),
    ("scoreboard players set #global kills 0", True),
    ("scoreboard players add @s kills 1.5", False),
    ("scoreboard players operation @s a %= #ten a", True),
    ("scoreboard players operation @s a ^= @s b", False),
    ("scoreboard players random @s a 1 6", True),
    ("scoreboard players test @s a 1 *", True),
    ("tag @s add vip", True),
    ("tag @s list", True),
    ("effect @a speed 30 1 true", True),
    ("effect @a speed infinite 1", True),
    ("effect @a clear", True),
    ("effect @a clear speed", True),
    ("summon zombie ~ ~ ~", True),
    ("summon zombie ~ ~ ~ 0 0 minecraft:entity_born 名字", True),
    ("summon zombie 名字 ~ ~ ~", True),
    ("summon zombie ~ ~ ~ minecraft:entity_born", False),   # 新版本需先给 yRot xRot
    ("setblock ~ ~ ~ stone", True),
    ('setblock ~ ~ ~ oak_log ["pillar_axis"="x"]', True),
    ('setblock ~ ~ ~ oak_log["pillar_axis"="x"] keep', True),
    ("setblock ~ ~ ~ stone delete", True),           # 网易特有模式
    ("fill ~-5 ~ ~-5 ~5 ~5 ~5 air replace stone", True),
    ("fill ~ ~ ~ ~5 ~5 ~5 glass hollow", True),
    ("clone ~ ~ ~ ~5 ~5 ~5 ~10 ~ ~ masked move", True),
    ("gamemode creative", True),
    ("gamemode 1 @a", True),
    ("gamemode sp @a", False),
    ("gamerule keepInventory true", True),
    ("gamerule doDaylightCycle false", True),
    ("gamerule notarule true", False),
    ("time set noon", True),
    ("time add 1000", True),
    ("time query daytime", True),
    ("weather thunder 600", True),
    ("xp 10L @p", True),
    ("xp -5L @p", True),
    ("schedule delay add my:func 20t", True),
    ("schedule delay add my:func 5s append", True),
    ("schedule delay add my:func 5m", False),
    ("schedule on_area_loaded add 0 0 0 10 10 10 my:func", True),
    ('tellraw @a {"rawtext":[{"text":"你好 "},{"selector":"@s"}]}', True),
    ('titleraw @a actionbar {"rawtext":[{"score":{"name":"*","objective":"kills"}}]}', True),
    ("title @a title 欢迎", True),
    ("title @a times 10 70 20", True),
    ("say 你好 @a", True),
    ("tell @p 悄悄话", True),
    ("msg @p 悄悄话", True),
    ("kill @e[type=!player]", True),
    ("kill @e[type=item,r=10,c=5]", True),
    ("kill @e[rm=5,r=3]", False),                     # rm > r
    ("kill @e[foo=1]", False),
    ("kill @a[scores={kills=1..5,deaths=!0}]", True),
    ("kill @a[hasitem={item=diamond,quantity=3..}]", True),
    ("kill @a[hasitem=[{item=diamond},{item=apple,location=slot.weapon.offhand}]]", True),
    ("kill @a[haspermission={movement=disabled}]", True),
    ("kill @a[m=!c,l=10,lm=1]", True),
    ('kill @a[name="Steve Jobs"]', True),
    ("clear @a diamond 0 5", True),
    ("replaceitem entity @s slot.armor.head 0 diamond_helmet", True),
    ("replaceitem entity @s slot.hotbar 0 keep apple 3", True),
    ("enchant @s sharpness 5", True),
    ("camera @a set minecraft:free ease 1 linear pos ~ ~10 ~ rot 90 0", True),
    ("camera @a fade time 1 2 1 color 0 0 0", True),
    ("camera @a clear", True),
    ("inputpermission set @a movement disabled", True),
    ("damage @e[type=zombie] 5 fire", True),
    ("damage @e[type=zombie] 5 entity_attack entity @p", True),
    ("ride @p start_riding @e[type=horse,c=1]", True),
    ("playsound random.levelup @a", True),
    ("particle minecraft:heart_particle ~ ~1 ~", True),
    ("function my/func", True),
    ("structure save house ~ ~ ~ ~10 ~10 ~10 false memory", True),
    ("structure load house ~ ~ ~ 90_degrees", True),
    ("tickingarea add circle ~ ~ ~ 2 spawn", True),
    ("spreadplayers 0 0 5 20 @a", True),
    ("difficulty hard", True),
    ("difficulty h", True),
    ("hud @a hide hotbar", True),
    ("fog @s push minecraft:fog_crimson_forest myfog", True),
    ("dialogue open @e[type=npc,c=1] @p", True),
    ("/give @p apple", True),
    ("give @p apple 1 0 {bad", False),
    ("gibe @p apple", False),
]


def run_parse_cases():
    bad = 0
    for cmd, expect in PARSE_CASES:
        try:
            p = parse_command(cmd)
            ok = not p.errors
            msg = "; ".join(p.errors)
        except CommandError as e:
            ok = False
            msg = e.message
        if ok != expect:
            bad += 1
            print("✘ 解析用例不符：%s（期望%s，实际%s）%s" % (cmd, "成功" if expect else "失败", "成功" if ok else "失败", msg))
    print("解析用例：%d 条，不符 %d 条" % (len(PARSE_CASES), bad))
    return bad


def run_scenarios():
    bad = 0
    d = os.path.join(ROOT, "tests", "scenarios")
    for fn in sorted(os.listdir(d)):
        if not fn.endswith(".mcfunction"):
            continue
        world = World()
        own = os.path.join(d, fn[:-len(".mcfunction")] + "_bp")
        fdir = own if os.path.isdir(own) else os.path.join(d, "bp", "functions")
        if os.path.isdir(fdir):
            load_functions(world, fdir)
        r = Runner(world).run(read_lines(os.path.join(d, fn)))
        status = "✔" if (r.assert_fail == 0 and r.directive_errors == 0) else "✘"
        print("%s 场景 %s：%s" % (status, fn, r.summary()))
        if r.assert_fail or r.directive_errors:
            bad += 1
            for line in r.out:
                if "❌" in line or "⚠ 模拟器" in line:
                    print("    " + line)
    return bad


def run_strict_cases():
    """--strict：只记录的指令、未验证的网易语义必须停止；已建模的指令照常执行。"""
    from mcsim.reader import UnsupportedSimulationError
    bad = 0
    cases = [("particle minecraft:heart_particle ~ ~ ~", True), ("setblock 0 -60 0 stone delete", True),
             ("setblock 0 -60 0 wool 14", True), ("give @p diamond", False), ("say hi", False)]
    for cmd, should_stop in cases:
        w = World()
        w.strict = True
        try:
            Runner(w).run(read_lines(text=cmd))
            stopped = False
        except UnsupportedSimulationError:
            stopped = True
        if stopped != should_stop:
            bad += 1
            print("✘ 严格模式用例不符：%s（期望%s停止）" % (cmd, "" if should_stop else "不"))
    print("严格模式用例：%d 条，不符 %d 条" % (len(cases), bad))
    return bad


if __name__ == "__main__":
    n = run_parse_cases() + run_strict_cases() + run_scenarios()
    sys.exit(1 if n else 0)
