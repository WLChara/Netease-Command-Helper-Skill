# 吸收自 minecraft-bedrock-commands 的配方（见 selectors.md、netease-notes.md）
scoreboard objectives add m dummy
scoreboard players set #period m 7

# 负数安全取模：结果落在 0..N-1
scoreboard players set #a m -9
scoreboard players operation #a m %= #period m
#sim:expect score #a m -2
execute if score #a m matches ..-1 run scoreboard players operation #a m += #period m
#sim:expect score #a m 5
scoreboard players set #b m 9
scoreboard players operation #b m %= #period m
execute if score #b m matches ..-1 run scoreboard players operation #b m += #period m
#sim:expect score #b m 2

# 先筛选再取最近：最近的是创造模式玩家时，也要选到最近的“合格”玩家
#sim:player Steve 50 -60 0
#sim:player Near 1 -60 0 creative
#sim:player Mid 3 -60 0 survival
#sim:player Far 6 -60 0 survival
#sim:as commandblock 0 -60 0
tag @a remove cand
execute as @a[r=10,m=!creative] unless entity @s[m=spectator] run tag @s add cand
tag @p[r=10,tag=cand] add picked
#sim:expect tag @a[name=Mid] picked
#sim:expect count @a[tag=picked] 1

# 同一选择器里 m= 只能写一次（取反也不行）
testfor @a[m=!creative,m=!spectator]
#sim:expect fail
