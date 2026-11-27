# ModSDK 中执行原版指令（SetCommand）

本文说明在网易 ModSDK（Python 2.7，服务端）里，怎样用 `CreateCommand(levelId).SetCommand(...)` 执行原版指令：参数、返回值、执行者是谁、输出与拦截事件、权限与极限模式限制、命令方块相关接口，以及在 Python 里拼接指令字符串时的坑。写 mod 时需要“用指令完成某件事”，先读这里；想**新增**一条指令，看 `netease-custom-commands.md`。

标注约定：**【文档】** 官方 ModAPI 文档原文；**【核实】** 经过核实、文档里没有写的行为；**【推断】** 根据文档推出、没有实机验证；**【未验证】** 资料里找不到依据，使用前请实测。来源列在文末。

---

## 1. 速查

```python
import mod.server.extraServerApi as serverApi
cmdComp = serverApi.GetEngineCompFactory().CreateCommand(serverApi.GetLevelId())
ok = cmdComp.SetCommand('/give @s diamond 1', playerId)          # 显式指定执行者
ok = cmdComp.SetCommand('/time query daytime', playerId, True)   # 同时把输出发到该玩家聊天栏
```

| 要点 | 说明 |
|---|---|
| 只在服务端可用 | 【文档】`指令` 页的 5 个接口都标注“服务端” |
| 组件创建 | 【文档】示例都用 `CreateCommand(levelId)` |
| 返回值 | `True` 表示成功，`False` 表示失败（【文档】1.23 起） |
| 执行者 | **始终显式传 `entityId`**。不传时“随机选择玩家”，见第 3 节 |
| 指令前的 `/` | 官方示例都带 `/`（如 `"/tp @p 100 5 100"`），本文也统一带上。不带 `/` 能否执行【未验证】 |
| 语法 | 与聊天栏相同，使用 execute **新语法**（见 `execute.md`）。拼好的指令去掉开头的 `/`，可以用 `py -3 scripts/sim.py check -c "<指令>"` 做语法检查 |

---

## 2. SetCommand 参数与返回值

【文档】`1-ModAPI/接口/世界/指令` → SetCommand（`mod.server.component.commandCompServer.CommandCompServer`）

| 参数 | 类型 | 说明 |
|---|---|---|
| `cmdStr` | str | 指令字符串 |
| `entityId` | str | 可选。执行指令的实体 ID；**不设置时随机选择玩家**。3.2 起支持任意实体（【文档】3.2 更新信息：“调整SetCommand(服务端)，支持任意实体entityId”） |
| `showOutput` | bool | 可选，默认 `False`。为 `True` 时，**指令正确执行**才会像聊天栏输入原生指令一样输出返回信息；**只有此参数为 True 时才会触发** `OnCommandOutputServerEvent` 与 `OnCommandOutputClientEvent` |

| 返回值 | 说明 |
|---|---|
| bool | 命令是否执行成功 |

文档备注：
- `entityId` 为非玩家时，即使 `showOutput=True` 也不会输出到聊天窗口，且 `OnCommandOutputClientEvent` 不会触发。
- 极限模式下，需要开启作弊的指令无法调用。

【核实】补充：
- 旧写法 `SetCommand(cmd, playerId=pid)` 仍然兼容（会被当作 `entityId`）。文档没写，新代码请直接传 `entityId`。
- Python 层不对指令做任何检查或转换，直接交给引擎执行。“成功”的判定沿用指令本身的成功/失败条件。例如 `/testfor @a[tag=x]` 没有匹配到目标时，按原版语义会失败、返回 `False`。用返回值当条件判断之前，请先实测该指令的成败条件【推断】。

---

## 3. entityId：谁在执行这条指令

指令里的 `@s`、`~ ~ ~`、`^ ^ ^`、`@p`/`@r` 的“最近/随机”判断、默认维度，都取决于**执行者**（指令来源）。

