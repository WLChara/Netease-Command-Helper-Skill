# 场景专题：雪球菜单（命令方块里的文字菜单）

**何时读本文**：用户要做“雪球菜单”“道具菜单”“扔雪球切换/选择”“抬头确认、低头返回”，或者要在命令方块里做多级菜单、传送菜单、玩家互传（tpa）菜单。动手前先读完本文；通用写法仍以 `SKILL.md` 的硬规则为准。

本专题来自一次完整的对话开发（从需求分析、可行性验证、删减功能到显示优化），以及一次盲测：让一个不了解开发过程的代理，按另一份需求改编出轻量版。两份模板都经过了语法检查和模拟断言。

| 文件 | 用途 |
|---|---|
| `menu.src` / `test.tpl` | **完整版**模板：5 条链、135 块，包含动态列表（在线玩家、收到的请求、传送点）和两人配对（玩家互传）。验证场景 13 段流程、119 条断言 |
| `static.src` / `static.tpl` | **轻量版**示例：3 条链、50 块，只有固定菜单项（回出生点、夜视、商店）。验证场景 106 条断言 |
| `build.py` | 生成器：逐块摆放表、语法检查文件、展开宏后的场景；`--run` 一并执行检查和场景 |

```bash
py -3 scenarios/snowball-menu/build.py scenarios/snowball-menu/menu.src --tpl scenarios/snowball-menu/test.tpl --out <输出目录> --run
py -3 scenarios/snowball-menu/build.py scenarios/snowball-menu/static.src --tpl scenarios/snowball-menu/static.tpl --out <输出目录> --run
```

## 0. 使用方式：改编，不是照搬

两份模板里的具体功能（切换生存、玩家互传、传送点、回出生点、夜视、商店）**都只是示例**。用户没要的功能不要带进交付。按这个顺序做：

1. **先确认需求**：菜单树（每一级有哪些项、哪些项进入子菜单）、每项的功能、交互方式、菜单雪球放在哪一格、大约多少人。没说清楚的按本专题的默认做法，并在答复里写明假设。
2. **选架构**（见 2.1）：只有固定菜单项时用轻量版；有动态列表（在线玩家、传送点、请求）或需要两个玩家配对时用完整版。
3. **只复用通用机制**：扔雪球检测、抬头/低头迟滞、发放/补回/没收菜单雪球、显示的写法。模板里的功能块、编号和文字按新的菜单树重写。
4. **重写验证场景**：按新菜单树改光标值和断言，断言失败要改指令，不要改断言来迁就。最好再做几个“故意改坏”的变体（比如调换方块顺序、去掉迟滞），确认断言真的能抓到问题。
5. **交付时说清楚**：哪些来自模板、哪些是新写的；需要进游戏确认的事项；需求本身的风险（比如菜单格放在最左格会误触发，见第 6 节）。

## 1. 概念

雪球菜单本质上是一个**文字界面（TUI）**：手持菜单雪球时，动作栏显示菜单，玩家只有三种输入。

| 输入 | 检测方法 | 含义 |
|---|---|---|
| 扔雪球 | 雪球实体出现 → 记到最近的手持者身上 → 清除雪球 | 下一项（循环） |
| 抬头 | `rx` ≤ -60，且是从平视转过来的那一刻 | 确定：执行功能，或进入子菜单 |
| 低头 | `rx` ≥ 60，同上 | 返回上一级 |

为什么用雪球：它是最容易被指令检测到的“使用”动作，而且没有副作用（鸡蛋会孵出鸡，末影珍珠会把人传走）。
纯指令**检测不到潜行**（基岩版选择器没有潜行参数），所以只能靠“视角 + 扔”来交互。

模板的菜单树：

```
主菜单(0)：1 切换为生存模式 / 2 玩家互传 » / 3 传送点 »
玩家互传(1)：4 发起传送请求 » / 5 收到的请求 » / 6 开启玩家互传 / 7 关闭玩家互传
发起传送请求(2)：在线玩家列表 → 抬头发送（发起者被传送到对方身边；每人只保留一条请求，新的覆盖旧的；60 秒过期）
收到的请求(3)：向我发起、还没过期的请求 → 抬头同意（对方被传送过来）；可以同时有多条
传送点(4)：编号 1～#count 的标记实体 → 抬头传送
```

