# 网易自定义指令（netease_commands）

网易 ModSDK 3.2 起，可以在**行为包里写 JSON** 注册新的斜杠指令（如 `/reward @p 10`），并在服务端 Python 中监听 `CustomCommandTriggerServerEvent` 实现它的功能。注册后的指令支持聊天栏预览、Tab 补全，可以在命令方块中使用，也可以通过 `SetCommand` 调用。本文说明 JSON 放在哪里、每个字段的含义、事件参数，并给出可以直接复制的完整示例和常见坑。

标注约定：**【指南】** 官方开发指南《自定义指令》原文；**【文档】** 官方 ModAPI 文档；**【核实】** 经过核实、指南和文档里没有写的行为；**【推断】** 根据以上资料推出、没有实机验证；**【未验证】** 资料里找不到依据，使用前请实测。

---

## 1. 版本与整体流程

| 版本 | 变化（【文档】更新信息） |
|---|---|
| 3.2（2025.1） | 新增自定义指令；新增 `CustomCommandTriggerServerEvent`、`GlobalCommandServerEvent`；SetCommand 支持任意实体 |
| 3.3（2025.3） | “自定义指令现支持**参数变体**配置，可在**不开启作弊**的情况下使用指令，并新增了一些参数类型”；事件新增 `variant` 参数 |

3.3 具体新增了哪些参数类型，文档没有列出【未验证】。如果玩家可能还在 3.2 客户端上，变体和较新的类型要先实测。

流程：

```
行为包/netease_commands/*.json ──(服务端加载世界时读取并注册)──▶ 原生指令表
   玩家聊天栏 / 命令方块 / SetCommand 输入 /reward @p 10
          │  引擎按 JSON 中的参数类型解析参数
          ▼
GlobalCommandServerEvent（可 cancel）──▶ CustomCommandTriggerServerEvent（你的 Python 代码）
          │  在事件 dict 里写 return_failed / return_msg_key
          ▼
执行者看到返回信息（失败时显示为红字）
```

`GlobalCommandServerEvent` 能监听到自定义指令（【指南】“可以监听所有指令，包括自定义指令”）。它与 `CustomCommandTriggerServerEvent` 的先后顺序，以及 cancel 后是否还会触发后者，文档没有写明，上图是【推断】。

---

## 2. 文件放在哪里

【指南】在**行为包根目录**下新建 `netease_commands` 目录，**每条指令一个 JSON 文件**。

```
behavior_pack_xxx/
├── pack_manifest.json
├── netease_commands/
│   ├── myteam_mymod_reward.json
│   └── myteam_mymod_lightning.json
└── myScripts/            # Python 脚本根目录
    ├── modMain.py
    └── commandServer.py
```

- 文件名推荐 `团队名_模组命名空间_指令名称`，例如 `craftStudio_customCommandDemo_explode.json`。**只能用英文、数字和下划线**，不能有中文或特殊字符（【指南】）。
- 【核实】游戏加载时会遍历每个已加载的包，读取名为 `netease_commands` 的目录，汇总所有指令后统一注册。
- 一个 JSON 文件里能否定义多条指令，指南没有提到【未验证】，请保持一文件一指令。
- 修改 JSON 后是否需要重进世界或重启服务端才生效【未验证】。注册发生在加载阶段，按需要重进世界处理。
- JSON 请写成标准 JSON，使用 UTF-8 编码，不要写注释和尾逗号。游戏的解析器是否容忍注释【未验证】。

---

## 3. JSON 结构

### 3.1 顶层字段

【指南】的完整示例（demo 中的 `customtest2`，文件 `netease_commands/craftStudio_customCommandDemo_customtest2.json`）：

