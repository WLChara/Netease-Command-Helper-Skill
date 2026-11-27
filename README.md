# Netease Command Helper Skill

一个用于编写、检查、调试**网易版我的世界**（我的世界中国版，基岩版内核）指令的 Claude Skill，覆盖：

- 命令方块 / 连锁系统
- 行为包 `.mcfunction` 函数包与 `tick.json`
- ModSDK 中用 `SetCommand` 执行指令
- 网易自定义指令（`netease_commands` JSON + `CustomCommandTriggerServerEvent`）

## 包含什么

| 内容 | 说明 |
|---|---|
| `netease-mc-commands/SKILL.md` | 工作流程和最常见的错误清单（硬规则） |
| `netease-mc-commands/reference/` | 指令语法速查（网易版 1.21.120，114 条指令、355 个重载）、选择器、execute、rawtext、命令方块设计模式、函数包、网易差异、SetCommand、自定义指令、模拟器用法 |
| `netease-mc-commands/data/` | 指令语法树、枚举、物品/方块/实体 ID 与中文名、游戏中文提示文本 |
| `netease-mc-commands/scripts/sim.py` | 离线指令模拟器：语法检查，以及在虚拟世界中执行指令 |
| `netease-mc-commands/scenarios/` | 场景专题（雪球菜单等），含模板、生成器和验证场景 |
| `tests/` | 回归测试 |

## 安装

把 `netease-mc-commands/` 整个目录复制到 Claude Code 的 skills 目录：

- 个人使用：`~/.claude/skills/netease-mc-commands/`
- 只在某个项目中使用：`<项目>/.claude/skills/netease-mc-commands/`

之后在对话里提到命令方块、mcfunction、execute、记分板、选择器、tellraw 等需求时会自动使用。模拟器只需要 Python 3.7+，没有第三方依赖。

## 模拟器速览

Windows 用 `py -3`，其他系统用 `python3`，在 `netease-mc-commands/` 目录下运行：

```bash
py -3 scripts/sim.py check  方案.mcfunction --origin commandblock   # 语法与语义检查，报错格式与游戏一致
py -3 scripts/sim.py run    场景.mcfunction --strict                # 在虚拟世界中执行，用 #sim:expect 断言验证逻辑
py -3 scripts/sim.py syntax execute -v                              # 查看指令的全部写法
py -3 scripts/sim.py find   钻石剑                                  # 中文名 / ID 互查
```

`check` 能识别旧版 `execute` 语法并自动改写成新语法、Java 版选择器参数、全角符号、非法的方块状态和物品组件、命令方块中误用的 `@s` 等问题。`run` 支持模拟命令方块、循环命令方块、函数包与 `tick.json`、`schedule`、多名玩家和物品使用，详见 `reference/simulator.md`。

## 验证状态与局限

- 模拟器是离线模型：没有红石、实体 AI、物理和区块加载，地形只有超平坦地面。`run --strict` 遇到没有可靠模型的行为会停止（退出码 2），不会把“没模拟”当成“通过”。
- 文档中标注“未验证”“推断”的内容尚未在游戏中实测，例如：网易 `setblock … delete` 模式的语义、命令方块执行位置的精确坐标、`schedule` 与 `tick.json` 函数的执行者、translate 位置参数 `%%N` 的边界行为、`@n` 在网易版是否可用。
- 运行回归测试：`py -3 tests/run_tests.py`

欢迎通过 Issue 反馈实测结果，尤其是与文档不一致的地方。

## 声明

本项目是非官方的社区工具，与网易、Mojang、Microsoft 无关。Minecraft 及相关名称是其各自所有者的商标。第三方数据与文本的说明见 `THIRD_PARTY_NOTICES.md`。

本仓库暂未附带开源许可证。
