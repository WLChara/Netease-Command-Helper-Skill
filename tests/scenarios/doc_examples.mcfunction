# 文档中的示例必须能通过模拟器（reference/simulator.md、command-blocks.md、execute.md、rawtext.md）
#sim:player Alex 10 -60 0 survival
scoreboard objectives add coins dummy
scoreboard players set @a coins 10
#sim:as commandblock 0 -60 5
execute as @a[scores={coins=10..}] run scoreboard players remove @s coins 10
#sim:expect score Alex coins 0
#sim:conditional
give @a[scores={coins=0}] diamond 1
#sim:expect success

# command-blocks.md 模式 1：按钮初始化
scoreboard objectives add game dummy
scoreboard players set #timer game 60
scoreboard objectives setdisplay sidebar game
#sim:expect score #timer game 60

# 模式 3：计时器（把 #timer 调到 1 再走一轮）
scoreboard players set #timer game 1
scoreboard players remove #timer game 1
execute if score #timer game matches 0 run say 时间到！
#sim:conditional
scoreboard players set #timer game -1
#sim:expect score #timer game -1
#sim:expect output 时间到！

# 模式 4：物品检测与消耗
give Alex emerald 5
execute as @a[hasitem={item=emerald,quantity=5..}] run tag @s add can_buy
execute as @a[tag=can_buy] run clear @s emerald 0 5
execute as @a[tag=can_buy] run give @s diamond 1
tag @a remove can_buy
#sim:expect count @a[hasitem={item=emerald,quantity=1..}] 0
#sim:expect count @a[hasitem={item=diamond,quantity=2}] 1

# 模式 5 与 rawtext.md
titleraw @a actionbar {"rawtext":[{"text":"§a金币：§f"},{"score":{"name":"*","objective":"coins"}}]}
tellraw @a {"rawtext":[{"translate":"%%s 获胜！奖励 %%s 钻石","with":{"rawtext":[{"selector":"@p"},{"text":"3"}]}}]}
#sim:expect output 获胜！奖励 3 钻石

# execute.md 常用写法
#sim:as Steve
setblock 0 -61 0 diamond_block
execute as @a at @s if block ~ ~-1 ~ diamond_block run effect @s speed 1 1 true
#sim:expect success
execute as @p at @s anchored eyes positioned ^ ^ ^3 run setblock ~ ~ ~ glowstone
#sim:expect block 0 -59 3 glowstone
scoreboard objectives add kills dummy
scoreboard players set #target kills 2
scoreboard players set Steve kills 3
execute as @a if score @s kills >= #target kills run tag @s add winner
#sim:expect tag @a[name=Steve] winner
execute in dm3 run tp @a[tag=winner] 0 100 0
#sim:expect success
