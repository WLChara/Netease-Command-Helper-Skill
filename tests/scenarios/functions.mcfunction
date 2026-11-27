function game/start
#sim:expect score Steve timer 0
#sim:tick 2
#sim:expect score Steve timer 1
function game/tick
function game/tick
#sim:expect tag @a done
function game/missing
#sim:expect fail
