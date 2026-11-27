# 网易版差异

## 版本

- 指令表按网易版 1.21.120 的指令系统整理，共 114 条指令、355 个重载。
- 当前指令版本：**44**。依据：execute 新语法的版本范围是 [25, 44]，`damage` 新写法是 [38, 44]，`structure load` 新写法是 [22, 44]，上限一致。
- 中文提示文本来自网易客户端 3.10.0（原版 1.21.130）的 `zh_CN.lang`，与 1.21.120 相差一个小版本，个别新文本可能缺失。
- 物品 ID 取自 1.21.120 物品表；方块 ID 取自 1.21.110 方块调色板并补充了之后新增的方块（铜器时代的方块都在）；物品、方块、实体数据来自 GeyserMC（见仓库的 `THIRD_PARTY_NOTICES.md`）。网易 mod 自定义的物品、方块、实体不在表中，模拟器遇到带命名空间的 ID 时只给警告，不当作错误。

## 网易特有（原版 1.21.120 没有）

| 项目 | 说明 |
|---|---|
| 维度 `dm3`～`dm20` | `Dimension` 枚举里额外有 18 个网易自定义维度，可用于 `execute in` 等接受维度参数的指令 |
| `setblock ... delete` | `SetBlockMode` 有 4 个值：`replace` `destroy` `delete` `keep`，其中 `delete` 是网易加的，**语义未验证** |
| `setblock <x y z> <dimension: int> [模式]` | 网易新增的重载，没有方块参数，**用途未知**，不要使用 |
| `/servercfg <data>` | “Update mcserver cfg data”，对玩家和命令方块隐藏 |
| `/servertag <tag>` `/ownerid [id]` | 所有者权限（4），服主管理用 |
| `/restart` `/voice ...` `/achquery` | 对玩家隐藏，供服务器后台使用 |
| `/enableedunpc <bool>` `/removeedunpc` | 权限 1，需要开启作弊。`enableedunpc true/false` 控制是否允许在世界中生成 NPC，不会清除已有 NPC；`removeedunpc` 清除世界中**所有** NPC，包括未加载区域里的，总是返回成功（中文 Wiki「China Edition:独有特性」）。在共用存档里不要随便运行 `removeedunpc` |
| 数据值参数 | 中文 Wiki 记载：中国版的 `testforblock`、`fill`、`setblock`、`clone` 与 `if/unless block` 仍支持 `dataValue: int`，与本 Skill 语法表中的重载一致。但扁平化之前的旧方块名（`wool`、`concrete` 等）是否可用未实测，模拟器对它们只给警告 |
| `/listd` `/setmaxplayers` `/blocklist` `/reloadpacketlimitconfig` | 服务器管理 |
| `netease_commands` | 行为包中用 JSON 定义的自定义指令，加载时动态注册（见 `netease-custom-commands.md`） |

以上管理类指令都不适合写进地图逻辑。

## 与官方 1.21.120.4 语法表的对比

用 Mojang `bedrock-samples` v1.21.120.4 的官方指令元数据，与本 Skill 的网易语法表逐条比较：

- 官方 81 条指令中，**64 条与网易语法表完全一致**；其余差异多数只是记法不同（`execute` 子命令、`t/s/d` 与 `L` 后缀、运算符枚举）。
- **网易多出来的写法**（官方 1.21.120 没有）：
  - 数据值重载：`setblock … [tileData]`、`fill … <tileData> …`、`clone … filtered <cloneMode> <tileName> <tileData>`、`testforblock … [dataValue]`、`execute if/unless block … <data>`。这和中文 Wiki“中国版仍支持数据值”的记载一致。
  - `setblock <position> <dimension: int>` 重载，以及 `setblock` 的 `delete` 模式。
  - `reload [all]`；`allowlist` 的 `addxuid/removexuid`；`save` 的 `check`；`permission` 的两种专用服务器写法。
- **官方有、网易版没有**：`/project`；`/wsserver`（网易版只有专用服务器版的 `/dedicatedwsserver`）。
- **可用性未确认**：`bossbar`、`countblock`、`equip`、`itemswithtag`、`recipesfor`、`tagsfromitem` 这 6 条官方公开表里没有，可能受实验玩法开关控制。模拟器把它们标为“未确认”，检查时给警告。

## 可用性分类

- 标准指令：约 80 条，普通世界可用（受权限和作弊开关限制）。
- 教育版指令：`ability` `codebuilder` `lesson` `immutableworld` `worldbuilder` `agent` 等，只有在**教育版功能开启**时才存在。
- 专用服务器控制台指令：`stop` `save` `allowlist` `changesetting` 等。
- 调试指令：`script` `gametest` `rawrecord`。

此外，Flag 为“对玩家隐藏 + 对命令方块隐藏”的指令（如 `servercfg` `dedicatedwsserver` `querytarget` `gettopsolidblock`）只能由服务器或自动化来源调用。

## 记分板运算

| 运算 | 行为 |
|---|---|
| `=` | 目标 = 来源 |
| `+=` `-=` `*=` | 按 64 位计算；超出 32 位范围时报“操作导致整数溢出”，**不写入**结果 |
| `/=` | 整数除法，**向零截断**（-7 / 2 = -3）；除数为 0 时目标不变；-2147483648 / -1 报溢出 |
| `%=` | 取余，**余数与被除数同号**（-7 % 2 = -1）；除数为 0 时目标不变 |
| `<` `>` | 取较小值 / 较大值 |
| `><` | 交换 |

- 来源选中多个对象时，会对每个来源**依次**运算并写回目标（所以 `<`、`>` 可以求一组分数的最小、最大值）。
- 目标没有分数时，会先置为 0，再参与运算。
- **安全取模**：`%=` 的余数可能是负数，要得到 0～N-1 的环形下标（N > 0），取模后只给负结果加 N（不要对所有结果都加 N，N 很大时会溢出）：
  ```
  scoreboard players operation @s idx %= #period m
  execute as @s[scores={idx=..-1}] run scoreboard players operation @s idx += #period m
  ```
- 来源没有分数时，对该来源输出“未找到 … 分数”并跳过，指令整体仍算成功。
- 记分项的准则不是 `dummy`（只读）时，运算会失败。

## 权限等级

| 等级 | 名称 | 典型指令 |
|---|---|---|
| 0 | 任何人 | `tell` `me` `list` `help` |
| 1 | 游戏主管（命令方块、OP） | 绝大多数游戏指令 |
| 2 | 管理员 | `op` `deop` `place` `reload all` |
| 3 | 主机 | `setmaxplayers` |
| 4 | 所有者 | `allowlist` `stop` `transfer` `servertag` |

命令方块固定为 1 级。ModSDK 里可以用 `SetCommandPermissionLevel` 调整 OP 的等级。

**联机大厅、租赁服等环境里，玩家的命令权限等级最高只有 2**（中文 Wiki「China Edition:独有特性」）。在这些环境里，权限 3、4 的指令（`setmaxplayers`、`allowlist`、`transfer`、`servertag` 等）玩家用不了；给玩家用的方案只能依赖权限 0～2 的指令。
