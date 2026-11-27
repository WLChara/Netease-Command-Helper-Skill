# 命令方块与连锁系统

## 获取与设置

```
give @p command_block            脉冲（橙色）
give @p repeating_command_block  循环（紫色）
give @p chain_command_block      连锁（绿色）
```

命令方块界面中的设置：

| 设置 | 选项 | 说明 |
|---|---|---|
| 方块类型 | 脉冲 / 循环 / 连锁 | 脉冲：每次激活执行一次；循环：每刻执行；连锁：由指向它的上一个方块触发 |
| 条件 | 无条件 / 有条件 | 有条件：只有**指向它的上一个方块**执行成功时才执行 |
| 红石 | 需要红石 / 保持开启 | 连锁方块通常设为“保持开启” |
| 刻延迟 | 整数 | 循环方块：每 N 刻执行一次；连锁方块：触发后延迟 N 刻 |
| 首刻执行 | 开 / 关 | 循环方块被激活的那一刻是否立即执行 |

ModSDK 中对应的枚举是 `CommandBlockType`（PULSE 0 / CYCLE 1 / CHAIN 2）、`ConditionType`、`RedstoneModeType`，见 `modsdk-setcommand.md`。

## 执行环境

- **没有执行者**：`@s` 选不到任何东西。要对玩家做事，用 `@p`/`@a`，或 `execute as @a at @s run ...`。
- `~ ~ ~` 是命令方块自身的位置。
- 权限等级为 1（游戏主管）：`/op` `/deop` `/place` `/kick` 等需要更高权限的指令不可用；`reference/commands.md` 中标“命令方块：否”的指令也不可用。
- 相关游戏规则：`commandblocksenabled`（总开关）、`commandblockoutput false`（关闭聊天栏中的执行反馈）、`maxcommandchainlength`（单条连锁的最大长度，默认 65535）。

### 区块加载（系统能不能跑的前提）

- 命令方块只在**已加载的区块**里运行。玩家走远、区块卸载后，循环方块就停了。整套系统要放在常加载区域里（出生点附近也不保证一直加载）。
- 实体选择器（`@e`，以及 `@r[type=…]`）只能选到已加载区块里的实体。用盔甲架、标记实体存数据或当传送点时，它们所在的区块也必须常加载，否则会“找不到”，rawtext 里的 `selector` 也会显示为空。玩家所在的区块总是加载的。
- 常加载区域用 `tickingarea add` 创建。上限：每个世界**最多 10 个**；矩形区域最多 **100 个区块**；圆形区域半径最多 **4 个区块**。超出时分别报“已达到常加载区域的最大数量”“常加载区域包含 100 个以上区块”“半径不能大于 4”。
  ```
  tickingarea add 0 0 0 63 0 63 system          （4×4 个区块）
  tickingarea add circle 1000 64 1000 2 tp_points
  tickingarea list all-dimensions
  ```
- 设计时尽量把命令方块、存储实体、传送点标记集中到一两个常加载区域里，不要每个传送点各占一个。
- 模拟器不模拟区块加载，这类问题只能靠设计时注意。

## 连锁规则

- 连锁方块的箭头方向决定执行顺序：上一个方块的箭头必须指向下一个方块。
- “有条件”检查的是**箭头指向它的那个方块**是否成功；`execute if ...` 作为最后一步失败时，算作失败。
- 一个循环方块后接一串连锁方块，同一刻内会依次执行完。

在模拟器里用 `#sim:as commandblock x y z` 模拟命令方块的执行环境，用 `#sim:conditional` 模拟“有条件”。

## 常用模式

### 1. 一次性初始化

用按钮触发脉冲方块（或者把初始化写成函数，只调用一次）：

```
[脉冲·需要红石（按钮）]   scoreboard objectives add game dummy
[连锁·保持开启]          scoreboard players set #timer game 60
[连锁·保持开启]          scoreboard objectives setdisplay sidebar game
```

不要用 `execute unless score #init game ...` 判断“是否已初始化”：记分项 `game` 不存在时，这条指令本身就会报“没有找到名称为 'game' 的目标”，初始化永远不会执行。

### 2. 区域检测：进入区域时给予效果

```
[循环·保持开启]   execute as @a[x=100,y=60,z=100,dx=10,dy=5,dz=10] run effect @s regeneration 2 1 true
```

### 3. 计时器（每秒 -1，归零时触发）

```
[循环·保持开启·刻延迟20]   scoreboard players remove #timer game 1
[连锁·保持开启]            execute if score #timer game matches 0 run say 时间到！
[连锁·有条件]              scoreboard players set #timer game -1
```

### 4. 物品检测与消耗

```
[循环·保持开启]   execute as @a[hasitem={item=emerald,quantity=5..}] run tag @s add can_buy
[连锁·保持开启]   execute as @a[tag=can_buy] run clear @s emerald 0 5
[连锁·保持开启]   execute as @a[tag=can_buy] run give @s diamond 1
[连锁·保持开启]   tag @a remove can_buy
```

先打标签再统一处理，可以避免“检测”和“扣除”之间的条件错位。

### 5. 动作栏显示分数

```
[循环·保持开启]   titleraw @a actionbar {"rawtext":[{"text":"§a金币：§f"},{"score":{"name":"*","objective":"coins"}}]}
```

`"name":"*"` 表示每个读者看到**自己的**分数。要让每个人按自己的分数看到**不同的文字**（菜单当前项、职业名等），用 rawtext 的“按分数选文本”技巧，一条指令就够，见 `rawtext.md`。