```json
{
	"format_version": "0.0.1",
	"name": "customtest2",
	"description": "测试所有配置默认值的参数",
	"permission_level": "game_directors",
	"args": [
		{"name": "浮点数", "type": "float", "default": 123},
		{"name": "整数", "type": "int", "default": 12},
		{"name": "布尔值", "type":"bool", "default": true},
		{"name": "字符串", "type": "str", "default": "hello"},
		{"name": "目标", "type": "target", "default": "@s"},
		{"name": "位置", "type": "pos", "default": [2.5, 3.0, 4.4]},
		{
			"name": "实体",
			"type": "entity",
			"default": {"entityType": "minecraft:sheep"}
		},{
			"name": "物品",
			"type": "item",
			"default": {"itemName": "minecraft:apple"}
		}
	]
}
```

| 键 | 类型 | 默认值 | 说明（【指南】） |
|---|---|---|---|
| `format_version` | str | | 格式版本，填 `"0.0.1"` |
| `name` | str | | 指令名称（即玩家输入的 `/name`）。建议只用小写英文和下划线；大写或中文是否可用【未验证】 |
| `description` | str | | 指令描述（帮助和补全中显示）。也可以填语言文件（如 `zh_CN.lang`）里的键名；该语言文件放在资源包还是行为包，指南没有写明【未验证】 |
| `permission_level` | str | `game_directors` | 权限等级，见 3.2 |
| `requires_cheats` | bool | 推断为 `true` | 是否需要开启作弊才能使用。设为 `false` 即“不开作弊也能用”（3.3）。见下方说明 |
| `args` | list(object) | | 参数列表（第 0 套参数），见 3.3 |
| `args1` … `args9` | list(object) | | 额外的参数变体，见 3.4（3.3+） |

【核实】游戏读取这个 JSON 时，用 JSON Schema 声明了全部合法键。对照结果如下：
- 顶层键：`format_version`（必填）、`name`（必填）、`description`、`permission_level`、`requires_cheats`，以及 `args`～`args9`。
- 每个 `args` 是 0～9999 项的数组；参数对象中 `name`、`type` 必填，`options`、`default` 可选。
- 指南里没有提到的两个键是 `requires_cheats` 和 `options`，其余与指南一致。

关于 `requires_cheats`（“不开启作弊也能用”，3.3）：
- 【核实】该字段为假时，指令会带上“不算作弊”（NotCheat）标志，原版不需要作弊的 `list` `op` `deop` `kick` `gamerule` 也带这个标志。所以写 `"requires_cheats": false`，指令就能在未开作弊的世界中使用。
- 不写时的默认值没有确认。结合 3.3 之前自定义指令“需要作弊”的行为，推断默认为 `true`【推断】。

### 3.2 permission_level 可选值

| 值 | 【指南】含义 | 对应原版权限等级【推断】 |
|---|---|---|
| `any` | 任何人都可以运行 | 0 |
| `game_directors`（默认） | 任何操作员都可以运行，**包括命令方块** | 1 |
| `admin` | 任何操作员都可以运行，但**命令方块不能** | 2 |
| `host` | 任何服务器主机都可以运行 | 3 |
| `owner` | 只有专用服务器可以运行 | 4 |

右列的依据：名称与原版权限等级一致（见 `netease-notes.md`）；该字段决定指令的权限等级，与原版指令相同。

### 3.3 参数对象（args 列表中的每一项）

【指南】`args` 是对象列表，**列表顺序就是参数的输入顺序**。

| 键 | 类型 | 说明 |
|---|---|---|
| `name` | str | 参数名称，显示在输入提示里（如 `<目标: target>`） |
| `type` | str | 参数类型，可选值见第 4 节 |
| `options` | list(str) | 仅 `enum` / `enum_short` 使用：可选值列表，如 `["apple", "banana"]`（【核实】指南未列出） |
| `default` | any | 可选。参数默认值，可以是任意 JSON 数据；**有 `default` 的参数就是可选参数** |

规则（【指南】）：
- **含有 `default` 的参数必须排在列表尾部**，玩家在游戏中可以不填。
- `default` **不必和 `type` 一致**。例如 `{"name": "浮点数", "type": "float", "default": null}` 是合法的，玩家不填时得到 `None`。
- 没有 `default` 的参数是必填参数，例如 `{"name": "浮点数", "type": "float"}`。
- 输入提示中，必填参数显示为 `<名称: 类型>`，可选参数显示为 `[名称: 类型]`（指南截图所示）。