## 2. 架构

### 2.1 两种架构怎么选

| | 轻量版 `static.src` | 完整版 `menu.src` |
|---|---|---|
| 适用 | 只有固定的菜单项（任意层数的静态菜单） | 有动态列表（在线玩家、传送点、请求……），或两个玩家配对的功能 |
| 处理方式 | 所有玩家用选择器**并行**处理，同一刻多人操作不排队 | 每刻只挑**一名**执行者（3.4），用全局标签和寄存器做列表和配对 |
| 状态 | 只有光标 `sm_c`，全局编号，从值就能看出在哪个菜单 | 菜单号 `sm_m` 加光标 `sm_c`，另有玩家 ID 等 |
| 防止连锁触发 | 靠方块顺序：“进入子菜单”放在所有“确定”功能**之后** | 先读入寄存器快照，跳转只看快照 |
| 规模 | 约 50 块 | 约 135 块 |

轻量版的核心写法（主菜单 1～3，子菜单 4～5）：

```mcfunction
scoreboard players set @a sm_ev 0
# ……扔雪球、抬头/低头检测把 sm_ev 设为 1/2/3（与完整版相同）……
# 下一项：先把末项拨到“首项 - 1”，再统一 +1
scoreboard players set @a[scores={sm_ev=1,sm_c=3}] sm_c 0
scoreboard players set @a[scores={sm_ev=1,sm_c=5}] sm_c 3
scoreboard players add @a[scores={sm_ev=1}] sm_c 1
# 确定：每个功能直接用 scores={sm_ev=2,sm_c=N} 选人执行；进入子菜单这一块放在所有功能之后
effect @a[scores={sm_ev=2,sm_c=2}] night_vision 30 0 true
scoreboard players set @a[scores={sm_ev=2,sm_c=3}] sm_c 4
# 返回
scoreboard players set @a[scores={sm_ev=3,sm_c=4..5}] sm_c 3
```

需要“够不够钱”这类判断时，先给满足条件的人打标签，再扣物品、发物品、发提示，不满足的人只收到提示（见 `static.src` 的商店）。

### 2.2 完整版的链与记分项

| 链 | 首块 | 块数 | 作用 |
|---|---|---|---|
| `init` | 脉冲·需要红石（按钮） | 16 | 建记分项、计数器只在缺失时初始化、`commandblockoutput false`、常加载区域。可以重复按 |
| `input` | 循环·保持开启·0 刻 | 27 | 给新玩家分配 ID；扔雪球检测；补回菜单雪球；手持状态；抬头/低头检测 |
| `cpu` | 循环·保持开启·0 刻 | 88 | 处理器：每刻挑**一名**玩家，处理输入、执行功能、显示菜单 |
| `timer` | 循环·保持开启·20 刻 | 3 | 请求倒计时与过期提示 |
| `hint` | 循环·保持开启·600 刻 | 1 | 每 30 秒提醒一次最右格被占用、领不到菜单雪球的玩家 |

两条 0 刻延迟的循环链谁先执行都可以，最多晚 1 刻。全部方块都是**无条件**的，条件全部写在 `execute if` 里，所以链在拐角处不会出问题。

**记分项**（前缀 `sm`，换前缀时整体替换）：

| 记分项 | 含义 |
|---|---|
| `sm` | 全局寄存器（假玩家）：`#ev #m #c #me` 本刻输入的快照，`#n #p` 处理后的菜单和光标，`#min #ok #adv #nx #cnt #e` 临时量 |
| `sm_id` | 玩家唯一 ID，从 1 递增；`#next sm_id` 是下一个 ID |
| `sm_m` / `sm_c` | 当前菜单 / 光标。静态菜单的光标是**全局编号、从 1 开始**；列表菜单的光标是选中条目的“键”，0 表示没有选中 |
| `sm_ev` | 待处理的输入：0 无，1 下一项，2 确定，3 返回 |
| `sm_look` | 视角状态：0 平视，1 抬头，2 低头（用来只在转过去的那一刻触发） |
| `sm_req` / `sm_rt` | 请求目标的 ID / 剩余秒数 |
| `sm_tp` | 互传开关：1 开启，2 关闭（从 1 开始，方便 translate 按分数选文本） |
| `sm_t` | 每个实体各自的临时量（比较、排序用） |
| `sm_wp` | 传送点编号（放在标记实体上）；`#count sm_wp` 是当前启用的传送点数量 |