### 6. 物品使用检测（雪球菜单、道具触发）

基岩版的选择器检测不到“右键/投掷”这个动作，只能看结果。有两种方法：

| 方法 | 写法要点 | 缺点 |
|---|---|---|
| 数量法（推荐） | 道具锁在固定格子（`item_lock` 为 `lock_in_slot`），每刻检测那一格是否变空，触发后立刻补回 | **创造模式扔雪球、鸡蛋、末影珍珠不消耗物品**，对创造模式玩家无效 |
| 投掷物法 | 检测新出现的投掷物实体（`@e[type=snowball]`），再找它旁边的玩家 | 几个人挤在一起时可能认错人；投掷物所在区块必须已加载 |

数量法示例（快捷栏最右格放菜单雪球）：

```
[脉冲·按钮]       replaceitem entity @a slot.hotbar 8 snowball 1 0 {"minecraft:item_lock":{"mode":"lock_in_slot"},"minecraft:keep_on_death":{}}
[循环·保持开启]   execute as @a[hasitem={item=snowball,location=slot.hotbar,slot=8,quantity=0}] run tag @s add menu_use
[连锁·保持开启]   execute as @a[tag=menu_use] run scoreboard players add @s menu 1
[连锁·保持开启]   replaceitem entity @a[tag=menu_use] slot.hotbar 8 snowball 1 0 {"minecraft:item_lock":{"mode":"lock_in_slot"},"minecraft:keep_on_death":{}}
[连锁·保持开启]   tag @a remove menu_use
```

注意：
- `hasitem` 的 `slot` 必须和 `location` 一起写，否则报错。
- 判断“手里拿着菜单道具”用 `hasitem={item=snowball,location=slot.weapon.mainhand}`。
- 纯指令**检测不到潜行**（选择器没有潜行参数）。菜单里的“确认/返回”只能靠视角（`rxm`/`rx`，例如抬头 `rx=-60`、低头 `rxm=60`）配合使用道具。
- 模拟器中用 `#sim:select <玩家> 8` 让玩家拿起第 9 格，用 `#sim:use <玩家> snowball` 模拟扔出（会按游戏模式决定是否扣物品，并生成雪球实体）。
- 完整的多级菜单方案见专题 `scenarios/snowball-menu/SCENARIO.md`。

## 多人系统模式

请求/同意、收件箱、黑名单这类“玩家对玩家”的系统，要点如下。

### 来源有多个时，operation 会依次运算

`scoreboard players operation <目标> <记分项> <运算> <来源> <记分项>` 中，来源选中多个对象时，会对每个来源**依次**运算，并把结果写回目标。所以：
- `scoreboard players operation #min t < @a id` 求的是所有玩家 `id` 的**最小值**，`>` 求最大值。
- `scoreboard players operation @a t = @a id` **不是**“每人等于自己的 id”，而是每个目标都依次被所有来源覆盖，最后等于最后一个来源的 id。按人各自赋值要写成：
  `execute as @a run scoreboard players operation @s t = @s id`

### 给每个玩家编号

```
[循环·保持开启]   execute if entity @a[tag=!has_id] run scoreboard players add #next id 1
[连锁·有条件]     scoreboard players operation @a[tag=!has_id,c=1] id = #next id
[连锁·有条件]     tag @a[tag=!has_id,c=1,scores={id=1..}] add has_id
```

每刻只给一个新玩家编号，`c=1` 保证不会两人同号。`c=1` 按离命令方块的距离选人，只在命令方块所在维度生效，所以这组方块要放在新玩家进服时所在的维度（通常是主世界）。

### 跨维度挑出一个人

`@a` 不带位置参数、也不带 `c` 时，会选中所有维度的玩家；`@p` 和带 `c` 的选择器只在执行位置所在的维度选（见 `selectors.md`）。`@r` 是否跨维度未经实测。需要“从所有待处理的玩家里挑一个”时，用编号求最小值：

```
[循环·保持开启]   scoreboard players set #pick id 2147483647
[连锁·保持开启]   scoreboard players operation #pick id < @a[tag=pending] id
[连锁·保持开启]   execute as @a[tag=pending] if score @s id = #pick id run tag @s add cur
```

然后用 `@a[tag=cur]` 处理这一个人，处理完 `tag @a remove cur`、`tag … remove pending`。一刻处理一个，就能把多步逻辑串起来（不用函数包）。

### 按编号找人：相减判零

要找“编号等于 #key 的玩家”，可以对一组对象一次广播减法，再按正负选人：

```
execute as @a run scoreboard players operation @s tmp = @s id
scoreboard players operation @a tmp -= #key id
tellraw @a[scores={tmp=0}] {"rawtext":[{"text":"有人向你发出了请求"}]}
```

`tmp=0` 就是要找的人，`tmp=1..` 和 `tmp=..-1` 分别表示编号更大和更小。只比较一两个对象时，用 `execute if score @s id = #key id` 更直观。

## 性能建议

- 循环方块每秒执行 20 次。不需要实时响应的逻辑，加刻延迟（如 10 或 20）。
- 尽量缩小选择器范围（`r`、`dx`、`type`、`tag`），少用不带条件的 `@e`。
- 大量逻辑写成函数包，用一个循环方块调用 `function`，或者写进 `tick.json`（前提是能加载行为包；纯命令方块地图请用上面的“一刻处理一人”模式）。
