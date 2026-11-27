# 目标选择器（基岩版 / 网易版）

选择器决定“对谁执行”。参数名与 Java 版不同，照搬 Java 写法是最常见的报错来源。

## 选择器类型

| 写法 | 选中 | 默认数量 |
|---|---|---|
| `@p` | 距执行位置最近的**存活**玩家（同维度） | 1 |
| `@r` | 随机玩家；加 `type=` 后可随机选实体 | 1 |
| `@a` | 所有玩家（包括已死亡、等待重生的） | 全部 |
| `@e` | 所有存活实体（含玩家、掉落物、盔甲架等） | 全部 |
| `@s` | 当前执行者。**命令方块、tick 函数中没有执行者，`@s` 选不到任何东西** | — |
| `@initiator` | 点击 NPC 对话按钮的玩家（只在 NPC 指令里有意义） | — |
| `玩家名` / `"带空格 的名字"` | 指定玩家 | — |
| `*` | 仅限记分板：所有已被跟踪的对象 | — |

## 参数

写法：`@e[参数=值,参数=值]`，参数之间用半角逗号分隔，方括号紧贴 `@e`。

| 参数 | 含义 | 示例 |
|---|---|---|
| `x` `y` `z` | 改变选择的基准点（可用 `~`） | `@e[x=0,y=64,z=0,r=5]` |
| `r` / `rm` | 最大 / 最小半径（球形，浮点） | `@e[r=10]` `@a[rm=5,r=20]` |
| `dx` `dy` `dz` | 从基准点出发的长方体范围 | `@e[x=0,y=60,z=0,dx=10,dy=5,dz=10]` |
| `c` | 数量上限；按距离排序，**负数表示从最远开始** | `@e[type=zombie,c=3]` `@p[c=-1]` |
| `type` | 实体类型，可加 `!` 取反；不取反只能写一次，取反可写多次 | `@e[type=!player,type=!item]` |
| `family` | 实体族，可多次、可取反 | `@e[family=monster]` `@e[family=!undead]` |
| `name` | 名字（玩家名或命名牌），可取反；有空格要加引号 | `@e[name="僵尸 王"]` |
| `tag` | 标签，可多次（同时满足）、可取反 | `@a[tag=red,tag=!dead]` |
| `tag=` / `tag=!` | 没有任何标签 / 至少有一个标签 | `@e[tag=]` |
| `scores` | 分数条件，范围语法见下 | `@a[scores={kills=5..,deaths=!0}]` |
| `m` | 游戏模式：`0/s/survival` `1/c/creative` `2/a/adventure` `spectator` `d/default`，可取反 | `@a[m=!c]` |
| `l` / `lm` | 经验等级上限 / 下限 | `@a[lm=30]` |
| `rx` / `rxm` | 俯仰角上限 / 下限（-90 朝上，90 朝下） | `@a[rxm=60]` 低头的玩家 |
| `ry` / `rym` | 水平朝向上限 / 下限（-180～180，0 为 +Z 南） | `@a[rym=-45,ry=45]` |
| `hasitem` | 持有物品：`item` `quantity` `location` `slot` `data`；用数组表示同时满足多项 | `@a[hasitem={item=diamond,quantity=3..}]` |
| `haspermission` | 输入权限（配合 `/inputpermission`）：`camera` `movement` `jump` `sneak` 等，值为 `enabled`/`disabled` | `@a[haspermission={movement=disabled}]` |
| `has_property` | 实体属性（行为包定义的 property） | `@e[has_property={mymod:state=2}]` |

### 范围语法（scores、hasitem 的 quantity/slot）

`5` 等于 5；`5..` 大于等于 5；`..5` 小于等于 5；`1..5` 闭区间；前面加 `!` 表示取反，如 `!0`、`!1..5`。只能是整数。

### hasitem 示例

```
@a[hasitem={item=diamond_sword,location=slot.weapon.mainhand}]      主手拿着钻石剑
@a[hasitem={item=apple,quantity=0}]                                  一个苹果都没有
@a[hasitem=[{item=key,quantity=1..},{item=map,location=slot.weapon.offhand}]]   同时满足两项
```

**`slot` 必须和 `location` 一起写**：只写 `slot` 时，游戏会报“如果没有给出‘位置’，则指定‘栏位’将无效”（语言键 `commands.hasitem.fail.slotNoLocation`）。

