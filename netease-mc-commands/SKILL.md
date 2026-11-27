---
name: netease-mc-commands
description: 编写、检查、调试网易版我的世界（我的世界中国版，基岩版内核）的指令：命令方块/连锁系统、行为包 mcfunction 函数、ModSDK 的 SetCommand、网易自定义指令（netease_commands）。自带网易版 1.21.120 的完整指令语法表，以及能在虚拟世界中执行指令、给出游戏同款中文报错的模拟器（scripts/sim.py）。凡是用户要写/改/解释/排错 MC 指令，提到 命令方块、指令、命令、mcfunction、execute、记分板、scoreboard、选择器、@a @e @p、tellraw、titleraw、give、summon、tp、fill、setblock、网易 指令、SetCommand、自定义命令、小游戏逻辑、雪球菜单、道具菜单、命令方块菜单、玩家互传/tpa 时使用。
---

# 网易版我的世界指令助手

网易版使用基岩版指令系统，**不是 Java 版**。本 Skill 的语法表按网易版 1.21.120 的指令系统整理，比通用资料更准确：凡是与记忆冲突，以 `reference/commands.md` 和 `sim.py syntax` 为准。

## 工作流程（每次都按这个顺序）

1. **确认场景**：命令方块（脉冲/循环/连锁、是否条件制约、执行者是谁）、函数包 `.mcfunction`、ModSDK `SetCommand`，还是网易自定义指令。场景决定执行者（`@s` 是谁）、`~ ~ ~` 指哪里、权限等级。没说清时按命令方块处理，并在答复里写明假设。如果需求属于下方“场景专题”中的某种情况，先读对应的专题再动手。
2. **查语法**：不确定的指令先查 `reference/commands.md`，或运行 `py -3 scripts/sim.py syntax <指令> -v`。查 ID 和中文名用 `sim.py find 钻石剑`，查枚举取值用 `sim.py enum <枚举名>`。
3. **写指令**，遵守下面的“硬规则”。
4. **必须验证**：
   - 语法检查：把指令写进文件（或用 `-c`）后运行 `py -3 scripts/sim.py check <文件> [--origin commandblock]`，直到零错误。警告也要逐条看：命令方块来源下用 `@s` 的警告、自定义 ID 的警告、rawtext 中会被忽略的 `color` 等，通常都意味着要改写。
   - 有逻辑的方案（计分、条件、循环、多步联动）：写一个带 `#sim:` 断言的场景文件，用 `sim.py run` 跑通（见 `reference/simulator.md`）。用 `#sim:as commandblock x y z` 模拟命令方块，用 `#sim:loop n … #sim:endloop` 模拟循环命令方块或 tick 函数，用 `#sim:player` 摆放玩家。断言失败说明逻辑有问题，要修改指令，而不是改断言。
5. **交付**：给出最终指令；命令方块方案要逐个注明方块类型、条件/无条件、红石/保持开启、朝向顺序。说明模拟器验证覆盖了什么、没覆盖什么（如红石时序、实体 AI、地形）。

脚本路径相对于本 Skill 目录；Windows 用 `py -3`，其他系统用 `python3`。模拟器无第三方依赖。

## 硬规则（最常见的错误）

- **execute 只能用新语法**：`execute as <目标> at @s [if|unless ...] run <指令>`。旧写法 `execute @a ~ ~ ~ <指令>` 在当前版本是语法错误。没有 `store`、`on`、`summon`、`if data/predicate` 等 Java 子命令；条件只有 `block` / `blocks` / `entity` / `score`。详见 `reference/execute.md`。
- **选择器参数是基岩版写法**，例如 `r`/`rm`（半径）、`c`（数量）、`x y z dx dy dz`、`m`、`l`/`lm`、`rx`/`rxm`/`ry`/`rym`、`scores`、`tag`、`name`、`type`、`family`、`hasitem`、`haspermission`、`has_property`。Java 的 `distance=` `limit=` `sort=` `gamemode=` `level=` `nbt=` 不存在。同一个选择器里 `m=` 只能写一次（取反也不行），`type`/`name` 不能写两个正值。要“取最近的合格玩家”，先给合格者打标签，再从标签里取 `@p`。完整规则见 `reference/selectors.md`。
- **命令方块里没有 @s**：命令方块不是实体，要用 `@p`，或者 `execute as @a ... run` 把执行者转移到实体上。`~ ~ ~` 是命令方块自身的位置。命令方块权限等级为 1，`/op` `/deop` `/place` 等需要 2 级以上的指令不能用。
- **JSON 文本必须是 rawtext**：`tellraw @a {"rawtext":[{"text":"..."}]}`。不支持 Java 的 `"color"`、`clickEvent`；颜色用 `§` 格式码。详见 `reference/rawtext.md`。
- **没有 NBT**：`give`/`summon` 不能写 `{Enchantments:...}` 这类 NBT，附魔用 `/enchant`。`give`/`replaceitem` 最后一个参数是物品组件 JSON，只支持四个组件，**键名必须写全名**：
  - `"minecraft:can_place_on":{"blocks":["grass_block"]}`：冒险模式下可以放在哪些方块上。
  - `"minecraft:can_destroy":{"blocks":["stone"]}`：冒险模式下可以破坏哪些方块。
  - `"minecraft:item_lock":{"mode":"lock_in_slot"}`：锁定物品。`lock_in_slot` 表示锁在当前格子里，不能移动、不能丢弃；`lock_in_inventory` 表示可以在背包内移动，但不能丢出或放进容器。
  - `"minecraft:keep_on_death":{}`：死亡不掉落。

  完整示例：`replaceitem entity @p slot.hotbar 8 snowball 1 0 {"minecraft:item_lock":{"mode":"lock_in_slot"},"minecraft:keep_on_death":{}}`