【文档】事件里的 `value`：玩家没有填写时，取 JSON 中 `default` 的值，并转成 Python 类型（`null`→`None`，数组→`tuple`）。由此**推断**：`default` 原样传入，不会按 `type` 重新解析。例如官方示例中 target 的 `"default": "@s"`，玩家不填时 `value` 很可能是字符串 `"@s"`，而不是实体 ID 元组。**建议可选的 target 参数一律用 `"default": null`**，再在代码里用 `origin['entityId']` 补上执行者。

【核实】不写任何 `args` 时，代码会补一个名为 `args` 的空参数表，即注册成无参数指令 `/name`【推断】。

### 3.4 参数变体：args1 … args9（3.3+）

【指南】写好一套参数后，可以用 `args1`、`args2` …… `args9` 再配置多套参数，加上 `args` 最多 10 套。事件的 `variant` 字段告诉你玩家用的是哪一套：`args` 为 0，`argsN` 为 N（【文档】“范围[0, 9]，对应json中args键中的数字，未配置变体则为0”）。

```json
{
    "format_version": "0.0.1",
    "name": "customtest3",
    "description": "测试参数变体",
    "args":  [ ... ],
    "args1": [ ... ],
    "args2": [ ... ]
}
```

**注意（【指南】）**：各变体在**开始分叉的位置**（例如第一个参数）上，参数类型不能相同。例如同时注册 `/explode <pos> <float>` 和 `/explode <float> <pos>`，玩家输入 `/explode 1 1 1 1` 时无法解析。如果一定要这样设计，就在最前面加一个 `enum` 或 `enum_short` 类型的参数来区分。指南截图里 demo 的 `customtest3` 显示为：

```
/customtest3 get <apple|banana> <方块: Block>
/customtest3 set <apple|banana> <群系: Biome>
```

官方 demo 的 `explode` 指令则用首个参数的类型区分：一套以 `pos`（爆炸坐标）开头，另一套以 `target`（爆炸实体）开头。指南截图中两套参数都显示为 `[...]`，即全部是可选参数。

【核实】每个变体会注册为同一指令的一个重载；`enum`/`enum_short` 参数会以“指令名 + args 键名 + 参数名”拼出一个枚举名进行注册【推断】。

---

## 4. 参数类型（type）与事件中 value 的 Python 类型

【文档】`CustomCommandTriggerServerEvent` 备注（指南说参数类型以此为准）。下表就是全部 16 种可选值：

| type | value 的 Python 类型 | 文档给出的格式示例 | 写 default 的建议 |
|---|---|---|---|
| `int` | int | `114` | `12`（指南示例） |
| `float` | float | `5.14` | `123`（指南示例） |
| `bool` | bool | `True` | `true`（指南示例） |
| `str` | str | `'niganma'` | `"hello"`（指南示例） |
| `enum` | str | 开发者在 JSON 中指定的某个字符串 | 见下方说明 |
| `enum_short` | str | 开发者在 JSON 中指定的某个字符串 | 见下方说明 |
| `block` | str | 方块 identifier，如 `'minecraft:grass'` | `null` |
| `item` | dict | `{'itemName': 'minecraft:apple'}` | `{"itemName": "minecraft:apple"}`（指南示例） |
| `pos` | tuple | 三个 float，如 `(-0.93, 81.25, -5.67)` | `[2.5, 3.0, 4.4]`（指南示例，转成 tuple）或 `null` |
| `target` | tuple | 所有匹配目标的 entityId，如 `('-139816907912', '-263852559602')` | **`null`**（见 3.3） |
| `entity` | dict | `{'entityType': 'minecraft:cow'}` | `{"entityType": "minecraft:sheep"}`（指南示例） |
| `effect` | dict | `{'name': 'absorption', 'id': 22}`，`id` 为 EffectType 枚举 | `null` |
| `dimension` | dict | `{'name': 'nether', 'id': 1}` | `null` |
| `biome` | dict | `{'name': 'bamboo_jungle', 'biomeType': 48}`，BiomeType 枚举 | `null` |
| `structure` | dict | `{'name': 'ancient_city', 'structureType': 15}`，StructureFeatureType 枚举 | `null` |
| `enchant` | dict | `{'identifier': 'knockback', 'type': 12}`，EnchantType 枚举 | `null` |