`location` 可选：`slot.weapon.mainhand` `slot.weapon.offhand` `slot.armor.head` `slot.armor.chest` `slot.armor.legs` `slot.armor.feet` `slot.armor.body` `slot.hotbar`（slot 0～8）`slot.inventory`（slot 0～26）`slot.enderchest` `slot.saddle` `slot.armor` `slot.chest` `slot.equippable`。

## 规则与陷阱

- 只要带了位置相关参数（`r` `rm` `dx` `x` 等），或者使用 `@p`、`c`，就**只在执行位置所在的维度**中选择。不带这些参数的 `@a`、`@e` 会选中所有维度的对象。`@r` 不带参数时是否跨维度未经实测（模拟器按跨维度处理）。
- 选择器只能选到**已加载区块**里的实体。玩家所在的区块总是加载的，但远处的盔甲架、标记实体、掉落物可能“不存在”。用实体存数据时，要把它们放在常加载区域里（见 `command-blocks.md` 的“区块加载”）。
- `@e[c=1]` 选最近的一个实体，可能就是执行者自己；排除自己用 `@e[c=1,tag=!self]`，或者先 `tag @s add self`。
- 参数不能重复，`type=` `name=` 的取反形式和 `tag` `family` 除外。`rm` 不能大于 `r`。
- 只接受玩家的参数（如 `give` `tellraw` 的目标），用 `@e` 选到非玩家时会报“选择器必须为玩家类型”。
- 选择器与 `[` 之间不能有空格；参数之间的空格可以有，但值里的全角逗号 `，` 会被当成值的一部分，导致报错。

## 同一选择器内的重复键

下表来自另一份 Skill（minecraft-bedrock-commands）在国际版 BDS 1.21.121.1 上用 `testfor` 做的实测，与模拟器的规则一致；网易端未单独实测。

| 参数 | 规则 |
|---|---|
| `m` | 只能写一次，**取反也不能写两次**：`@a[m=!creative,m=!spectator]` 报“重复的 m 选择器参数”。要同时排除两种模式，先绑定再判断：`execute as @a[m=!creative] unless entity @s[m=spectator] run …` |
| `type`、`name` | 取反可以写多次，也可以“一个正值 + 若干取反”；两个正值会报错（即使值相同）。要匹配多种类型，用多条指令或先统一打标签 |
| `tag`、`family` | 可以写多次，全部同时满足 |
| `x` `y` `z` `r` `rm` `c` `l` `lm` 等 | 各写一次；`rm=1,r=4` 是合法的距离区间 |
| `scores` | 顶层只写一个 `scores={…}`；里面同一记分项写多次时**取交集**，`scores={a=1,a=2}` 什么都匹配不到 |
| `hasitem` | 顶层只写一次；多个物品条件放进同一个数组：`hasitem=[{item=stick},{item=stone}]` |

## 先筛选，再取最近

`@p[r=3,m=!creative]` 会先按条件选出一个人，再执行后面的判断。如果这个人后面被 `unless entity @s[m=spectator]` 排除了，其他合格的玩家也没有机会入选。正确做法是：先给所有合格者打临时标签，再从带标签的人里取最近的一个。

```
tag @a remove cand
execute as @a[r=10,m=!creative] unless entity @s[m=spectator] run tag @s add cand
tag @p[r=10,tag=cand] add picked
```

## Java 写法对照（不要用左边）

| Java 版 | 基岩版 |
|---|---|
| `@e[distance=..10]` | `@e[r=10]` |
| `@e[distance=5..10]` | `@e[rm=5,r=10]` |
| `@e[limit=1,sort=nearest]` | `@e[c=1]` |
| `@e[sort=furthest,limit=1]` | `@e[c=-1]` |
| `@a[gamemode=creative]` | `@a[m=c]` |
| `@a[level=10..]` | `@a[lm=10]` |
| `@e[nbt={...}]` | 无，改用 `tag`、`scores`、`hasitem`、`has_property` |
| `@e[x_rotation=..]` `@e[y_rotation=..]` | `rx`/`rxm`、`ry`/`rym` |
| `@e[predicate=...]` `@e[team=...]` `@e[advancements=...]` | 无 |