- **hasitem 的 `slot` 必须配 `location`**：`@a[hasitem={item=snowball,location=slot.hotbar,slot=8,quantity=0}]`。只写 `slot` 会报“如果没有给出‘位置’，则指定‘栏位’将无效”（游戏中会报这个错）。
- **方块状态语法**：`setblock ~ ~ ~ oak_log ["pillar_axis"="x"]`，使用 `=` 与半角双引号。羊毛、混凝土等已按颜色拆成独立 ID（`red_wool`），一律用新 ID 和方块状态。中国版的 `setblock`/`fill`/`testforblock`/`clone`/`if block` 虽然还保留数据值参数，但 `wool 14` 这种旧方块名能否使用没有实测，模拟器只给警告。用 `sim.py find <方块>` 查可用状态。
- **summon 的参数顺序**：要给生成事件或名字时，先给朝向：`summon zombie ~ ~ ~ 0 0 minecraft:entity_born 名字`；只命名可以用 `summon zombie 名字 ~ ~ ~`。
- **全角符号**：中文输入法下的 `“ ” ， ［ ］ ＠ ～` 会导致语法错误，选择器、JSON、坐标一律使用半角符号。
- **记分板**：数值只能是 32 位整数，没有小数；假玩家（如 `#global`）可以用来存放全局变量；`*` 表示所有已跟踪的对象。运算符有 `= += -= *= /= %= < > ><`。以下语义已核实：`/=` 向零截断（-7 /= 2 得 -3），`%=` 的余数与被除数同号（-7 %= 2 得 -1），除数为 0 时分数不变；`+= -= *=` 溢出时报错，且不写入结果；目标没有分数时先按 0 计算。
- **循环命令方块每刻执行 1 次（每秒 20 次）**。要节流就设置“刻延迟”，或者用计分板计时。
- **方块/物品/实体 ID**：没有命名空间的 ID 必须是原版存在的（`sim.py find` 可查）；mod 自定义内容要写完整命名空间（`mymod:xxx`）。附魔推荐写名称（`sharpness`），基岩版的数字编号和 Java 版不同。
- 不要使用教育版、专用服务器控制台或调试用指令（`/agent` `/ability` `/stop` `/gametest` 等）。`commands.md` 末尾有完整清单。

## 网易版特有内容（`reference/netease-notes.md`）

- 自定义维度 `dm3`～`dm20` 可以在 `execute in dm5 run ...` 中使用。
- `setblock` 多了 `delete` 模式，以及 `setblock <坐标> <dimension: int>` 写法。这两项原版没有，语义未经验证，除非用户明确需要，否则不要用。
- 网易版有一批管理类指令（`/servercfg` `/servertag` `/ownerid` `/restart` `/voice` 等），大多对玩家隐藏，不能用于地图逻辑。
- 网易 mod 场景：Python 里用 `SetCommand` 执行指令，见 `reference/modsdk-setcommand.md`。要点：始终显式传 `entityId`，不传时会随机选一名玩家执行。
- 想新增指令，用网易自定义指令：在行为包 `netease_commands/` 下每条指令放一个 JSON，服务端监听 `CustomCommandTriggerServerEvent` 实现功能，见 `reference/netease-custom-commands.md`。合法的键有：`format_version`、`name`、`description`、`permission_level`、`requires_cheats`、`args`～`args9`；参数对象的键是 `name`、`type`、`options`（enum 的可选值）和 `default`。未开作弊的世界里要写 `"requires_cheats": false`。

## 场景专题（按需读取）

下面这些常见系统各有一份专题，只在遇到对应情况时读取。专题里有经过验证的模板、生成器和验证场景。使用时按用户的需求改编：模板里的具体功能只是示例，用户没要的不要带进交付。

| 情况 | 读取 |
|---|---|
| **雪球菜单**：手持道具时显示菜单，扔雪球切换、抬头确定、低头返回；命令方块里的多级菜单、传送点菜单、玩家互传（tpa）、请求/同意类系统 | `scenarios/snowball-menu/SCENARIO.md` |

没有对应专题时，按上面的通用流程来做。

## 参考文件索引

| 文件 | 内容 |
|---|---|
| `reference/commands.md` | 全部可用指令的语法（自动生成，按类别分组） |
| `reference/selectors.md` | 目标选择器与参数 |
| `reference/execute.md` | execute 子命令，以及旧语法迁移 |
| `reference/rawtext.md` | tellraw/titleraw 的 JSON 文本，包括位置参数 `%%1` 和“按分数选文本” |
| `reference/command-blocks.md` | 命令方块类型、连锁与条件、常用设计模式 |
| `reference/mcfunction.md` | 函数包结构、tick.json、版本与加载规则 |
| `reference/netease-notes.md` | 网易版差异与提取依据 |
| `reference/modsdk-setcommand.md` | ModSDK 中执行指令 |
| `reference/netease-custom-commands.md` | 网易自定义指令 JSON 与事件 |
| `reference/simulator.md` | sim.py 用法、`#sim:` 断言、模拟范围与局限 |
| `data/*.json` | 指令语法树、枚举、物品/方块/实体 ID 与中文名、中文反馈文本 |
| `scenarios/snowball-menu/` | 雪球菜单专题：`SCENARIO.md` 说明（先读）；完整版模板 `menu.src` 与 `test.tpl`；轻量版示例 `static.src` 与 `static.tpl`；生成器 `build.py` |
