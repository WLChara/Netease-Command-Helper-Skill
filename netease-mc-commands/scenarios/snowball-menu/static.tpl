# 轻量架构示例 static.src 的验证场景（build.py --tpl 展开宏；宏说明见 build.py 开头）
# sm_c：1 回到出生点 / 2 夜视 / 3 商店 » / 4 绿宝石换钻石 / 5 钻石换面包
# 菜单雪球在最左格（slot 0）；模拟器里新玩家默认选中第 0 格，所以默认就是手持菜单雪球
# 断言失败要改指令，不要改断言来迁就

#sim:player Steve 0 -60 30 creative
#sim:player Alex 30 -60 0 survival
#sim:player Bob -40 -60 0 survival
# Bob 的最左格原本放着钻石剑
#sim:as server
replaceitem entity Bob slot.hotbar 0 diamond_sword
@@INIT@@
@@TICKS 2@@

# ===== 0. 初始化：分数补齐、菜单雪球进最左格、显示主菜单 =====
#sim:expect score Steve sm_c 1
#sim:expect score Alex sm_c 1
#sim:expect score Alex sm_ev 0
#sim:expect score Alex sm_look 0
#sim:expect count @a[name=Alex,hasitem={item=snowball,location=slot.hotbar,slot=0}] 1
#sim:expect count @a[name=Steve,hasitem={item=snowball,location=slot.hotbar,slot=0}] 1
#sim:expect item @a[name=Alex] snowball 1
#sim:expect tag @a[name=Alex] sm_hold
#sim:expect output @a[name=Alex] §e> 回到出生点

# ===== 1. 最左格被占用（keep）：Bob 的剑不被覆盖、没有菜单；定时提醒；空出这一格后自动补上 =====
#sim:expect count @a[name=Bob,hasitem={item=diamond_sword,location=slot.hotbar,slot=0}] 1
#sim:expect item @a[name=Bob] snowball 0
#sim:expect not tag @a[name=Bob] sm_hold
#sim:expect not output @a[name=Bob] 雪球菜单
@@TIMER 1@@
#sim:expect output @a[name=Bob] 快捷栏最左边一格被占用
#sim:expect not output @a[name=Alex] 快捷栏最左边一格被占用
#sim:as server
clear Bob diamond_sword
replaceitem entity Bob slot.hotbar 1 diamond_sword
@@TICKS 1@@
#sim:expect count @a[name=Bob,hasitem={item=snowball,location=slot.hotbar,slot=0}] 1
#sim:expect item @a[name=Bob] diamond_sword 1
#sim:expect tag @a[name=Bob] sm_hold
#sim:clearoutput
@@TIMER 1@@
#sim:expect not output-new 快捷栏最左边一格被占用

# ===== 2. 主菜单：扔雪球 = 下一项，1→2→3→1；雪球实体被清除，生存模式扔掉后补回 =====
@@THROW Alex@@
#sim:expect score Alex sm_c 2
#sim:expect count @e[type=snowball] 0
#sim:expect item @a[name=Alex] snowball 1
#sim:expect count @a[name=Alex,hasitem={item=snowball,location=slot.hotbar,slot=0}] 1
#sim:expect output @a[name=Alex] §e> 领取 30 秒夜视
@@THROW Alex@@
#sim:expect score Alex sm_c 3
#sim:expect output @a[name=Alex] §e> 商店 »
@@THROW Alex@@
#sim:expect score Alex sm_c 1

# 附近没有手持者的雪球（如雪傀儡扔的）不算输入、也不被清除
#sim:as server
summon snowball 200 -60 200
@@TICKS 1@@
#sim:expect count @e[type=snowball] 1
#sim:expect score Alex sm_c 1
#sim:as server
kill @e[type=snowball]

# ===== 3. 创造模式扔雪球不消耗，照样算下一项；[2] 抬头领取夜视 =====
@@THROW Steve@@
#sim:expect score Steve sm_c 2
#sim:expect item @a[name=Steve] snowball 1
#sim:expect count @e[type=snowball] 0
@@UP Steve@@
#sim:expect effect @a[name=Steve] night_vision
#sim:expect output @a[name=Steve] 已获得 30 秒夜视
#sim:expect score Steve sm_c 2

# ===== 4. [1] 回到出生点 =====
@@UP Alex@@
#sim:expect pos @a[name=Alex] 0 64 0
#sim:expect output @a[name=Alex] 已回到出生点
#sim:expect score Alex sm_c 1
#sim:player Alex 30 -60 0

# ===== 5. 在下界里：扔雪球照样能切换；选“回到出生点”回到主世界 0 64 0 =====
#sim:as server
execute in nether run tp Bob 5 64 5
#sim:expect count @a[name=Bob,x=-40,y=-60,z=0,r=3] 0
@@THROW Bob@@
#sim:expect score Bob sm_c 2
#sim:expect count @e[type=snowball] 0
@@THROW Bob@@
@@THROW Bob@@
#sim:expect score Bob sm_c 1
@@UP Bob@@
#sim:expect count @a[name=Bob,x=0,y=64,z=0,r=1] 1
#sim:player Bob -40 -60 0