| 调用方式 | 执行者 | 风险 |
|---|---|---|
| `SetCommand(cmd)` 不传 `entityId` | 【文档】随机选择一名玩家 | 多人游戏中，`@s`、`~`、维度都落在一个**随机玩家**身上。官方示例 `"/tp @p 100 5 100"` 在多人服里实际会传送“随机玩家附近最近的玩家”（通常就是这名随机玩家自己）。没有玩家在线时（例如服务器刚启动）的行为【未验证】，很可能直接失败 |
| `SetCommand(cmd, playerId)` | 该玩家 | 推荐写法。`@s` 就是这名玩家，`~` 是他的位置，维度是他所在的维度（按基岩版指令来源语义推断，文档没有逐条写明） |
| `SetCommand(cmd, entityId)`（非玩家，3.2+） | 该实体 | 同上，`@s` 和 `~` 指向该实体。不会向聊天栏输出（【文档】） |

建议：
1. **一律显式传 `entityId`**。需要“对某个玩家做某事”时，传该玩家的 ID，并在指令里用 `@s`。这样比拼玩家名可靠，也避开了名字里的空格、引号问题（见第 8 节）。
2. 与执行者无关的全局指令（`/time set`、`/weather`、`/gamerule` 等）也最好传一个**确定在线**的玩家 ID，并在有玩家后再调用（例如在 `ClientLoadAddonsFinishServerEvent` 里，参数 `playerId`）。MCStudio 自带的 `CommandTemplate` 示例就是等客户端加载完成后才调用 `SetCommand('/gamemode ...')`。
3. 用绝对坐标时要注意维度：执行者在下界，`/setblock 0 64 0 ...` 就会放进下界。需要固定维度时写成 `/execute in overworld run ...`（维度名有 `overworld` `nether` `the_end`，网易自定义维度为 `dm3`～`dm20`，见 `netease-notes.md`）。
4. 能用专用 API 的场景优先用 API，不依赖执行者，例如放方块用 `CreateBlockInfo(levelId).SetBlockNew(...)`，改游戏规则用 `SetGameRulesInfoServer`。

---

## 4. showOutput 与输出事件

| 事件 | 端 | 参数 | 何时触发 |
|---|---|---|---|
| `OnCommandOutputServerEvent` | 服务端 | `command` (str) 命令名称，`message` (str) 命令返回的消息 | 【文档】“Command命令执行成功事件”。由 `SetCommand` 发出的指令，**只有 `showOutput=True` 才会触发** |
| `OnCommandOutputClientEvent` | 客户端 | 同上 | 【文档】“当command命令有成功消息输出时触发”。`SetCommand` 同样需要 `showOutput=True`；执行者不是玩家时**不会触发** |

文档备注：“部分命令在返回的时候没有命令名称”，所以 `command` 可能为空，不要依赖它来匹配指令。

注意：
- 只有**成功**的输出会触发，失败时请看 `SetCommand` 的返回值。
- `message` 的具体格式（是否已本地化、是否带颜色码）【未验证】。如果想用它“读取”指令结果（例如 `/time query`），请先打印出来看看再写解析代码。
- `showOutput=True` 会把输出显示在执行玩家的聊天栏里（文档原文是“和聊天框输入原生指令一样输出返回信息”）。只想要事件、不想打扰玩家，目前没有文档化的办法【未验证】。
- 执行者不是玩家时，服务端事件是否仍会触发，文档没有说明【未验证】。

---

## 5. 监听与拦截：GlobalCommandServerEvent / CommandEvent

### GlobalCommandServerEvent（3.2 新增，服务端）

【文档】“服务端全局命令事件，包括**聊天栏发送、SetCommand接口、命令方块（矿车）、行为包动画执行命令**”。

| 参数 | 类型 | 说明 |
|---|---|---|
| `entityId` | str | 执行命令的实体 ID。**没有这个键，说明是命令方块执行的** |
| `command` | str | 将要执行的命令 |
| `blockPos` | tuple(int,int,int) | 执行命令的实体或方块的方块坐标 |
| `dimension` | int | 所在维度 ID |
| `cancel` | bool | 设为 `True` 可以取消执行 |

文档给出的参数示例（命令字符串带 `/`）：

