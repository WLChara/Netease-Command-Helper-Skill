# command-blocks.md「多人系统模式」中的写法
#sim:player Alex 3 -60 0
#sim:player Bob 6 -60 0
scoreboard objectives add id dummy
scoreboard objectives add tmp dummy
scoreboard players set #next id 0

# 给每个玩家编号：每刻一个（命令方块在主世界 0 -60 0）
#sim:as commandblock 0 -60 0
#sim:loop 4
execute if entity @a[tag=!has_id] run scoreboard players add #next id 1
#sim:conditional
scoreboard players operation @a[tag=!has_id,c=1] id = #next id
#sim:conditional
tag @a[tag=!has_id,c=1,scores={id=1..}] add has_id
#sim:endloop
#sim:expect score Steve id 1
#sim:expect score Alex id 2
#sim:expect score Bob id 3
#sim:expect count @a[tag=has_id] 3

# 跨维度挑最小编号：Alex 去下界，Alex 与 Bob 待处理
execute in nether run tp Alex 0 64 0
tag Alex add pending
tag Bob add pending
scoreboard players set #pick id 2147483647
scoreboard players operation #pick id < @a[tag=pending] id
#sim:expect score #pick id 2
execute as @a[tag=pending] if score @s id = #pick id run tag @s add cur
#sim:expect count @a[tag=cur] 1
#sim:expect tag @a[name=Alex] cur

# 相减判零：找编号为 3 的人
scoreboard players set #key id 3
execute as @a run scoreboard players operation @s tmp = @s id
scoreboard players operation @a tmp -= #key id
tellraw @a[scores={tmp=0}] {"rawtext":[{"text":"有人向你发出了请求"}]}
#sim:expect output @a[name=Bob] 有人向你发出了请求
#sim:expect not output @a[name=Steve] 有人向你发出了请求
#sim:expect count @a[scores={tmp=..-1}] 2

# 坑：= @a id 会被最后一个来源覆盖
scoreboard players operation @a tmp = @a id
#sim:expect count @a[scores={tmp=3}] 3
