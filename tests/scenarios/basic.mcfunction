# 基础场景：记分板 + 标签 + execute 条件 + 命令方块
#sim:player Alex 10 -60 0 survival
scoreboard objectives add points dummy "积分"
scoreboard players set @a points 0
scoreboard players add Steve points 5
#sim:expect score Steve points 5
tag @a[name=Alex] add red
#sim:expect tag @a[tag=red] red
execute as @a[scores={points=5..}] run give @s diamond 3
#sim:expect success
execute as @a at @s if score @s points matches 5.. run tellraw @s {"rawtext":[{"text":"你的积分："},{"score":{"name":"*","objective":"points"}}]}
#sim:expect output 你的积分：5
summon zombie 3 -60 3 0 0 minecraft:entity_spawned 僵尸王
#sim:expect count @e[type=zombie,name=僵尸王] 1
execute as @e[type=zombie] at @s run setblock ~ ~-1 ~ gold_block
#sim:expect block 3 -61 3 gold_block
fill 0 -60 0 2 -58 2 stone hollow
#sim:expect block 1 -59 1 air
#sim:expect block 0 -60 0 stone
kill @e[type=zombie]
#sim:expect count @e[type=zombie] 0
# 故意的错误
execute @a ~ ~ ~ say 旧语法
give @p dimond_sword
tp @s ~ ~
#sim:as commandblock 5 -60 5
say 来自命令方块 @p
op Steve
#sim:conditional
say 只有上一条成功才会执行