```python
{'cancel': False, 'entityId': '-8589934591', 'command': '/kill @e', 'dimension': 0, 'blockPos': (227, 66, 569)}
{'cancel': False, 'command': '/say I am a command_block', 'dimension': 0, 'blockPos': (226, 64, 579)}   # 命令方块
```

官方“自定义指令”指南还说明：`GlobalCommandServerEvent` 可以监听**所有指令，包括自定义指令**。

### CommandEvent（服务端）

【文档】玩家请求执行指令时触发，参数 `entityId`（玩家 ID）、`command`、`cancel`。“该事件**不响应命令方块的指令和通过modSDK调用的指令**”。

### 各来源会触发哪些事件

| 指令来源 | CommandEvent | GlobalCommandServerEvent | 依据 |
|---|---|---|---|
| 玩家聊天栏 | 触发 | 触发 | 文档 |
| `SetCommand` | 不触发 | 触发 | 文档 |
| 命令方块 / 命令方块矿车 | 不触发 | 触发（无 `entityId`） | 文档 |
| 行为包动画中的指令 | 文档未提及 | 触发 | 文档 |
| 函数文件（`.mcfunction`）内部的每一行 | 【未验证】 | 【未验证】 | 文档未列出 |

注意：
- 在 `GlobalCommandServerEvent` 的处理函数里再调用 `SetCommand`，会**再次触发**这个事件（因为 SetCommand 也在监听范围内）。如果新指令也符合拦截条件，就会无限递归。要么不在处理函数里发指令，要么加防重入标记。
- 按首个单词拦截很容易被绕过：`/execute as @a run kill @e` 的首词是 `execute`。真要做安全拦截，需要把 `run` 后面的子指令也解析出来。
- `command` 字符串开头是否总带 `/` 不要假设。官方两个示例都带，但处理前最好 `lstrip('/')` 统一一下。

---

## 6. 作弊、极限模式与权限

### 作弊与极限模式
- 【文档】SetCommand 备注：“极限模式下需要开启作弊的指令无法调用”。
- 【文档】3.7 更新信息：极限模式下 `SetPlayerGameType`、`SetGameRulesInfoServer`、`SetGameDifficulty`、`SetDefaultGameType` 这几个接口不能使用，“同样原版指令也将不会生效”。
- 非极限模式、未开启作弊的世界里，`SetCommand` 能否执行需要作弊的指令：文档只提到极限模式的限制，没有说明这种情况【未验证】。
- 通过 `SetCommand` 执行时用的是哪个权限等级（例如执行者是普通成员时，能否执行 `/give`、`/op`）【未验证】。

### 指令权限相关接口（服务端，`CreateCommand(levelId)`）

| 接口 | 作用 | 取值 |
|---|---|---|
| `GetCommandPermissionLevel()` → int | 读取 OP 权限等级（对应 server.properties 的 `op-permission-level`） | 1 可绕过重生点保护；2 可使用所有单人游戏作弊命令；3 可使用大多数多人游戏独有命令；4 可使用所有命令 |
| `SetCommandPermissionLevel(opLevel)` → bool | 设置 OP 权限等级 | 同上。**不影响已经是 OP 的玩家**，只影响之后获得 OP 的玩家，建议在游戏初始化时调用 |
| `GetDefaultPlayerPermissionLevel()` → int | 读取新玩家加入时的权限身份（`default-player-permission-level`） | 0 Visitor；1 Member；2 Operator；3 自定义 |
| `SetDefaultPlayerPermissionLevel(opLevel)` → bool | 设置新玩家的权限身份 | 同上。**不影响已经加入过的玩家**，建议初始化时调用 |

单个玩家的权限在 `CreatePlayer(playerId)` 上调整（【文档】`1-ModAPI/接口/玩家/权限`）：`GetPlayerOperation()`（0 访客、1 成员、2 操作员、3 自定义）、`SetPermissionLevel(level)`（取值同前）、`SetOperatorCommandAbility(canOperate)`（是否能发送操作员命令）、`GetPlayerAbilities()`（返回含 `op`、`teleport` 等键的 dict）。