补充说明：
- **enum / enum_short 的可选值写在 `options` 数组里**（【核实】见 3.3；指南正文只说“具体见示例 mod 中的 `customtest3`”），例如：
  ```json
  {"name": "水果", "type": "enum", "options": ["apple", "banana"]}
  ```
  玩家输入其中一个值，事件里 `value` 就是该字符串。两者的区别文档没有说明：【核实】两种类型在注册时只差一个参数选项（`enum_short` 或 `enum` 之一多设置了选项值 1，对应原版的 `EnumAutocompleteExpansion`），推测只影响补全列表如何展开，取值规则相同【推断】。
- 16 种类型及其内部编号（【核实】）：bool 1、int 2、float 3、str 4、target 5、pos 6、item 7、entity 8、enum 9、enum_short 10、block 11、enchant 12、dimension 13、biome 14、structure 15、effect 16。不在这张表里的 `type` 会被 Schema 拒绝。
- `pos` 中的 `~`、`^` 会被引擎换算成什么，文档没有说明。从示例值看是绝对坐标【推断】，请实测。
- `target` 的选择器一个都没匹配到时，是空元组、还是指令直接报错、不触发事件【未验证】。代码里两种情况都要处理。
- `str` 参数能否带空格（例如加引号 `"hello world"`）【未验证】。
- `str`、`block` 以及 dict 内的字符串在 Python 2.7 中是 `str` 还是 `unicode`【未验证】，处理中文前先统一转换（见第 6 节的 `to_unicode`）。

---

## 5. CustomCommandTriggerServerEvent（服务端）

【文档】`1-ModAPI/事件/世界`、更新信息 3.2 / 3.3

| 参数 | 类型 | 说明 |
|---|---|---|
| `command` | str | 自定义命令名称，对应 JSON 中的 `name` |
| `args` | list(dict) | 参数列表，每项为 `{'name': 参数名, 'type': 类型, 'value': 值}`；玩家没填的参数取 `default` |
| `variant` | int | 变体编号 0～9（`args`=0，`argsN`=N），未配置变体时为 0 |
| `origin` | dict | 触发源，见下表 |
| `return_failed` | bool | **可写**。是否执行失败，默认 `False`；为 `True` 时返回信息以红字显示 |
| `return_msg_key` | str | **可写**。返回给玩家或命令方块的信息，也可以是语言文件（.lang）中的键；默认 `commands.custom.success`（“自定义命令执行成功”） |

`origin`：

| 键 | 类型 | 说明 |
|---|---|---|
| `entityId` | str | 触发指令的实体 ID。**由命令方块触发时没有这个键** |
| `dimension` | int | 维度 ID：0 主世界、1 下界、2 末地，或其他自定义维度 |
| `blockPos` | tuple | 触发指令的实体或命令方块的整数坐标 |

写法要点：
- 和其他事件的 `cancel` 一样，**直接修改传进来的 dict**：`event['return_failed'] = True`、`event['return_msg_key'] = '...'`。
- 引擎在你的处理函数返回后读取结果【推断】。用 `AddTimer` 等方式延后执行的逻辑无法再修改返回信息，需要延后提示时，自己用 `tellraw` 发。
- **所有 mod 的自定义指令都走这同一个事件**。处理函数先判断 `event['command']` 是不是自己的指令，不是就直接 `return`，不要改别人的 `return_failed`。
- `return_msg_key` 填普通文字还是语言键都可以（文档：“也支持通过语言文件定义”）。语言键能否带 `%s` 参数【未验证】。
- 命令方块触发时 `origin` 里没有 `entityId`，要用 `origin.get('entityId')`；参数中 `@s` 的含义也随之不同。

---

## 6. 完整示例