**标签**：`sm_hasid` 已分配 ID；`sm_hold` 上一刻手持菜单雪球；`sm_thr` 本刻扔了雪球；`sm_cur` 本刻的执行者；`sm_rr` 本轮已刷新过；`sm_cand` 列表的候选条目；`sm_sel` 选中的条目；`sm_new` 临时。

## 3. 关键机制

### 3.1 发放菜单雪球

```mcfunction
replaceitem entity @a[hasitem={item=snowball,location=slot.hotbar,slot=8,quantity=0}] slot.hotbar 8 keep snowball 1 0 {"minecraft:item_lock":{"mode":"lock_in_slot"},"minecraft:keep_on_death":{}}
tellraw @a[hasitem={item=snowball,location=slot.hotbar,slot=8,quantity=0}] {"rawtext":[{"text":"§e[雪球菜单] 快捷栏最右边一格被占用了，把它空出来就会自动放入菜单雪球"}]}
```

物品组件必须写全名（带 `minecraft:`）。`lock_in_slot` 让雪球不能移动、不能丢出；`keep_on_death` 让它死亡不掉落。`hasitem` 的 `slot` 必须和 `location` 一起写。第 9 格（slot 8）空了就补回，所以生存模式扔掉以后下一刻又会有。

**一定要用 `keep` 模式**：不写的话，`replaceitem` 会直接覆盖这一格里原有的物品，系统一开机就会吞掉玩家放在那里的东西。用了 `keep`，格子被占用时就不放；第二条 `tellraw` 放在一条 600 刻延迟的循环链里，每 30 秒提醒一次，玩家空出格子后自动补上。模板还会没收多余的普通雪球（`clear @a[hasitem={item=snowball,quantity=2..}] snowball`），防止误触发；地图需要普通雪球时，删掉这一块。

### 3.2 扔雪球检测

```mcfunction
execute as @e[type=snowball] at @s run tag @p[r=5,tag=sm_hold] add sm_thr
execute as @e[type=snowball] at @s if entity @p[r=5,tag=sm_hold] run kill @s
scoreboard players set @a[tag=sm_thr,scores={sm_ev=0}] sm_ev 1
```

- 只认“**上一刻**手持菜单雪球”的人（`sm_hold` 在本链后面才更新）。这样创造模式（扔雪球不消耗）也能用；附近没有手持者的雪球（比如雪傀儡扔的）不受影响。
- 用“雪球数量变少”来判断扔出也可以，但**对创造模式无效**。
- 正对地面扔，雪球可能当刻就砸地消失、检测不到；交互约定是平视着扔。

### 3.3 抬头/低头只触发一次（迟滞）

```mcfunction
scoreboard players set @a[tag=sm_hold,rxm=-90,rx=-60,scores={sm_look=0,sm_ev=0}] sm_ev 2
scoreboard players set @a[tag=sm_hold,rxm=60,rx=90,scores={sm_look=0,sm_ev=0}] sm_ev 3
scoreboard players set @a[tag=!sm_hold,rxm=-90,rx=-60] sm_look 1
scoreboard players set @a[rxm=-90,rx=-60,scores={sm_ev=2}] sm_look 1
scoreboard players set @a[tag=!sm_hold,rxm=60,rx=90] sm_look 2
scoreboard players set @a[rxm=60,rx=90,scores={sm_ev=3}] sm_look 2
scoreboard players set @a[rxm=-30,rx=30] sm_look 0
```

超过 ±60° 触发，回到 ±30° 以内才能再次触发，所以一直抬着头只算一次。没拿菜单时也会更新视角状态：抬着头切到菜单雪球，不会误触发“确定”。上一个输入还没处理完时，新的抬头/低头先不记，等下一刻再记，不会丢。