指令本身的权限等级（0 任何人 … 4 所有者，命令方块固定为 1）见 `netease-notes.md`。

---

## 7. 命令方块相关的 ModSDK 接口

### 方块实体接口（服务端，`CreateBlockEntity(levelId)`，2.10 新增）

【文档】`1-ModAPI/接口/方块/方块实体`

| 接口 | 参数 | 返回 |
|---|---|---|
| `SetCommandBlock(pos, dimensionId, cmd, name, mode, isConditional, redstoneMode)` | `pos` tuple(int,int,int)；`dimensionId` int；`cmd` 指令；`name` 悬浮文本；`mode` 见 CommandBlockType；`isConditional` 见 ConditionType；`redstoneMode` 见 RedstoneModeType | bool 是否设置成功 |
| `GetCommandBlock(pos, dimensionId)` | 同上 | dict：`cmd`(str)、`name`(str)、`mode`(int)、`isConditional`(int)、`redstoneMode`(int) |
| `ExecuteCommandBlock(pos, dimensionId)` | 同上 | bool 是否执行成功（“执行一次命令方块”） |

`SetCommandBlock` 的文档备注：如果调用时有玩家正打开着这个命令方块的界面，(1) 玩家改了内容再关闭界面，接口的设置可能被玩家的内容覆盖；(2) 玩家没改就关闭，客户端外观不会按服务端的修改更新。

尚未确认的点：
- `SetCommandBlock` 只“对命令方块进行内容设置”，**目标位置必须已经是命令方块**。传入的 `mode` 是否会把方块本身换成循环型/连锁型方块（三者在基岩版里是不同的方块 ID：`command_block`、`repeating_command_block`、`chain_command_block`），`isConditional` 是否同步修改方块状态 `conditional_bit`，都【未验证】。稳妥做法是先放置对应 ID 和朝向的方块，再用 `SetCommandBlock` 写入一致的 `mode`。
- 刻延迟（tick delay）、“执行第一个刻”等选项，文档中没有对应接口。

### 枚举（`serverApi.GetMinecraftEnum()`，【文档】）

```python
class CommandBlockType:   # 命令方块类型
    PULSE = 0   # 脉冲
    CYCLE = 1   # 循环
    CHAIN = 2   # 连锁

class ConditionType:      # 条件
    UNCONDITIONAL = 0   # 无条件
    CONDITIONAL = 1     # 有条件

class RedstoneModeType:   # 红石模式
    KEEP_ON = 0            # 保持开启
    REDSTONE_CONTROL = 1   # 红石控制
```

### 相关事件（服务端，【文档】`1-ModAPI/事件/方块`）

| 事件 | 时机 | 主要参数 |
|---|---|---|
| `CommandBlockContainerOpenEvent` | 玩家点击命令方块，尝试打开设置界面 | `playerId`、`isBlock`、`blockX/Y/Z`（isBlock 为 True 时有效）、`victimId`（命令方块矿车，isBlock 为 False 时有效）、`cancel` 可阻止打开 |
| `CommandBlockUpdateEvent` | 玩家尝试修改命令方块里的指令 | `playerId`、`playerUid`、`command`（新内容）、`isBlock`、`blockX/Y/Z`、`victimId`、`cancel` 可阻止修改 |

文档备注：对命令方块**矿车**设置 `cancel=True` 时，修改实际被阻止了，但修改者的客户端上看起来已经改了，这只是假象。

### 其他开关
- 游戏规则“启用命令方块”：`SetGameRulesInfoServer` 的 `cheat_info['command_blocks_enabled']`（【文档】`1-ModAPI/接口/世界/游戏规则`），或指令 `/gamerule commandblocksenabled true`。
- `IsDisableCommandMinecart()` / `SetDisableCommandMinecart(isDisable)`：停止/开启命令方块矿车的内置指令，**仅 Apollo 网络服可用**（【文档】游戏规则页）。

---

## 8. 在 Python 字符串里拼接指令