示例实现两条指令：
- `/reward [目标: target] [金币: int]`：给目标的计分项 `coins` 加分，并发私信。只有一套参数。
- `/lightning [位置: pos]` 和 `/lightning <目标: target>`：在坐标处或每个目标处召唤闪电。两套参数，靠首个参数的类型（pos / target）区分，与官方 `explode` demo 的设计相同。

### 6.1 `netease_commands/myteam_mymod_reward.json`

```json
{
    "format_version": "0.0.1",
    "name": "reward",
    "description": "给目标发放金币（计分项 coins）",
    "permission_level": "game_directors",
    "requires_cheats": false,
    "args": [
        {"name": "目标", "type": "target", "default": null},
        {"name": "金币", "type": "int", "default": 10}
    ]
}
```

### 6.2 `netease_commands/myteam_mymod_lightning.json`

```json
{
    "format_version": "0.0.1",
    "name": "lightning",
    "description": "在指定位置或目标处召唤闪电",
    "permission_level": "game_directors",
    "args": [
        {"name": "位置", "type": "pos", "default": null}
    ],
    "args1": [
        {"name": "目标", "type": "target"}
    ]
}
```

`/lightning` 不带参数时匹配 `args`（位置为 `None`），`/lightning ~ ~5 ~` 匹配 `args`，`/lightning @e[type=cow]` 匹配 `args1`（variant 为 1）。

### 6.3 `myScripts/modMain.py`

```python
# -*- coding: utf-8 -*-
from mod.common.mod import Mod
import mod.server.extraServerApi as serverApi


@Mod.Binding(name="MyMod", version="0.0.1")
class MyMod(object):
    def __init__(self):
        pass

    @Mod.InitServer()
    def InitServer(self):
        serverApi.RegisterSystem("MyMod", "CommandServer", "myScripts.commandServer.CommandServer")
```

（`clsPath` 的写法以 netease-mod-dev 的 architecture 说明为准：从脚本根目录开始的点分路径。）

### 6.4 `myScripts/commandServer.py`

