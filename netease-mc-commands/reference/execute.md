# execute（新语法）

网易版有两套 execute：旧语法只覆盖指令版本 1～24，新语法覆盖 25～44（当前）。新建的命令方块、`min_engine_version` 足够新的函数包、聊天栏和 `SetCommand` 都使用**新语法**。

## 结构

```
execute <子命令> <子命令> ... run <指令>
execute <子命令> ... if|unless <条件>          ← 以条件结尾：只做测试，返回成功/失败
```

子命令从左到右依次改变“执行上下文”（执行者、位置、朝向、维度、锚点），`run` 后面跟一条完整的指令（不加 `/`）。

## 子命令

| 子命令 | 作用 |
|---|---|
| `as <目标>` | 执行者变为每个目标（**位置不变**）；目标为空时后续不执行 |
| `at <目标>` | 位置、朝向、维度变为目标的（**执行者不变**） |
| `in <维度>` | 切换维度：`overworld` `nether` `the_end`，网易另有 `dm3`～`dm20` |
| `positioned <x y z>` | 设置位置（锚点重置为 feet） |
| `positioned as <目标>` | 位置变为目标的位置 |
| `rotated <yaw> <pitch>` | 设置朝向（可用 `~` 相对） |
| `rotated as <目标>` | 朝向变为目标的朝向 |
| `facing <x y z>` | 朝向某坐标 |
| `facing entity <目标> eyes\|feet` | 朝向某实体的眼睛或脚 |
| `align <轴>` | 坐标向下取整，轴为 `x` `y` `z` 的任意组合（如 `xz`） |
| `anchored eyes\|feet` | 让 `^` 局部坐标和 facing 以眼睛或脚为原点 |
| `if\|unless block <x y z> <方块> [方块状态]` | 检测方块 |
| `if\|unless blocks <起点> <终点> <目标点> all\|masked` | 比较两个区域（masked 忽略空气） |
| `if\|unless entity <目标>` | 是否存在匹配的实体 |
| `if\|unless score <目标> <记分项> <比较符> <来源> <记分项>` | 比较两个分数，比较符为 `< <= = >= >` |
| `if\|unless score <目标> <记分项> matches <范围>` | 分数是否在范围内，如 `5..`、`1..10` |
| `run <指令>` | 执行指令 |

基岩版**没有**：`store`、`on`、`summon`、`if data`、`if predicate`、`if function`、`if loaded`、`if biome`、`if dimension`。需要“存储结果”时，用条件 + 记分板实现。

## 常用写法

```mcfunction
# 对每个玩家在其位置执行
execute as @a at @s run particle minecraft:basic_flame_particle ~ ~2 ~

# 站在钻石块上的玩家获得速度
execute as @a at @s if block ~ ~-1 ~ diamond_block run effect @s speed 1 1 true

# 玩家视线前方 3 格放置方块（以眼睛为原点）
execute as @p at @s anchored eyes positioned ^ ^ ^3 run setblock ~ ~ ~ glowstone

# 分数比较
execute as @a if score @s kills >= #target kills run tag @s add winner

# 附近没有僵尸时提示
execute as @a at @s unless entity @e[type=zombie,r=16] run title @s actionbar 安全

# 在网易自定义维度中执行
execute in dm3 run tp @a[tag=go] 0 100 0
```

## 旧语法迁移

| 旧（版本 ≤24，当前不可用） | 新 |
|---|---|
| `execute @a ~ ~ ~ say hi` | `execute as @a at @s run say hi` |
| `execute @a ~ ~1 ~ setblock ~ ~ ~ stone` | `execute as @a at @s positioned ~ ~1 ~ run setblock ~ ~ ~ stone` |
| `execute @a ~ ~ ~ detect ~ ~-1 ~ stone 0 say hi` | `execute as @a at @s if block ~ ~-1 ~ stone run say hi` |
| `execute @e[type=zombie] ~ ~ ~ tp @s ~ ~1 ~` | `execute as @e[type=zombie] at @s run tp @s ~ ~1 ~` |

注意：旧语法的 `execute @a ~ ~ ~` **同时**改变了执行者和位置，迁移时 `as` 和 `at @s` 都要写。

## 陷阱

- `as` 不改位置：`execute as @a run setblock ~ ~ ~ stone` 会把方块放在**原执行位置**（例如命令方块处），而不是每个玩家脚下。需要 `at @s`。
- 子命令会“分叉”：`execute as @a as @a run ...` 会执行 玩家数² 次。
- 末尾的 `if/unless` 会把条件结果当作指令结果，常用于连锁命令方块的条件判断，或配合比较器。
- `if score` 两边的目标必须各解析到**一个**对象，否则报错；分数不存在时条件为假。
- `run` 后面不要加 `/`（模拟器会给警告并按去掉 `/` 处理；游戏中是否接受未实测）。内部指令出错时，报错位置会指向整条 execute 中对应的片段。
- `if block <坐标> <方块> <data: int>` 这个重载在网易版语法表中仍然存在，中文 Wiki 也记载中国版的 `testforblock`、`fill`、`setblock`、`clone` 与 `if/unless block` 仍支持 `dataValue` 参数。但 1.21 的方块已经扁平化：`wool 14` 中的 `wool` 不在当前方块列表里，在网易 1.21.120 上能不能用没有实测。请写 `red_wool`，有状态的方块用 `[方块状态]`。
- 函数包的 `manifest.json` 里 `min_engine_version` 过旧（低于 1.19.50）时，函数内会按旧语法解析，新写法反而报错（这条来自原版规则，网易端未实测）。