### 3.4 处理器：每刻挑一名执行者

命令方块没有 `function`，“对每个玩家依次执行一串指令”做不到，所以每刻只处理一个人：

```mcfunction
scoreboard players set @a sm_t 2147483647
execute as @a[scores={sm_ev=1..}] run scoreboard players operation @s sm_t = @s sm_id
scoreboard players set #min sm 2147483647
scoreboard players operation #min sm < @a sm_t
scoreboard players operation @a sm_t -= #min sm
execute unless score #min sm matches 2147483647 run tag @a[scores={sm_t=0}] add sm_cur
```

- `operation … < @a sm_t` 会对每个来源依次求最小值，再“相减判 0”找出那个人。
- 这样挑人**跨维度**有效。`@p` 和 `c=` 只在命令方块所在的维度里选（ID 分配用了 `c=1`，所以新玩家要在主世界才会分到 ID）。
- 有输入的玩家优先（ID 小的先处理）。没有输入时，轮流刷新停在列表菜单里的手持者：这些人的值取 `ID + 10 亿`，用 `sm_rr` 标签记录本轮已刷新过谁。
- 读入寄存器 `#ev #m #c` 之后，所有跳转都只看寄存器，不看玩家身上的实时分数。这样“进入子菜单”不会在同一刻连锁触发子菜单里的功能。

### 3.5 相减判零：两个分数的比较

把要比较的值放进寄存器，用“相减”一次比较整批实体，结果为 0 表示相等，正负表示大小：

```mcfunction
execute as @a[scores={sm_rt=1..}] run scoreboard players operation @s sm_t = @s sm_req
scoreboard players operation @a[scores={sm_rt=1..}] sm_t -= #me sm
tag @a[scores={sm_rt=1..,sm_t=0}] add sm_cand
```

这比对每个实体写 `execute if score A = B`（两边都必须只解析到一个对象）方便得多。上面是“收到的请求”的候选条件：在模板里，这三行前面还有 `execute if score #n sm matches 3`，只在该菜单里执行。

### 3.6 列表引擎：动态列表的“下一项”

每个候选条目有一个“键”（玩家 ID、传送点编号……），光标存的是选中条目的键。

1. 建候选集：打 `sm_cand` 标签，并令 `sm_t = 键`；
2. `sm_t -= 光标`：等于 0 的就是选中项（打 `sm_sel`）；
3. 扔雪球，或者选中项已经失效（刚进入列表 / 条目消失）时前进：取 `sm_t` 的**最小正值**作为下一项；没有正值就回到最小的键；列表为空时光标设为 0。

列表的功能（发送请求、同意、传送）在“前进”之前执行，所以作用的一定是玩家正在看的那一项。

### 3.7 显示：translate 按分数选文本

`{"translate":"%%%%s","with":{"rawtext":[分数, 选项1, 选项2, …]}}`：分数为 N 时显示第 N 项（详见 `reference/rawtext.md`）。分数写 `"name":"*"` 时，取的是**看消息的那个玩家自己**的分数。

- **所有静态菜单只用 1 个方块**：`titleraw @a[tag=sm_hold,scores={sm_m=0..1}] actionbar {…按 * 的 sm_c 选画面…}`，每个手持者每刻都看到自己的画面。“玩家互传”画面的标题里再嵌一层，按 `sm_tp` 显示“当前：开启/关闭”。
- **所有列表菜单只用 1 个方块**：外层按 `*` 的 `sm_m`（2～4）选菜单，第 1 项是从不会选中的占位；内层按 `#e`（1 = 有条目，2 = 空）选画面。列表内容里有 `@a[tag=sm_sel]`，而选中标签是全局的，所以这个方块只发给当刻的执行者，其余人靠“轮流刷新”。
- 分数必须从 1 开始，每层最多 9 项。为此，静态菜单的光标采用全局编号（主菜单 1～3，玩家互传 4～7）。

不用这个技巧时，每个菜单项要单独一个显示方块（共 7 个），每个列表要两个（有条目 / 空）。

### 3.8 传送点：用实体做标记

```mcfunction
summon armor_stand 主城 100 70 100
scoreboard players set @e[type=armor_stand,name=主城] sm_wp 1
scoreboard players set #count sm_wp 1
```