### 8.1 引号
- 指令里含 JSON（`tellraw`、`titleraw`）、方块状态（`["facing_direction"=1]`）或带空格的名字时，内部要用**半角双引号**。Python 外层用单引号最省事：`'/setblock 0 64 0 repeating_command_block ["facing_direction"=1]'`。
- **不要手工拼 JSON**。用 `json.dumps` 生成 rawtext，它会自动处理引号、反斜杠、换行（`\n`）的转义。`json` 在网易 Python 模块白名单内（官方指南《Python模块白名单》，`traceback`、`re` 也在其中）。

### 8.2 玩家名
- 名字带空格时必须加引号：`/tp "Steve Jobs" 0 64 0`、`@a[name="Steve Jobs"]`（模拟器语法检查通过）。
- 名字里本身带 `"` 或 `\` 时，能否用反斜杠转义【未验证】。
- **最好根本不拼名字**：把该玩家作为执行者（`SetCommand(cmd, playerId)`）并在指令里写 `@s`；要在文本里显示名字，用 rawtext 的 `{"selector":"@s"}` 组件。

### 8.3 数字与坐标
- 整数用 `'%d'`，浮点用 `'%.2f'`。不要直接 `str(x)`：很小的浮点数会变成 `1e-05` 这种科学计数法。
- 不要把元组直接格式化进去：`'%s' % str(pos)` 会得到 `(1.0, 2.0, 3.0)`。应写 `'%.2f %.2f %.2f' % tuple(pos)`。
- 方块坐标（setblock/fill）用整数。实体坐标可以用小数，方块中心是 `x + 0.5`。

### 8.4 Python 2.7 的 str / unicode
Python 2 里有两种字符串：`str`（字节）和 `unicode`。两者混用、且 `str` 里含中文（非 ASCII 字节）时，`%` 格式化、`+` 拼接、`json.dumps(..., ensure_ascii=False)` 都可能抛出 `UnicodeDecodeError`。

- 文件第一行写 `# -*- coding: utf-8 -*-`，这样源码里的 `'中文'` 是 UTF-8 编码的 `str`，`u'中文'` 是 `unicode`。
- 引擎接口（例如 `GetName()`）返回的是 `str` 还是 `unicode`，文档只写了“str”，实际类型【未验证】。所以拼接前先统一转换。
- `SetCommand` 是否接受 `unicode` 参数【未验证】（Python 层直接把参数交给 C++，不做转换）。稳妥起见，**最终传入 UTF-8 编码的 `str`**。
- `json.dumps` 默认 `ensure_ascii=True`，中文会变成 `\u6b22\u8fce` 这样的转义。结果是纯 ASCII，不会有编码问题；这是标准 JSON，模拟器能解析，但游戏内显示是否正常【未验证】。下面的辅助函数用 `ensure_ascii=False` 再编码成 UTF-8，与在聊天栏手写中文的效果一致。
- 颜色符号 `§` 在 `unicode` 里写作 `u'\u00a7'` 或 `u'§'`（需要 coding 声明）。

```python
# -*- coding: utf-8 -*-
import json


def to_unicode(s):
    """str(UTF-8 字节) -> unicode；其他类型原样返回"""
    if isinstance(s, str):
        return s.decode('utf-8')
    return s


def to_utf8(s):
    """unicode -> str(UTF-8 字节)；其他类型原样返回"""
    if isinstance(s, unicode):
        return s.encode('utf-8')
    return s


def _norm(o):
    """把 dict/list 里的所有字符串统一转成 unicode"""
    if isinstance(o, dict):
        return dict((to_unicode(k), _norm(v)) for k, v in o.items())
    if isinstance(o, (list, tuple)):
        return [_norm(v) for v in o]
    return to_unicode(o)


def rawtext(parts):
    """parts: rawtext 组件列表，如 [{'text': u'你好 '}, {'selector': '@s'}]。返回 UTF-8 str"""
    s = json.dumps({u'rawtext': _norm(parts)}, ensure_ascii=False, separators=(',', ':'))
    return to_utf8(s)


def quote_name(name):
    """把玩家名包成 "名字"；含引号或反斜杠时拒绝（能否转义未验证）"""
    name = to_unicode(name)
    if u'"' in name or u'\\' in name:
        raise ValueError('name contains quote/backslash')
    return to_utf8(u'"%s"' % name)

# 用法：cmd = '/tellraw @a ' + rawtext([{'text': u'§e欢迎 '}, {'selector': '@s'}])
```