```python
# -*- coding: utf-8 -*-
import json
import traceback
import mod.server.extraServerApi as serverApi

ServerSystem = serverApi.GetServerSystemCls()
compFactory = serverApi.GetEngineCompFactory()

DIM_NAMES = {0: 'overworld', 1: 'nether', 2: 'the_end'}   # 网易自定义维度为 dm3~dm20


def to_unicode(s):
    return s.decode('utf-8') if isinstance(s, str) else s


def to_utf8(s):
    return s.encode('utf-8') if isinstance(s, unicode) else s


def arg_values(event):
    """event['args'] -> {参数名(unicode): value}；参数名就是 JSON 里的 name"""
    result = {}
    for a in event.get('args') or []:
        result[to_unicode(a.get('name'))] = a.get('value')
    return result


def rawtext(text):
    """单段文字 -> rawtext JSON（UTF-8 str）"""
    return to_utf8(json.dumps({u'rawtext': [{u'text': to_unicode(text)}]},
                              ensure_ascii=False, separators=(',', ':')))


def fail(event, msg):
    event['return_failed'] = True
    event['return_msg_key'] = to_utf8(msg)


class CommandServer(ServerSystem):
    def __init__(self, namespace, systemName):
        ServerSystem.__init__(self, namespace, systemName)
        self.cmdComp = compFactory.CreateCommand(serverApi.GetLevelId())
        self.handlers = {
            'reward': self.OnReward,
            'lightning': self.OnLightning,
        }
        ns, sysName = serverApi.GetEngineNamespace(), serverApi.GetEngineSystemName()
        self.ListenForEvent(ns, sysName, 'CustomCommandTriggerServerEvent', self, self.OnCustomCommand)
        self.ListenForEvent(ns, sysName, 'ClientLoadAddonsFinishServerEvent', self, self.OnClientReady)

    def OnClientReady(self, event):
        # 计分项已存在时返回 False，可以忽略
        self.cmdComp.SetCommand('/scoreboard objectives add coins dummy 金币', event['playerId'])

    # ---------- 统一入口 ----------
    def OnCustomCommand(self, event):
        handler = self.handlers.get(event.get('command'))   # 指令名是纯 ASCII，str/unicode 都能查到
        if handler is None:
            return                                          # 别的 mod 的指令，不要动
        try:
            handler(event)
        except Exception:
            traceback.print_exc()
            fail(event, u'指令执行出错，请查看日志')

    # ---------- /reward [目标] [金币] ----------
    def OnReward(self, event):
        vals = arg_values(event)
        origin = event.get('origin') or {}
        targets = vals.get(u'目标')
        amount = vals.get(u'金币')

        if targets is None:                        # 没填目标（default 为 null）
            if 'entityId' not in origin:           # 命令方块触发：没有执行者可用
                fail(event, u'命令方块中必须写目标，例如 reward @p 10')
                return
            targets = (origin['entityId'],)
        if not targets:
            fail(event, u'没有找到目标')
            return
        if not isinstance(amount, (int, long)) or amount <= 0:
            fail(event, u'金币必须是正整数')
            return

        done = 0
        for eid in targets:
            # 以目标自己为执行者，@s 就是它
            if self.cmdComp.SetCommand('/scoreboard players add @s coins %d' % amount, eid):
                done += 1
                self.cmdComp.SetCommand('/tellraw @s ' + rawtext(u'§a你获得了 %d 金币' % amount), eid)
        event['return_msg_key'] = to_utf8(u'已向 %d 个目标发放 %d 金币' % (done, amount))

    # ---------- /lightning [位置] | /lightning <目标> ----------
    def OnLightning(self, event):
        vals = arg_values(event)
        origin = event.get('origin') or {}

        if event.get('variant') == 1:              # args1：/lightning <目标>
            targets = vals.get(u'目标') or ()
            for eid in targets:
                # 执行者是目标实体，~ ~ ~ 就是它的位置和维度
                self.cmdComp.SetCommand('/summon lightning_bolt ~ ~ ~', eid)
            if not targets:
                fail(event, u'没有找到目标')
                return
            event['return_msg_key'] = to_utf8(u'在 %d 个目标处召唤了闪电' % len(targets))
            return

        # variant 0：/lightning [位置]
        pos = vals.get(u'位置')
        if pos is None:                            # 没填位置：用触发者或命令方块所在方块
            x, y, z = origin['blockPos']
            pos = (x + 0.5, y, z + 0.5)
        dimId = origin.get('dimension', 0)
        dimName = DIM_NAMES.get(dimId, 'dm%d' % dimId)
        cmd = '/execute in %s run summon lightning_bolt %.2f %.2f %.2f' % (dimName, pos[0], pos[1], pos[2])
        # 命令方块触发时没有 entityId，传 None 会随机选一名玩家执行；
        # 坐标和维度都已写死，所以结果不受影响（但服务器上没有玩家时可能失败，未验证）
        if not self.cmdComp.SetCommand(cmd, origin.get('entityId')):
            fail(event, u'召唤闪电失败')
            return
        event['return_msg_key'] = to_utf8(u'已召唤闪电')
```

验证范围：这段 Python 在 Python 2.7.18 下用**模拟的** SDK 跑过以下情况：参数名和值为 str 或 unicode、命令方块来源（没有 `entityId`）、target 为空元组、变体 1、自定义维度、别的 mod 的指令，结果符合预期。生成的指令（`scoreboard objectives add coins dummy 金币`、`scoreboard players add @s coins 10`、`tellraw @s {"rawtext":[...]}`、`summon lightning_bolt ~ ~ ~`、`execute in dm5 run summon lightning_bolt 1.50 70.00 -3.25` 等）都通过了 `scripts/sim.py check` 语法检查。**JSON 定义和事件的实际行为没有在游戏内实测**。

### 6.5 调用方式

| 场景 | 写法 |
|---|---|
| 聊天栏 | `/reward`、`/reward @a 50`、`/lightning`、`/lightning ~ ~10 ~`、`/lightning @e[type=cow]` |
| 命令方块（`permission_level` 为 `game_directors` 时指南明确支持；`any` 按权限等级推断也可以【推断】） | `reward @p 5`。这时 `origin` 没有 `entityId`，所以 `/reward` 不带目标会返回失败，这正是示例要演示的处理 |
| Python | `cmdComp.SetCommand('/reward @s 20', playerId)`（【指南】“使用SetCommand接口可以触发自定义指令”） |

