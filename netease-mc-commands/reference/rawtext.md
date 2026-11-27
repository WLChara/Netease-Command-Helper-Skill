# JSON 文本（tellraw / titleraw）

基岩版只支持 `rawtext` 结构。Java 版的 `"color"`、`"bold"`、`clickEvent`、`hoverEvent`、`"extra"` 都不支持。

## 结构

```json
{"rawtext":[ 组件, 组件, ... ]}
```

| 组件 | 写法 | 显示 |
|---|---|---|
| 文本 | `{"text":"你好"}` | 原文；`\n` 换行，`§` 颜色码可以写在文本里 |
| 选择器 | `{"selector":"@p"}` | 匹配实体的名字，多个时用逗号分隔 |
| 分数 | `{"score":{"name":"@p","objective":"kills"}}` | 分数值；`"name":"*"` 表示**看消息的那个玩家**自己的分数 |
| 翻译 | `{"translate":"%%s 击杀了 %%s","with":["A","B"]}` | 按语言文件键或模板替换参数 |
| 翻译（嵌套） | `{"translate":"x","with":{"rawtext":[{"selector":"@s"}]}}` | `with` 也可以是 rawtext |

## 示例

```mcfunction
tellraw @a {"rawtext":[{"text":"§e[公告] §f欢迎 "},{"selector":"@s"},{"text":" 加入！"}]}
titleraw @a actionbar {"rawtext":[{"text":"§a积分：§f"},{"score":{"name":"*","objective":"points"}}]}
titleraw @a title {"rawtext":[{"text":"§6第 "},{"score":{"name":"#round","objective":"game"}},{"text":" 回合"}]}
tellraw @a {"rawtext":[{"translate":"%%s 获胜！奖励 %%s 钻石","with":{"rawtext":[{"selector":"@p[tag=winner]"},{"score":{"name":"#reward","objective":"game"}}]}}]}
```

在指令里写 `translate` 模板时，占位符写作 `%%s`，按顺序取 `with` 中的参数。

### 位置参数 `%%1`～`%%9`

把 `s` 换成数字，按编号取 `with` 中的参数（从 1 开始），可以调换顺序或重复使用：

```mcfunction
tellraw @a {"rawtext":[{"translate":"Hello %%2 and %%1","with":["Steve","Alex"]}]}   # → Hello Alex and Steve
```

### 按分数选文本：一条指令，每个读者看到不同的文本

模板写 `%%%%s`，`with` 的**第一项放分数**，后面依次放各个选项：分数为 N 时显示分数后面的第 N 项。
分数用 `"name":"*"` 时取的是**看消息的那个玩家自己**的分数，所以一条 `titleraw @a ...` 就能让每个人看到各自的状态。

```mcfunction
# role 为 1/2/3 的玩家分别看到 Member / Moderator / Admin
titleraw @a actionbar {"rawtext":[{"translate":"身份：%%%%s","with":{"rawtext":[{"score":{"name":"*","objective":"role"}},{"text":"Member"},{"text":"Moderator"},{"text":"Admin"}]}}]}
```

原理：`%%s` 先被替换成分数（例如 `2`），和前面的 `%%` 拼成 `%%2`，再按位置参数取剩下的第 2 项。

- 分数必须是**正整数**，并且不能超过选项个数；只有 1～9 的显示有确定结论。分数为 0、负数、没有分数、≥10 时游戏里显示什么未经验证（模拟器会照样渲染，并给出 ⚠ 提示）。设计时让状态从 1 开始编号，需要超过 9 个选项时就嵌套一层。
- 选项可以是任意组件，包括带参数的 `translate`，因此可以嵌套：外层按“当前是哪个菜单”选，内层按“光标在哪一项”或“列表是否为空”选。
- 典型用法：把“按状态显示不同文本”的多条 `execute if score … run titleraw` 合并成一条。命令方块菜单、HUD、状态栏都适用，见 `scenarios/snowball-menu/SCENARIO.md`。
- `with` 里没被选中的选项也会被解析（选择器照常求值），但只是不显示，没有副作用。

来源：Bedrock Wiki > Raw Text（Ordering with %%# / Conditional Rawtext With translate），https://wiki.bedrock.dev/text/rawtext

## 格式码（§）

颜色：`§0` 黑 `§1` 深蓝 `§2` 深绿 `§3` 青 `§4` 深红 `§5` 紫 `§6` 金 `§7` 灰 `§8` 深灰 `§9` 蓝 `§a` 绿 `§b` 天蓝 `§c` 红 `§d` 粉 `§e` 黄 `§f` 白 `§g` 硬币金；
材质色：`§h` 石英 `§i` 铁 `§j` 下界合金 `§m` 红石 `§n` 铜 `§p` 金 `§q` 绿宝石 `§s` 钻石 `§t` 青金石 `§u` 紫水晶。
样式：`§l` 粗体、`§o` 斜体、`§k` 乱码、`§r` 重置。

基岩版里 `§m`、`§n` 是材质颜色，**不是**删除线和下划线。

## 常见错误

- 漏掉外层 `{"rawtext":[...]}`，直接写 `{"text":"..."}`（Java 写法）。
- 使用了全角引号 `“ ”`，或者 JSON 中多了尾逗号。
- `score` 组件的 `name` 写了选择器，但选中多个对象，会显示成逗号分隔的列表。
- 在 Python（`SetCommand`）里手工拼接 JSON 容易漏转义，应该用 `json.dumps` 生成后再拼进指令。