---

## 9. 完整示例（服务端系统）

以下示例都是服务端系统类。注册方式见 netease-mod-dev 的 `modMain.py` 写法（`serverApi.RegisterSystem(命名空间, 系统名, 类路径)`）。

验证范围：示例代码在 Python 2.7.18 下用**模拟的** `mod.server.extraServerApi` 跑过，确认能编译、传给 `SetCommand` 的都是 UTF-8 `str`、中文和带引号的名字不会抛编码异常；示例生成的每一条指令都通过了 `sim.py check` 语法检查（检查时去掉开头的 `/`）。**没有在游戏内实测**。

### 示例 1：玩家进入后发放新手物品（显式执行者 + 检查返回值）

```python
# -*- coding: utf-8 -*-
import mod.server.extraServerApi as serverApi

ServerSystem = serverApi.GetServerSystemCls()
compFactory = serverApi.GetEngineCompFactory()

WELCOME_COMMANDS = (
    '/give @s diamond 3',
    '/effect @s speed 30 1 true',
    '/tag @s add newbie',
)


class WelcomeServerSystem(ServerSystem):
    def __init__(self, namespace, systemName):
        ServerSystem.__init__(self, namespace, systemName)
        self.cmdComp = compFactory.CreateCommand(serverApi.GetLevelId())
        self.ListenForEvent(serverApi.GetEngineNamespace(), serverApi.GetEngineSystemName(),
                            'ClientLoadAddonsFinishServerEvent', self, self.OnClientReady)

    def OnClientReady(self, event):
        playerId = event['playerId']
        for cmd in WELCOME_COMMANDS:
            # 传 playerId：@s 就是这名玩家，不会随机挑人
            if not self.cmdComp.SetCommand(cmd, playerId):
                print '[Welcome] failed: %s' % cmd
```

### 示例 2：用 json.dumps 生成 tellraw / titleraw（含中文与玩家名）

```python
# -*- coding: utf-8 -*-
import json
import mod.server.extraServerApi as serverApi

ServerSystem = serverApi.GetServerSystemCls()
compFactory = serverApi.GetEngineCompFactory()


def to_unicode(s):
    return s.decode('utf-8') if isinstance(s, str) else s


def to_utf8(s):
    return s.encode('utf-8') if isinstance(s, unicode) else s


def _norm(o):
    if isinstance(o, dict):
        return dict((to_unicode(k), _norm(v)) for k, v in o.items())
    if isinstance(o, (list, tuple)):
        return [_norm(v) for v in o]
    return to_unicode(o)


def rawtext(parts):
    return to_utf8(json.dumps({u'rawtext': _norm(parts)}, ensure_ascii=False, separators=(',', ':')))


class BroadcastServerSystem(ServerSystem):
    def __init__(self, namespace, systemName):
        ServerSystem.__init__(self, namespace, systemName)
        self.cmdComp = compFactory.CreateCommand(serverApi.GetLevelId())
        self.ListenForEvent(serverApi.GetEngineNamespace(), serverApi.GetEngineSystemName(),
                            'ClientLoadAddonsFinishServerEvent', self, self.OnClientReady)

    def OnClientReady(self, event):
        pid = event['playerId']
        # 名字用 selector 组件显示，不需要拼玩家名；执行者是该玩家，所以 @s = 他
        msg = rawtext([{'text': u'§e[公告] §f欢迎 '}, {'selector': '@s'}, {'text': u' 加入！'}])
        self.cmdComp.SetCommand('/tellraw @a ' + msg, pid)

        # 文本里确实要用名字时：先统一成 unicode，再交给 json.dumps 转义
        name = compFactory.CreateName(pid).GetName()
        tip = rawtext([{'text': u'你好，%s\n输入 /help 查看帮助' % to_unicode(name)}])
        self.cmdComp.SetCommand('/titleraw @s actionbar ' + tip, pid)
```