实体的名字就是传送点的名字（rawtext 里的 `selector` 显示名字）。编号 1～`#count` 的实体会进入列表。传送用 `tp @a[tag=sm_cur] @e[tag=sm_sel]`；要偏移时改成 `execute at @e[tag=sm_sel] run tp @a[tag=sm_cur] ^ ^ ^2`（标记实体正前方 2 格，转动实体就能调整方向。坐标不能读取分数，所以“每个点各自的偏移”只能靠实体朝向来表达）。

## 4. 定制指南

以下针对完整版。轻量版直接照 2.1 的写法增删 `scores={sm_ev=…,sm_c=…}` 的方块即可。

- **静态菜单加一项**：在 `cpu` 链里，① 把该菜单的循环上限（`scores={sm_c=N..}`）加 1；② 在“抬头 = 确定”段加这一项的动作；③ 在静态显示方块的 `with` 里插入一个画面，并在其他画面里补上这一行。排在它后面的菜单，光标编号要整体后移，相关的 `#c` 数值和返回时的光标位置都要跟着改。
- **静态菜单超过 9 项，或静态菜单很多**：改为两级 translate，外层按菜单号、内层按光标，让每个菜单的光标各自从 1 编号（菜单号同样要从 1 开始）。
- **加一个列表菜单**：给它一个新的菜单号；在“建候选集”段写出候选条件和键；在列表显示方块里加一个外层选项；在“抬头 = 确定”里加 `#ok = 菜单号` 的动作；在“低头 = 返回”里写清返回到哪里。
- **加一个功能**：模板里的跳转都是“`execute if score #ev … if score #m … if score #c … run …`”的形式，照着加即可。功能需要两个玩家配对时，用 3.5 的相减判零。
- **改交互角度**：只改 `input` 链里的 `rx`/`rxm` 数值；迟滞区间（复位用的 ±30）要比触发角度小。
- **改记分项前缀**：`sm` 整体替换，注意别和地图里已有的记分项重名。

## 5. 扩展模式：关系表（例如黑名单）

“A 拉黑了 B”是玩家对玩家的关系，在累计玩家可能超过 31 人时不要用位掩码。做法是**每条关系存成一个实体**：

```mcfunction
# 新增一行：优先复用空闲行（sm_own=0），没有空闲行才召唤
execute unless entity @e[type=armor_stand,tag=sm_bl,scores={sm_own=0}] run summon armor_stand sm_bl <仓库坐标>
scoreboard players set @e[type=armor_stand,name=sm_bl,tag=!sm_bl] sm_own 0
tag @e[type=armor_stand,name=sm_bl,tag=!sm_bl] add sm_bl
tag @e[type=armor_stand,tag=sm_bl,scores={sm_own=0},c=1] add sm_new
scoreboard players operation @e[tag=sm_new] sm_own = #me sm
scoreboard players operation @e[tag=sm_new] sm_who = #b sm
tag @e[tag=sm_new] remove sm_new
# 查询“#b 是否拉黑了 #me”：两个差值同时为 0
execute as @e[type=armor_stand,tag=sm_bl] run scoreboard players operation @s sm_t = @s sm_own
scoreboard players operation @e[type=armor_stand,tag=sm_bl] sm_t -= #b sm
execute as @e[type=armor_stand,tag=sm_bl] run scoreboard players operation @s sm_u = @s sm_who
scoreboard players operation @e[type=armor_stand,tag=sm_bl] sm_u -= #me sm
execute if entity @e[type=armor_stand,tag=sm_bl,scores={sm_t=0,sm_u=0}] run …
# 删除一行：清零变成空闲行，留给下次复用（不 kill）
```

- 仓库是一个封闭的小格，必须在常加载区域内；
- 被拉黑的人离线时，列表里只能显示编号，因为指令无法把玩家名字复制到实体上；
- 代价：拉黑 + 解除拉黑约 46 个方块，相当于整套菜单的四分之一。

## 6. 坑

