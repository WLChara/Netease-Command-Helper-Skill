# 函数包（.mcfunction）

## 目录结构

```
<行为包>/
  manifest.json
  functions/
    tick.json                 每刻自动执行的函数列表（可选）
    game/
      init.mcfunction         → /function game/init
      loop.mcfunction         → /function game/loop
```

函数名就是相对 `functions/` 的路径（不含扩展名，用 `/` 分隔），可以加命名空间形式的目录，如 `functions/mymap/start.mcfunction` → `/function mymap/start`。

`tick.json`：

```json
{ "values": ["game/loop"] }
```

`manifest.json` 的 `header.min_engine_version` 决定函数按哪个指令版本解析。版本太旧时会退回旧语法（例如旧版 execute），建议填写与游戏一致的较新版本，如 `[1, 21, 0]`。没有填写 `min_engine_version` 时函数无法运行（游戏中有对应报错：“您必须在行为包的 manifest.json 上指定一个 min_engine_version”）。

## 书写规则

- 一行一条指令，开头不要加 `/`；`#` 开头的行是注释，空行会被忽略。
- **只要有一行语法错误，整个函数都不会被加载**，调用时提示“未找到 xxx 功能”，具体错误在内容日志里。所以交付前必须用 `sim.py check` 检查整个文件。
- 一次 `/function` 调用（包括它嵌套调用的函数）最多执行 `functionCommandLimit`（默认 10000）条指令。
- 函数里的 `@s`、`~ ~ ~` 继承调用者：玩家执行 `/function` 时就是该玩家；命令方块调用时没有执行者，位置是命令方块的位置；`tick.json` 中的函数没有执行者（原版规则，网易端未实测）。
- 函数可以调用自己（递归），但要有终止条件，并注意指令数上限。
- 修改函数文件后，用 `/reload` 重新加载（需要相应权限）。

## 延迟执行：schedule

```mcfunction
schedule delay add game/next 20t          # 20 刻后执行（t 刻 / s 秒 / d 游戏日）
schedule delay add game/next 5s append    # append：保留已有计划，再追加一次
schedule delay clear game/next
schedule on_area_loaded add 0 0 0 15 0 15 game/build    # 区块加载后执行
```

默认的 `replace` 模式会覆盖同名函数尚未执行的计划。

## 推荐模式

```mcfunction
# functions/game/init.mcfunction —— 只调用一次
scoreboard objectives add game dummy
scoreboard players set #round game 1
tag @a add playing

# functions/game/loop.mcfunction —— 写进 tick.json，每刻执行
execute as @a[tag=playing] at @s if block ~ ~-1 ~ gold_block run scoreboard players add @s game 1
execute as @a[tag=playing,scores={game=100..}] run function game/win
```

在模拟器里测试：`sim.py run 测试场景.mcfunction --functions <行为包目录>`（行为包根目录或其 `functions` 目录都可以）。加载时会逐个检查函数文件，有错误的函数会被标记为“游戏不会加载”；`tick.json` 中的函数会在 `#sim:tick` / `#sim:loop` 推进时间时每刻执行。

关于初始化：在 tick 函数开头写 `scoreboard objectives add ...` 也能用（记分项已存在时这条会失败，但不影响后面的指令），只是每刻都会产生一条失败记录。更干净的做法是单独的初始化函数，由按钮或玩家进入时调用一次。