### 示例 3：showOutput + OnCommandOutputServerEvent

```python
# -*- coding: utf-8 -*-
import mod.server.extraServerApi as serverApi

ServerSystem = serverApi.GetServerSystemCls()
compFactory = serverApi.GetEngineCompFactory()


class QueryServerSystem(ServerSystem):
    def __init__(self, namespace, systemName):
        ServerSystem.__init__(self, namespace, systemName)
        self.cmdComp = compFactory.CreateCommand(serverApi.GetLevelId())
        ns, sysName = serverApi.GetEngineNamespace(), serverApi.GetEngineSystemName()
        self.ListenForEvent(ns, sysName, 'ClientLoadAddonsFinishServerEvent', self, self.OnClientReady)
        self.ListenForEvent(ns, sysName, 'OnCommandOutputServerEvent', self, self.OnCommandOutput)

    def OnClientReady(self, event):
        # showOutput=True：成功时输出到该玩家聊天栏，并触发 OnCommandOutputServerEvent
        ok = self.cmdComp.SetCommand('/time query daytime', event['playerId'], True)
        print '[Query] SetCommand returned %s' % ok

    def OnCommandOutput(self, event):
        # command 可能为空（部分命令没有命令名称）；message 的格式未验证，先打印出来看
        print '[Query] command=%r message=%r' % (event.get('command'), event.get('message'))
```

### 示例 4：GlobalCommandServerEvent 拦截命令方块里的危险指令

```python
# -*- coding: utf-8 -*-
import mod.server.extraServerApi as serverApi

ServerSystem = serverApi.GetServerSystemCls()

BLOCKED_FROM_COMMAND_BLOCK = ('kill', 'clear', 'fill', 'clone')


def to_unicode(s):
    return s.decode('utf-8') if isinstance(s, str) else s


class GuardServerSystem(ServerSystem):
    def __init__(self, namespace, systemName):
        ServerSystem.__init__(self, namespace, systemName)
        self.ListenForEvent(serverApi.GetEngineNamespace(), serverApi.GetEngineSystemName(),
                            'GlobalCommandServerEvent', self, self.OnGlobalCommand)

    def OnGlobalCommand(self, event):
        cmd = to_unicode(event.get('command', u'')).strip().lstrip(u'/')
        root = cmd.split(u' ', 1)[0].lower()
        if 'entityId' not in event and root in BLOCKED_FROM_COMMAND_BLOCK:   # 没有 entityId = 命令方块
            event['cancel'] = True
            print '[Guard] blocked command block at %s dim=%s: %s' % (
                event.get('blockPos'), event.get('dimension'), cmd.encode('utf-8'))
        # 注意：这里不要调用 SetCommand，它会再次触发本事件。
        # 只看首个单词能被 "execute ... run kill" 绕过，需要更严格时要继续解析 run 之后的部分。
```

### 示例 5：用指令放置循环命令方块，再用 SetCommandBlock 写入内容

