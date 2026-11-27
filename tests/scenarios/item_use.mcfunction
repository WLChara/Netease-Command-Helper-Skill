# #sim:select / #sim:use / 按接收者断言输出 / output-new
#sim:player Alex 10 -60 0 creative
replaceitem entity Steve slot.hotbar 8 snowball 1 0 {"minecraft:item_lock":{"mode":"lock_in_slot"},"minecraft:keep_on_death":{}}
replaceitem entity Alex slot.hotbar 8 snowball 1
#sim:expect count @a[hasitem={item=snowball,location=slot.weapon.mainhand}] 0
#sim:select Steve 8
#sim:select Alex 8
#sim:expect count @a[hasitem={item=snowball,location=slot.weapon.mainhand}] 2

# 生存模式扔出后物品消失，创造模式不消耗；两者都生成雪球实体
#sim:use Steve snowball 3
#sim:use Alex snowball 3
#sim:expect count @a[name=Steve,hasitem={item=snowball,location=slot.hotbar,slot=8,quantity=0}] 1
#sim:expect count @a[name=Alex,hasitem={item=snowball,location=slot.hotbar,slot=8,quantity=1}] 1
#sim:expect count @e[type=snowball] 2

# 检测扔出（数量法）：只对 Steve 生效，然后补回
#sim:as commandblock 0 -60 5
execute as @a[hasitem={item=snowball,location=slot.hotbar,slot=8,quantity=0},m=!c] run tellraw @s {"rawtext":[{"text":"菜单：下一项"}]}
#sim:expect output @a[name=Steve] 菜单：下一项
#sim:expect not output @a[name=Alex] 菜单：下一项
replaceitem entity @a[hasitem={item=snowball,location=slot.hotbar,slot=8,quantity=0}] slot.hotbar 8 snowball 1
#sim:expect count @a[hasitem={item=snowball,location=slot.hotbar,slot=8,quantity=1}] 2

# 投掷物 3 刻后落地消失
#sim:tick 3
#sim:expect count @e[type=snowball] 0

# output-new 只看上次检查之后的新输出
#sim:clearoutput
#sim:expect not output-new 菜单：下一项
say 公告
#sim:expect output-new 公告
#sim:expect not output-new 公告