# ===== 6. 商店：进入时不连锁触发第 1 项；兑换；抬头不放只兑换一次；钱不够提示 =====
#sim:as server
give Alex emerald 12
@@THROW Alex@@
@@THROW Alex@@
#sim:expect score Alex sm_c 3
@@UP Alex@@
#sim:expect score Alex sm_c 4
#sim:expect item @a[name=Alex] emerald 12
#sim:expect item @a[name=Alex] diamond 0
#sim:expect output @a[name=Alex] §e> 5 绿宝石 换 1 钻石
# 一直抬着头 5 刻：只兑换一次
@@PITCH Alex -80@@
@@TICKS 5@@
#sim:expect item @a[name=Alex] emerald 7
#sim:expect item @a[name=Alex] diamond 1
#sim:expect output @a[name=Alex] 兑换成功：花费 5 个绿宝石
@@PITCH Alex 0@@
@@TICKS 1@@
#sim:expect score Alex sm_look 0
@@UP Alex@@
#sim:expect item @a[name=Alex] emerald 2
#sim:expect item @a[name=Alex] diamond 2
# 只剩 2 个绿宝石：不扣、不给、提示（只提示给本人）
#sim:clearoutput
@@UP Alex@@
#sim:expect item @a[name=Alex] emerald 2
#sim:expect item @a[name=Alex] diamond 2
#sim:expect not output @a[name=Steve] 绿宝石不够
#sim:expect output-new @a[name=Alex] 绿宝石不够
# 第 2 项：1 钻石换 16 面包；钻石用完后提示
@@THROW Alex@@
#sim:expect score Alex sm_c 5
#sim:expect output @a[name=Alex] §e> 1 钻石 换 16 面包
@@UP Alex@@
#sim:expect item @a[name=Alex] diamond 1
#sim:expect item @a[name=Alex] bread 16
#sim:expect output @a[name=Alex] 兑换成功：花费 1 个钻石
@@UP Alex@@
#sim:expect item @a[name=Alex] diamond 0
#sim:expect item @a[name=Alex] bread 32
#sim:clearoutput
@@UP Alex@@
#sim:expect item @a[name=Alex] bread 32
#sim:expect output-new @a[name=Alex] 钻石不够
# 商店内循环 5→4→5
@@THROW Alex@@
#sim:expect score Alex sm_c 4
@@THROW Alex@@
#sim:expect score Alex sm_c 5

# ===== 7. 低头返回：光标停在“商店 »”；主菜单里低头无事发生 =====
@@DOWN Alex@@
#sim:expect score Alex sm_c 3
@@DOWN Alex@@
#sim:expect score Alex sm_c 3
#sim:expect item @a[name=Alex] emerald 2

# ===== 8. 创造模式 + 绿宝石分成两组（64+2）：照样扣 5 个 =====
#sim:as server
give Steve emerald 66
@@THROW Steve@@
@@UP Steve@@
#sim:expect score Steve sm_c 4
#sim:expect item @a[name=Steve] emerald 66
@@UP Steve@@
#sim:expect item @a[name=Steve] emerald 61
#sim:expect item @a[name=Steve] diamond 1

# ===== 9. 手里没拿菜单雪球：不显示菜单、抬头不触发；抬着头切回菜单雪球也不触发 =====
#sim:select Alex 1
@@TICKS 1@@
#sim:expect not tag @a[name=Alex] sm_hold
#sim:clearoutput
@@PITCH Alex -80@@
@@TICKS 2@@
#sim:expect score Alex sm_look 1
#sim:expect score Alex sm_c 3
#sim:expect not output-new @a[name=Alex] 雪球菜单
#sim:select Alex 0
@@TICKS 2@@
#sim:expect tag @a[name=Alex] sm_hold
#sim:expect score Alex sm_c 3
@@PITCH Alex 0@@
@@TICKS 1@@
@@UP Alex@@
#sim:expect score Alex sm_c 4

# ===== 10. 同一刻既扔雪球又抬头：先算“下一项”，抬头留到下一刻再算“确定” =====
#sim:clearoutput
#sim:use Alex snowball
@@PITCH Alex -80@@
@@TICKS 1@@
#sim:expect score Alex sm_c 5
#sim:expect score Alex sm_look 0
@@TICKS 1@@
#sim:expect score Alex sm_look 1
#sim:expect output-new @a[name=Alex] 钻石不够
@@PITCH Alex 0@@
@@TICKS 1@@

# ===== 11. 普通雪球被没收，菜单雪球补回最左格 =====
#sim:as server
give Alex snowball 3
@@TICKS 1@@
#sim:expect item @a[name=Alex] snowball 1
#sim:expect count @a[name=Alex,hasitem={item=snowball,location=slot.hotbar,slot=0}] 1

