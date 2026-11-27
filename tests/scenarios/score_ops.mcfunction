# 记分板运算语义
scoreboard objectives add a dummy
scoreboard players set #x a -7
scoreboard players set #two a 2
scoreboard players operation #x a /= #two a
#sim:expect score #x a -3
scoreboard players set #x a -7
scoreboard players operation #x a %= #two a
#sim:expect score #x a -1
scoreboard players set #zero a 0
scoreboard players operation #x a /= #zero a
#sim:expect score #x a -1
scoreboard players set #big a 2147483647
scoreboard players operation #big a += #two a
#sim:expect fail
#sim:expect score #big a 2147483647
scoreboard players operation #new a += #two a
#sim:expect score #new a 2
scoreboard players operation #y a = #missing a
#sim:expect score #y a 0
