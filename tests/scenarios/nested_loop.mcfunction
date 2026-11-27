scoreboard objectives add n dummy
scoreboard players set #outer n 0
scoreboard players set #inner n 0
#sim:loop 2
scoreboard players add #outer n 1
#sim:loop 3
scoreboard players add #inner n 1
#sim:endloop
#sim:endloop
#sim:expect score #outer n 2
#sim:expect score #inner n 6