# ===== 12. 20 人挤在一起（间隔 2 格）同时操作：同一刻全部处理，不排队 =====
#sim:player P01 100 -60 0 survival
#sim:player P02 102 -60 0 survival
#sim:player P03 104 -60 0 survival
#sim:player P04 106 -60 0 survival
#sim:player P05 108 -60 0 survival
#sim:player P06 110 -60 0 survival
#sim:player P07 112 -60 0 survival
#sim:player P08 114 -60 0 survival
#sim:player P09 116 -60 0 survival
#sim:player P10 118 -60 0 survival
#sim:player P11 120 -60 0 survival
#sim:player P12 122 -60 0 survival
#sim:player P13 124 -60 0 survival
#sim:player P14 126 -60 0 survival
#sim:player P15 128 -60 0 survival
#sim:player P16 130 -60 0 survival
#sim:player P17 132 -60 0 survival
#sim:player P18 134 -60 0 survival
#sim:player P19 136 -60 0 survival
#sim:player P20 138 -60 0 survival
@@TICKS 2@@
#sim:expect count @a[x=119,y=-60,z=0,r=25,tag=sm_hold] 20
#sim:expect count @a[x=119,y=-60,z=0,r=25,scores={sm_c=1}] 20
# 20 人同一刻扔雪球
#sim:use P01 snowball
#sim:use P02 snowball
#sim:use P03 snowball
#sim:use P04 snowball
#sim:use P05 snowball
#sim:use P06 snowball
#sim:use P07 snowball
#sim:use P08 snowball
#sim:use P09 snowball
#sim:use P10 snowball
#sim:use P11 snowball
#sim:use P12 snowball
#sim:use P13 snowball
#sim:use P14 snowball
#sim:use P15 snowball
#sim:use P16 snowball
#sim:use P17 snowball
#sim:use P18 snowball
#sim:use P19 snowball
#sim:use P20 snowball
@@TICKS 1@@
#sim:expect count @a[x=119,y=-60,z=0,r=25,scores={sm_c=2}] 20
#sim:expect count @e[type=snowball] 0
#sim:expect count @a[x=119,y=-60,z=0,r=25,hasitem={item=snowball,location=slot.hotbar,slot=0}] 20
# 20 人同一刻抬头：全部拿到夜视
#sim:as server
execute as @a[x=119,y=-60,z=0,r=25] at @s run tp @s ~ ~ ~ ~ -80
@@TICKS 1@@
#sim:as server
execute as @a[x=119,y=-60,z=0,r=25] at @s run tp @s ~ ~ ~ ~ 0
@@TICKS 1@@
#sim:expect effect @a[x=119,y=-60,z=0,r=25] night_vision
#sim:expect output @a[name=P20] 已获得 30 秒夜视
# 前 10 人有 7 个绿宝石、后 10 人只有 3 个；全部进商店后同一刻兑换
#sim:as server
give @a[x=109,y=-60,z=0,r=10] emerald 7
give @a[x=129,y=-60,z=0,r=10] emerald 3
#sim:use P01 snowball
#sim:use P02 snowball
#sim:use P03 snowball
#sim:use P04 snowball
#sim:use P05 snowball
#sim:use P06 snowball
#sim:use P07 snowball
#sim:use P08 snowball
#sim:use P09 snowball
#sim:use P10 snowball
#sim:use P11 snowball
#sim:use P12 snowball
#sim:use P13 snowball
#sim:use P14 snowball
#sim:use P15 snowball
#sim:use P16 snowball
#sim:use P17 snowball
#sim:use P18 snowball
#sim:use P19 snowball
#sim:use P20 snowball
@@TICKS 1@@
#sim:expect count @a[x=119,y=-60,z=0,r=25,scores={sm_c=3}] 20
#sim:as server
execute as @a[x=119,y=-60,z=0,r=25] at @s run tp @s ~ ~ ~ ~ -80
@@TICKS 1@@
#sim:as server
execute as @a[x=119,y=-60,z=0,r=25] at @s run tp @s ~ ~ ~ ~ 0
@@TICKS 1@@
#sim:expect count @a[x=119,y=-60,z=0,r=25,scores={sm_c=4}] 20
#sim:as server
execute as @a[x=119,y=-60,z=0,r=25] at @s run tp @s ~ ~ ~ ~ -80
@@TICKS 1@@
#sim:as server
execute as @a[x=119,y=-60,z=0,r=25] at @s run tp @s ~ ~ ~ ~ 0
@@TICKS 1@@
#sim:expect count @a[x=109,y=-60,z=0,r=10,hasitem=[{item=diamond,quantity=1},{item=emerald,quantity=2}]] 10
#sim:expect count @a[x=129,y=-60,z=0,r=10,hasitem=[{item=diamond,quantity=0},{item=emerald,quantity=3}]] 10
#sim:expect output @a[name=P01] 兑换成功：花费 5 个绿宝石
#sim:expect not output @a[name=P01] 绿宝石不够
#sim:expect output @a[name=P20] 绿宝石不够
#sim:expect not output @a[name=P20] 兑换成功
#sim:expect count @a[tag=sm_ok] 0

# ===== 13. 收尾：所有人都有菜单雪球时，定时提醒不打扰任何人 =====
#sim:clearoutput
@@TIMER 1@@
#sim:expect not output-new 快捷栏最左边一格被占用
