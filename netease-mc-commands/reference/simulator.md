# 指令模拟器 sim.py

位于 `scripts/sim.py`，零依赖（Python 3.7+）。Windows 用 `py -3`，其他系统用 `python3`。

## 子命令

```bash
py -3 scripts/sim.py check  方案.mcfunction                      # 语法 + 语义检查（最快，每次交付前必跑）
py -3 scripts/sim.py check  -c "give @p diamond" -c "tp @s ~ ~5 ~"
py -3 scripts/sim.py check  方案.mcfunction --origin commandblock # 按命令方块检查：可用性、权限、@s 警告
py -3 scripts/sim.py run    场景.mcfunction                       # 在虚拟世界中执行，显示反馈与世界变化
py -3 scripts/sim.py run    场景.mcfunction --functions <行为包或其 functions 目录> --dump
py -3 scripts/sim.py syntax execute -v                            # 查看指令的全部写法，-v 展开枚举，--all 含旧版本
py -3 scripts/sim.py syntax                                       # 列出所有指令（按可用性分组）
py -3 scripts/sim.py find   钻石剑                                # 中文名或 ID 搜索物品/方块/实体/效果/附魔
py -3 scripts/sim.py enum   EntityEquipmentSlot                   # 查看枚举取值
```

`run --quiet`：只打印断言结果、语法错误、非预期的执行错误和模拟器指令错误，适合断言很多的长场景。

`run --strict`：遇到没有可靠模型的行为就停止验证，退出码 2，防止把“没模拟”当成“通过”。会触发停止的包括：只记录不模拟效果的指令（playsound、particle、camera 等）、没有实现执行的指令、可用性未确认的指令、网易 `setblock … delete` 与 `setblock <坐标> <dimension: int>`、`tp` 的 `checkForBlocks`、`schedule on_area_loaded`、选择器 `has_property`、旧方块名加数据值（如 `wool 14`）。做验收时建议加上。

`--origin` 可选：`player`（默认，玩家 Steve，权限 4）、`commandblock`（无执行者，权限 1）、`function`（Steve 调用函数，权限 2）、`server`（控制台，无执行者，权限 4）。`check` 和 `run` 都支持。

退出码：语法错误、断言失败、模拟器指令错误或函数加载错误为 1；`--strict` 停止时为 2；否则为 0。

## check 会检查什么

- 语法：对照语法表中的重载逐个尝试；报错格式与游戏一致：`语法错误：意外的“X”：出现在“...>>X<<...”`。
- 旧写法迁移：旧版 execute（自动给出等价的新写法，包括 `detect` → `if block`、`wool 14` → `red_wool`）、`score_X_min` 等旧选择器参数、Java 选择器参数、Java 风格的 JSON 文本。
- ID：没有命名空间、又不在原版列表里的方块/物品/实体/效果/附魔判为错误，并给出相近 ID；带自定义命名空间的 ID 只给警告。扁平化之前的旧方块名（`wool`、`concrete` 等）只给警告：中国版仍保留数据值参数，但旧方块名能否使用没有实测（普通 `run` 会按颜色换算成新 ID 继续模拟，并注明是推测）。
- 语义：方块状态的键和值；`give`/`replaceitem` 的物品组件，只接受 `minecraft:can_place_on`、`minecraft:can_destroy`、`minecraft:item_lock`、`minecraft:keep_on_death` 这四个全名（不带 `minecraft:` 前缀会报错）；rawtext 结构（使用游戏原文报错）；`hasitem` 中写了 `slot` 却没写 `location`（游戏原文报错）。
- 可用性：教育版、专用服务器、调试指令，权限不足，对命令方块或玩家隐藏的指令（报错）；可用性未确认的指令 `bossbar` `countblock` `equip` `itemswithtag` `recipesfor` `tagsfromitem`（警告）。
- 警告：命令方块来源下的 `@s` 或省略目标、rawtext 中会被忽略的 `color`/`clickEvent` 等、`run /指令`、全角符号、`@n`（网易是否支持未核实，稳妥写法 `@e[c=1]`）、`has_property`（只检查格式）。
- 选择器的 `scores` 里同一记分项写多次时按交集匹配。

