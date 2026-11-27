scoreboard objectives add coins dummy
scoreboard objectives add vip_timer dummy
scoreboard players add #timer vip_timer 1
execute if score #timer vip_timer matches 100.. run function vip/payout
give @a[scores={coins=10..}] diamond 1
scoreboard players remove @a[scores={coins=10..}] coins 10