```python
# -*- coding: utf-8 -*-
import mod.server.extraServerApi as serverApi

ServerSystem = serverApi.GetServerSystemCls()
compFactory = serverApi.GetEngineCompFactory()

PARTICLE_CMD = 'execute as @a[tag=vip] at @s run particle minecraft:basic_flame_particle ~ ~2 ~'


class CommandBlockBuilder(ServerSystem):
    def __init__(self, namespace, systemName):
        ServerSystem.__init__(self, namespace, systemName)
        self.levelId = serverApi.GetLevelId()
        self.cmdComp = compFactory.CreateCommand(self.levelId)
        self.ListenForEvent(serverApi.GetEngineNamespace(), serverApi.GetEngineSystemName(),
                            'ClientLoadAddonsFinishServerEvent', self, self.OnClientReady)

    def OnClientReady(self, event):
        self.Build(event['playerId'], (10, 64, 10))

    def Build(self, playerId, pos):
        x, y, z = pos
        # 1) 确保命令方块可以运行
        self.cmdComp.SetCommand('/gamerule commandblocksenabled true', playerId)
        # 2) 放一个朝上的循环命令方块；execute in 固定在主世界，不受执行者所在维度影响
        place = '/execute in overworld run setblock %d %d %d repeating_command_block ["facing_direction"=1]' % (x, y, z)
        if not self.cmdComp.SetCommand(place, playerId):
            print '[Builder] setblock failed'
            return
        # 3) 下一帧再写内容（SetBlockNew 文档建议放置后隔一帧再操作该方块，这里沿用）
        compFactory.CreateGame(self.levelId).AddTimer(0.1, self.Fill, pos)

    def Fill(self, pos):
        enum = serverApi.GetMinecraftEnum()
        be = compFactory.CreateBlockEntity(self.levelId)
        ok = be.SetCommandBlock(pos, 0, PARTICLE_CMD, 'VIP 粒子',
                                enum.CommandBlockType.CYCLE,         # 与方块 ID（循环型）保持一致
                                enum.ConditionType.UNCONDITIONAL,
                                enum.RedstoneModeType.KEEP_ON)       # 保持开启，不需要红石
        print '[Builder] SetCommandBlock=%s now=%s' % (ok, be.GetCommandBlock(pos, 0))
```

---

## 10. 常见坑汇总

1. **不传 entityId**：执行者是随机玩家，`@s`/`~`/维度都不确定。务必传 ID。
2. **以为 showOutput 只管显示**：它同时决定 `OnCommandOutput*Event` 是否触发；执行者不是玩家时客户端事件一定不触发。
3. **在 GlobalCommandServerEvent 里调用 SetCommand**：会再次触发自身，可能无限递归。
4. **手拼 JSON**：中文、引号、换行转义容易出错。用 `json.dumps`，并统一 str/unicode。
5. **玩家名带空格**：要加引号；更好的办法是用 `@s` 或 `{"selector":"@s"}`。
6. **极限模式**：需要作弊的指令、以及 3.7 列出的几个游戏规则类接口都不生效。
7. **SetCommandBlock 的目标不是命令方块**：先放好正确 ID 的命令方块再写内容；有玩家正打开界面时，设置可能被覆盖。
8. **用的是 Java 版语法**：网易版是基岩版内核，`execute` 只有新语法，没有 NBT。指令写好后用 `sim.py check` 检查。
9. **服务器刚启动就调用**：此时没有玩家，`entityId=None` 无人可选【未验证】。全局初始化指令放到第一个玩家加载完成后执行。

---

## 来源

- 官方 ModAPI 文档：`1-ModAPI/接口/世界/指令`（SetCommand、Get/SetCommandPermissionLevel、Get/SetDefaultPlayerPermissionLevel）、`1-ModAPI/事件/世界`（GlobalCommandServerEvent、CommandEvent、OnCommandOutputServerEvent、OnCommandOutputClientEvent、ClientLoadAddonsFinishServerEvent）、`1-ModAPI/接口/方块/方块实体`（SetCommandBlock、GetCommandBlock、ExecuteCommandBlock）、`1-ModAPI/事件/方块`、`1-ModAPI/枚举值/CommandBlockType`、`ConditionType`、`RedstoneModeType`、`1-ModAPI/接口/玩家/权限`、`1-ModAPI/接口/世界/游戏规则`、`1-ModAPI/更新信息/2.10`、`3.2`、`3.7`。
- MCStudio 自带示例 CommandTemplate：客户端加载完成后才调用 `SetCommand('/gamemode ...')`。
- 官方开发指南《Python模块白名单》（GitHub `MCNeteaseDevs/netease-bedrock-wiki`）：`json`、`traceback`、`re` 在白名单内。
- 本 Skill：`netease-notes.md`（权限等级、dm3～dm20）、`execute.md`；示例中的指令都用 `scripts/sim.py check` 做过语法检查。