## 输出说明

```
[场景.mcfunction:9] ✔ /execute as @a[scores={points=5..}] run give @s diamond 3
    给予 Steve  钻石 * 3 效果             ← 游戏同款中文反馈（来自 zh_CN.lang）
    → 聊天(Steve): ...                     ← 聊天、标题、动作栏等输出
    Δ Steve 获得 diamond×3                 ← 世界变化
```

`✔` 成功；`✘` 执行失败；`✘ 语法` 无法解析；`✘·` 循环中的条件不满足或没有目标（正常现象，单独计数）；`⚠` 警告；`⏭` 因“有条件”而跳过；`⏰` tick.json 或 schedule 执行的函数。

## 场景文件与 #sim: 指令

场景文件就是普通的 `.mcfunction`。`#sim:` 开头的行在游戏里只是注释，在模拟器里用来搭场景和写断言。

| 指令 | 作用 |
|---|---|
| `#sim:player <名字> [x y z] [模式]` | 添加玩家；玩家已存在时修改其位置和游戏模式（用来移动玩家）。默认已有玩家 Steve，位于 (0.5, -60, 0.5)，生存模式、权限 4，是默认执行者 |
| `#sim:respawn [名字]` | 让已死亡的玩家在重生点复活（`@p` 不会选中死亡的玩家） |
| `#sim:as <玩家名或选择器>` | 之后的指令由该实体执行 |
| `#sim:as commandblock <x y z>` | 之后的指令按命令方块执行：没有 @s，权限 1，位置为方块中心 (x+0.5, y, z+0.5) |
| `#sim:as server` | 之后的指令按服务器控制台执行 |
| `#sim:conditional` | 下一条指令只在上一条成功时执行（模拟“有条件”的连锁方块） |
| `#sim:tick [n]` | 推进 n 刻：时间流逝；如果用 `--functions` 加载了 `tick.json`，其中的函数每刻执行；到期的 `schedule` 会执行 |
| `#sim:loop <n> [verbose]` … `#sim:endloop` | 中间的行重复 n 轮、每轮 1 刻，模拟**循环命令方块**；每轮结束也会执行 tick.json 和 schedule。可以嵌套。默认只展开前 3 轮的明细，之后只显示语法错误、真实执行错误（同一错误只显示一次）和断言；加 `verbose` 显示全部 |
| `#sim:select <玩家> <0-8>` | 切换快捷栏选中格；`slot.weapon.mainhand` 跟随选中格（默认第 0 格） |
| `#sim:use <玩家> <物品> [飞行刻数]` | 玩家使用主手物品（必须正拿在手上）：非创造模式扣 1 个，创造模式不消耗；雪球、鸡蛋、末影珍珠、喷溅/滞留药水、附魔瓶、三叉戟、风弹会在玩家眼睛位置生成对应投掷物实体，飞行若干刻（默认 20）后落地消失 |
| `#sim:clearoutput` | 把“新输出”的起点设到当前，供 `output-new` 断言使用 |
| `#sim:seed <n>` | 设置随机数种子（影响 `@r` 和 `scoreboard players random`） |
| `#sim:dump` | 打印世界状态（实体、分数、改动过的方块、游戏规则） |

### 断言 `#sim:expect`

前面加 `not` 表示取反，如 `#sim:expect not tag @a[name=Alex] vip`。断言写在循环里时，每一轮都会计数一次。

| 断言 | 示例 |
|---|---|
| `success` / `fail` | 上一条指令成功 / 失败 |
| `score <对象> <记分项> <值或范围>` | `#sim:expect score @p kills 3..`；对象没有分数、记分项不存在都算不通过，详情会区分原因 |
| `block <x y z> <方块>[状态]` | `#sim:expect block 0 -60 0 oak_log["pillar_axis"="x"]` |
| `count <选择器> <值或范围>` | `#sim:expect count @e[type=zombie] 0` |
| `tag <选择器> <标签>` | 选中的实体都有该标签 |
| `effect <选择器> <效果>` | `#sim:expect effect @a[name=Alex] speed` |
| `item <选择器> <物品> <数量范围>` | `#sim:expect item @a[name=Steve] diamond 1..`（统计物品栏、副手、盔甲） |
| `gamemode <选择器> <模式>` | `#sim:expect gamemode @p creative` |
| `pos <选择器> <x y z>` | 按方块坐标比较：`#sim:expect pos @p 10 -60 0` |
| `output [@接收者] <文本>` | 至今所有聊天、标题、动作栏输出中包含该文本。写了 `@选择器` 时只看发给这些玩家的（`say` 等广播算发给所有人）：`#sim:expect output @a[name=Bob] 已拉黑` |
| `output-new [@接收者] <文本>` | 同上，但只看上一次 `output-new` 或 `#sim:clearoutput` 之后的新输出，用来断言“这一步产生了这条提示” |

