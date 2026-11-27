# 循环命令方块：每刻 +1，满 20 刻（1 秒）秒数 +1 并归零
scoreboard objectives add t dummy
scoreboard players set #ticks t 0
scoreboard players set #secs t 0
#sim:as commandblock 0 -60 0
#sim:loop 45
scoreboard players add #ticks t 1
execute if score #ticks t matches 20.. run scoreboard players add #secs t 1
execute if score #ticks t matches 20.. run scoreboard players set #ticks t 0
#sim:endloop
#sim:expect score #secs t 2
#sim:expect score #ticks t 5