- **区块加载**：命令方块只在已加载区块里运行；`@e` 选不到未加载区块里的实体。系统和关系表仓库要放在 `tickingarea` 里；传送点实体也要在常加载区域内，否则选不到、显示不出名字（常加载区域有数量上限）。
- `@a` 包括已死亡、等待重生的玩家；`@p` 只选存活的玩家。
- 动作栏每刻刷新：静态菜单对所有手持者每刻重发。列表菜单是轮流刷新的，N 个人同时停在列表菜单里时，每人每 N 刻刷新一次。
- 两人在同一刻输入时，ID 小的先处理，另一人晚 1 刻处理，并不会丢输入。
- **菜单格放在最左格（slot 0）容易误触发**：新玩家和刚重生的玩家默认选中第 0 格，等于一直拿着菜单。光标又默认停在第 1 项，玩家抬头看天、看树超过 60° 就会执行它。而且最左格通常放武器。用户坚持用最左格时，提醒这个风险，并任选一种做法：第 1 项放一个“无操作”项；或者要求先扔一次雪球“唤醒”菜单，抬头才生效。
- 第 1 项不要放危险操作（传送、扣物品）：任何格子里，误抬头最先触发的都是它。
- 模板的“切换为生存”用 `gamemode s @a[tag=sm_cur]`，游戏会给该玩家发送模式变更提示。

## 7. 验证

- `build.py --run` 会做两件事：用 `check --origin commandblock` 检查全部方块，再运行展开后的场景。场景宏：`@@THROW 玩家@@`（扔雪球）、`@@UP 玩家@@` / `@@DOWN 玩家@@`（抬头 / 低头）、`@@TICKS n@@`、`@@TIMER n@@`，说明见 `build.py` 开头。
- 场景直接验证方案原文：开头用 `#sim:select <玩家> 8` 让玩家拿着最右格的菜单雪球，`@@THROW@@` 用 `#sim:use` 真正扔出主手的雪球（生存模式扣 1 个、创造模式不扣，并在眼睛处生成雪球实体）。
- 已覆盖：创造模式扔雪球照样算“下一项”；用 `#sim:select <玩家> 0` 模拟“手里没拿菜单”，此时不显示菜单、抬头不触发，抬着头切回菜单雪球也不触发；普通雪球被没收后补回菜单雪球。断言“这一步有没有发出某条提示”时，用 `#sim:clearoutput` 加 `output-new`（`output` 检查的是从头到现在的全部输出）。
- 测不到的：雪球的真实飞行与碰撞（朝地面扔、当刻就砸地的雪球在游戏里可能检测不到；模拟器里的投掷物至少会存在到下一刻）。
- 执行失败里只应出现“目标没有该标签 / 目标已有该标签”这类空操作，以及格子被占用时 `replaceitem … keep` 按设计不覆盖的那一次（模拟器对它不给原因）；出现别的原因就要排查。
- 两份场景还覆盖了：最左/最右格被占用时不吞物品、提醒只发给本人、空出格子后自动补上（两份都有）；在下界里使用菜单、商店钱不够、同一刻既扔雪球又抬头、20 人挤在一起同时操作（`static.tpl`）。
- **交付时请用户进游戏确认的事项**：扔雪球的检测半径够不够（r=5）、锁定的雪球能否扔出、动作栏能否显示多行以及停留多久、translate 按分数选文本在网易版上的表现、常加载区域、跨维度传送、多人同时在列表菜单里的刷新间隔。

## 8. 规模参考（完整版，135 块）

| 部分 | 块数 |
|---|---|
| 公共框架：初始化、输入、挑选执行者、静态菜单跳转、静态菜单显示 | 51 |
| 列表引擎：候选集、选中、前进、计数、轮流刷新、列表菜单显示 | 31 |
| 传送请求：发起 5、同意 8、请求分数与倒计时 7 | 20 |
| 传送点 | 12 |
| “玩家互传”子菜单本身（进入、返回、玩家 ID 作为键） | 12 |
| 互传开关 | 7 |
| 切换为生存模式 | 1 |
| 最右格被占用时的提醒 | 1 |

删减时以“整组功能”为单位估算：删掉传送点省 12 块。只剩静态菜单时，不要在完整版上删减，直接改用轻量版（约 50 块）。
