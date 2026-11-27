# scores 同一记分项多次：取交集；@n；旧颜色方块按数据值换算（普通模式）
scoreboard objectives add k dummy
#sim:player Alex 5 -60 0
scoreboard players set Steve k 3
scoreboard players set Alex k 8
#sim:expect count @a[scores={k=1..,k=..5}] 1
#sim:expect count @a[scores={k=1..,k=..5},name=Steve] 1
#sim:expect count @a[scores={k=6..,k=..5}] 0
summon zombie 2 -60 0
summon cow 9 -60 0
#sim:expect count @n[type=!player] 1
execute as @n[type=!player] run tag @s add nearest
#sim:expect tag @e[type=zombie] nearest
setblock 0 -60 0 wool 14
#sim:expect block 0 -60 0 red_wool