---

## 7. 常见坑

1. **目录或文件名写错**：目录必须叫 `netease_commands`，放在**行为包**根目录；文件名只用英文、数字、下划线。
2. **可选参数放在中间**：有 `default` 的参数必须全部排在列表尾部。
3. **target 的 default 写成 `"@s"`**：玩家不填时，得到的很可能是字符串 `"@s"`，不是实体 ID 元组（见 3.3）。用 `null`，再在代码里取 `origin['entityId']`。
4. **变体首参类型相同**：例如 `<pos> <float>` 和 `<float> <pos>` 会冲突。用不同类型开头，或在前面加 `enum`/`enum_short` 参数区分。
5. **处理函数没有按指令名过滤**：所有 mod 的自定义指令都触发同一个事件，改了别人的 `return_failed` 会让别的 mod 的指令显示失败。
6. **命令方块触发时取 `origin['entityId']` 抛 KeyError**：命令方块没有这个键，要用 `.get()`。
7. **与已有指令重名**：【核实】注册前会先按名字查找已有指令，找到就跳过这条定义【推断】。所以和原版指令（`give`、`tp`……）或别的 mod 同名的自定义指令很可能**静默失效**。指令名要加上自己的前缀，例如 `mymod_reward`。
8. **在处理函数里异步设置结果**：`return_failed`/`return_msg_key` 要在处理函数返回前写好【推断】。
9. **中文参数名与 Python 2 编码**：查找参数时把名字统一转成 `unicode` 再比较（示例里的 `arg_values`）；或者 JSON 里的参数名用英文（代价是输入提示显示英文）。
10. **enum 没写 `options`**：`enum`/`enum_short` 参数必须用 `options` 数组给出可选值。
11. **默认需要作弊**：没开作弊的世界（例如大部分生存服）里，要写 `"requires_cheats": false` 才能使用；默认值推断为需要作弊，请实测。
12. **调试**：监听 `GlobalCommandServerEvent` 并打印 `command`，可以确认指令确实到达了服务端，以及参数的原始文本。

---

## 8. 未验证事项一览

| 事项 | 现状 |
|---|---|
| enum / enum_short 的区别 | 键名已确认为 `options`；两者区别推断仅在补全展示 |
| `requires_cheats` 的默认值 | 键名已确认；默认值推断为 `true` |
| 3.3 新增了哪些参数类型 | 文档未列出 |
| description / return_msg_key 所用语言文件放在哪个包 | 未写明 |
| 一个文件定义多条指令、热重载 | 未写明 |
| target 的 default 为 `"@s"` 时 value 的实际值 | 按文档规则推断为字符串 `"@s"` |
| pos 中的相对坐标如何换算；target 无匹配时的行为 | 未写明 |
| 与已有指令重名时的处理 | 推断为跳过注册 |
| 事件中字符串是 str 还是 unicode | 未写明 |

---

## 来源

- 官方开发指南《自定义指令》：`https://mc.163.com/dev/mcmanual/mc-dev/mcguide/20-玩法开发/15-自定义游戏内容/9-自定义指令.html`（GitHub `MCNeteaseDevs/netease-bedrock-wiki` 中有同名源文件与截图）。目录、文件命名、顶层字段、permission_level 取值、参数对象、default 规则、变体规则和 demo 说明都来自这里。
- 官方开发指南《Demo示例》（`mcguide/20-玩法开发/13-模组SDK编程/60-Demo示例`）：列有“自定义指令-CustomCommandDemo”。
- 官方 ModAPI 文档：`1-ModAPI/事件/世界`（CustomCommandTriggerServerEvent、GlobalCommandServerEvent）、`1-ModAPI/更新信息/3.2`、`3.3`、`1-ModAPI/接口/世界/指令`。
