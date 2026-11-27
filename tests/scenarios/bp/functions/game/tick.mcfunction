# 每次调用：给有 playing 标签的玩家 +1 计时
scoreboard players add @a[tag=playing] timer 1
execute as @a[tag=playing,scores={timer=3..}] run tag @s add done