### 示例：命令方块

```mcfunction
#sim:player Alex 10 -60 0 survival
scoreboard objectives add coins dummy
scoreboard players set @a coins 10
#sim:as commandblock 0 -60 5
execute as @a[scores={coins=10..}] run scoreboard players remove @s coins 10
#sim:expect score Alex coins 0
#sim:conditional
give @a[scores={coins=0}] diamond 1
#sim:expect success
```

### 示例：循环命令方块（计时器）

```mcfunction
scoreboard objectives add t dummy
scoreboard players set #ticks t 0
scoreboard players set #secs t 0
#sim:as commandblock 0 -60 0
#sim:loop 45
scoreboard players add #ticks t 1
execute if score #ticks t matches 20.. run scoreboard players add #secs t 1
execute if score #ticks t matches 20.. run scoreboard players set #ticks t 0
#sim:endloop
#sim:expect score #secs t 2
```

### 示例：函数包 + tick.json

```bash
py -3 scripts/sim.py run 测试.mcfunction --functions 我的行为包
```

```mcfunction
tag Steve add vip
#sim:tick 100
#sim:expect score Steve coins 1
```

## 模拟范围

**会执行的**：say/tell/me/tellraw/title/titleraw，give/clear/replaceitem/enchant（含数字 ID），effect，kill/summon/teleport/damage，tag，scoreboard（全部子命令；operation 的除法、取余、溢出、缺分数等语义与游戏一致），execute（全部子命令，包括分叉、局部坐标、facing、align、if/unless 四种条件），setblock/fill/clone（含模式、过滤、体积上限、方块状态校验），testfor/testforblock/testforblocks，gamemode/gamerule/time/weather/difficulty/xp/spawnpoint/setworldspawn/daylock，function（含加载期检查、tick.json、functionCommandLimit），schedule，inputpermission。

**只记录、不模拟效果的**：playsound、particle、camera、fog、hud、music、ride、event、dialogue、structure、tickingarea、bossbar 等。未实现的指令会注明“仅完成了语法检查”。

**没有模拟的**：红石与连锁方块朝向、实体 AI 与物理（实体不会移动或掉落，玩家死亡后需要 `#sim:respawn`）、区块加载、地形（只有超平坦地面：y=-64 基岩，-63～-62 泥土，-61 草方块）、战利品表、物品组件的实际效果、附加包与 mod 自定义内容。

**与游戏可能不一致（未实机验证）**：
- 命令方块的执行位置取 (x+0.5, y, z+0.5)，游戏中 y 可能是 y+0.5。
- tick.json 中的函数按“无执行者、位于世界出生点”执行；schedule 的函数沿用安排它时的执行者和位置。
- tick.json 与循环命令方块在同一刻内的先后顺序没有建模。
- `dx/dy/dz` 按碰撞箱相交判断，碰撞箱尺寸只对常见实体精确。
- `@r` 使用固定随机种子；部分反馈文本取自 1.21.130 语言文件；`setblock` 的网易 `delete` 模式按 `replace` 处理。
- rawtext 的 `translate`：`%%s` 按顺序取参数，`%%1`～`%%9` 取“尚未被 `%%s` 取走的参数”中的第 N 项；“按分数选文本”（`%%%%s`）按此规则渲染。这套规则与 Bedrock Wiki 的示例一致，但分数为 0、负数、缺失、≥10 或超出选项个数时游戏里显示什么未经验证，模拟器遇到时会在该指令下给出 ⚠ 提示。
