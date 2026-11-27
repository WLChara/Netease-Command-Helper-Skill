# 雪球菜单模板的验证场景（build.py --tpl 展开宏；宏说明见 build.py 开头）
# 玩家用 #sim:select 选中快捷栏第 9 格（slot 8）手持菜单雪球；@@THROW@@ 用 #sim:use 扔出主手的雪球
# 菜单编号：0 主菜单 / 1 玩家互传 / 2 发起请求 / 3 收到的请求 / 4 传送点
# 静态菜单光标全局编号：主菜单 1～3，玩家互传 4～7；sm_tp 1=开启 2=关闭
# 改了菜单结构后，同步修改这里的光标值和断言；断言失败要改指令，不要改断言来迁就

#sim:player Steve 0 -60 30 creative
#sim:player Alex 30 -60 0 survival
#sim:player Bob -40 -60 0 survival
#sim:select Steve 8
#sim:select Alex 8
#sim:select Bob 8
@@INIT@@
@@TICKS 4@@
#sim:expect score Steve sm_id 1
#sim:expect score Alex sm_id 2
#sim:expect score Bob sm_id 3
#sim:expect score #next sm_id 4
#sim:expect item @a[name=Alex] snowball 1
#sim:expect tag @a sm_hold
#sim:expect count @a[hasitem={item=snowball,location=slot.weapon.mainhand}] 3
#sim:expect output §e> 切换为生存模式

# ===== 1. 主菜单：扔雪球 = 下一项，3 项循环；雪球被清除并补回 =====
@@THROW Alex@@
#sim:expect score Alex sm_c 2
#sim:expect count @e[type=snowball] 0
#sim:expect item @a[name=Alex] snowball 1
@@THROW Alex@@
@@THROW Alex@@
#sim:expect score Alex sm_c 1

# 无人附近的雪球（例如雪傀儡）不算输入、也不被清除
#sim:as server
summon snowball 200 -60 200
@@TICKS 1@@
#sim:expect count @e[type=snowball] 1
#sim:expect score Alex sm_ev 0
#sim:as server
kill @e[type=snowball]

# ===== 2. 创造模式的 Steve：扔雪球不消耗物品，照样算“下一项”；抬头 = 确定 → 切换为生存 =====
@@THROW Steve@@
#sim:expect score Steve sm_c 2
#sim:expect item @a[name=Steve] snowball 1
#sim:expect count @e[type=snowball] 0
@@THROW Steve@@
@@THROW Steve@@
#sim:expect score Steve sm_c 1
@@UP Steve@@
#sim:expect gamemode @a[name=Steve] survival
#sim:expect score Steve sm_m 0

# 迟滞：一直抬头 5 刻只触发一次确定
@@THROW Alex@@
@@PITCH Alex -80@@
@@TICKS 5@@
#sim:expect score Alex sm_m 1
#sim:expect score Alex sm_c 4
@@PITCH Alex 0@@
@@TICKS 1@@
#sim:expect score Alex sm_look 0

# 玩家互传子菜单 4 项循环
@@THROW Alex@@
@@THROW Alex@@
@@THROW Alex@@
#sim:expect score Alex sm_c 7
#sim:expect output §e> 关闭玩家互传
#sim:expect output 玩家互传§7（当前：§a开启§7）
@@THROW Alex@@
#sim:expect score Alex sm_c 4

# ===== 3. Alex：玩家互传 > 发起传送请求 > 选 Bob > 发送 =====
@@UP Alex@@
#sim:expect score Alex sm_m 2
#sim:expect score Alex sm_c 1
#sim:expect output §e> Steve
@@THROW Alex@@
#sim:expect score Alex sm_c 3
@@UP Alex@@
#sim:expect score Alex sm_req 3
#sim:expect score Alex sm_rt 60
#sim:expect output 请求传送到你身边

# ===== 4. Bob：玩家互传 > 收到的请求 > 同意 Alex =====
@@THROW Bob@@
@@UP Bob@@
@@THROW Bob@@
@@UP Bob@@
#sim:expect score Bob sm_m 3
#sim:expect score Bob sm_c 2
#sim:expect output 剩 60 秒
@@UP Bob@@
#sim:expect pos @a[name=Alex] -40 -60 0
#sim:expect score Alex sm_req 0
#sim:expect score Bob sm_c 0
#sim:expect output 同意了你的传送请求
#sim:expect output （没有待处理的请求）
#sim:player Alex 30 -60 0

# ===== 5. 接受方持有多条请求：Alex、Steve 都请求 Bob，Bob 选 Steve 同意 =====
@@UP Alex@@
#sim:expect score Alex sm_req 3
@@THROW Steve@@
@@UP Steve@@
@@UP Steve@@
#sim:expect score Steve sm_m 2
#sim:expect score Steve sm_c 2
@@THROW Steve@@
#sim:expect score Steve sm_c 3
@@UP Steve@@
#sim:expect score Steve sm_req 3
# Bob 退出再进入收件箱：从最小 ID（Steve=1）开始
@@DOWN Bob@@
#sim:expect score Bob sm_m 1
#sim:expect score Bob sm_c 5
@@UP Bob@@
#sim:expect score Bob sm_c 1
@@THROW Bob@@
#sim:expect score Bob sm_c 2
@@THROW Bob@@
#sim:expect score Bob sm_c 1
@@UP Bob@@
#sim:expect pos @a[name=Steve] -40 -60 0
#sim:expect score Steve sm_req 0
#sim:expect score Alex sm_req 3
#sim:expect score Bob sm_c 2
#sim:player Steve 0 -60 30

# ===== 6. 新请求覆盖旧请求：Alex 改为请求 Steve，Bob 的收件箱随之清空 =====
@@THROW Alex@@
#sim:expect score Alex sm_c 1
@@UP Alex@@
#sim:expect score Alex sm_req 1
@@TICKS 4@@
#sim:expect score Bob sm_c 0

# ===== 7. Bob 关闭互传 → Alex 的请求被拒；再开启 → Alex 请求成功 =====
@@DOWN Bob@@
#sim:expect score Bob sm_m 1
#sim:expect score Bob sm_c 5
@@THROW Bob@@
@@THROW Bob@@
#sim:expect score Bob sm_c 7
@@UP Bob@@
#sim:expect score Bob sm_tp 2
#sim:expect output 玩家互传§7（当前：§c关闭§7）
#sim:expect output 已关闭玩家互传
@@THROW Alex@@
#sim:expect score Alex sm_c 3
@@UP Alex@@
#sim:expect score Alex sm_req 1
#sim:expect output 对方已关闭玩家互传
@@THROW Bob@@
@@THROW Bob@@
@@THROW Bob@@
#sim:expect score Bob sm_c 6
@@UP Bob@@
#sim:expect score Bob sm_tp 1
#sim:expect output 已开启玩家互传
@@UP Alex@@
#sim:expect score Alex sm_req 3
#sim:expect score Alex sm_rt 60

# ===== 8. 传送点：实体标记 + 全局数量 #count =====
#sim:as server
summon armor_stand 主城 100 -60 100
summon armor_stand 矿场 -100 -60 -100
summon armor_stand 隐藏点 50 -60 50
scoreboard players set @e[type=armor_stand,name=主城] sm_wp 1
scoreboard players set @e[type=armor_stand,name=矿场] sm_wp 2
scoreboard players set @e[type=armor_stand,name=隐藏点] sm_wp 3
scoreboard players set #count sm_wp 2
@@DOWN Steve@@
#sim:expect score Steve sm_m 1
#sim:expect score Steve sm_c 4
@@DOWN Steve@@
#sim:expect score Steve sm_m 0
#sim:expect score Steve sm_c 2
@@THROW Steve@@
@@UP Steve@@
#sim:expect score Steve sm_m 4
#sim:expect score Steve sm_c 1
#sim:expect output §e> 主城
@@THROW Steve@@
#sim:expect score Steve sm_c 2
@@THROW Steve@@
#sim:expect score Steve sm_c 1
@@THROW Steve@@
@@UP Steve@@
#sim:expect pos @a[name=Steve] -100 -60 -100
#sim:expect output 已传送到
#sim:as server
scoreboard players set #count sm_wp 3
@@THROW Steve@@
#sim:expect score Steve sm_c 3
#sim:expect output §e> 隐藏点
@@DOWN Steve@@
#sim:expect score Steve sm_m 0
#sim:expect score Steve sm_c 3

# ===== 9. 请求 60 秒过期 =====
@@TIMER 59@@
#sim:expect score Alex sm_req 3
@@TIMER 1@@
#sim:expect score Alex sm_req 0
#sim:expect output 你的传送请求已过期

# ===== 10. 两人同一刻扔雪球：ID 小的先处理，另一人下一刻处理 =====
#sim:use Alex snowball
#sim:use Bob snowball
@@TICKS 1@@
#sim:expect score Alex sm_c 1
#sim:expect score Bob sm_ev 1
#sim:expect score Bob sm_c 6
@@TICKS 1@@
#sim:expect score Bob sm_ev 0
#sim:expect score Bob sm_c 7
#sim:expect count @e[type=snowball] 0

# ===== 11. 手里没拿菜单雪球：不显示菜单、抬头不触发；抬着头切回菜单雪球也不触发 =====
#sim:select Alex 0
@@TICKS 1@@
#sim:expect not tag @a[name=Alex] sm_hold
#sim:clearoutput
@@PITCH Alex -80@@
@@TICKS 2@@
#sim:expect score Alex sm_ev 0
#sim:expect score Alex sm_look 1
#sim:expect score Alex sm_req 0
#sim:expect not output-new @a[name=Alex] 雪球菜单
#sim:select Alex 8
@@TICKS 2@@
#sim:expect tag @a[name=Alex] sm_hold
#sim:expect score Alex sm_m 2
#sim:expect score Alex sm_req 0
@@PITCH Alex 0@@
@@TICKS 1@@
#sim:expect score Alex sm_look 0
# 回到平视后再抬头才算确定：向光标上的 Steve 发送请求
@@UP Alex@@
#sim:expect score Alex sm_req 1

# ===== 12. 普通雪球会被没收，菜单雪球补回最右格 =====
#sim:as server
give Alex snowball 3
@@TICKS 1@@
#sim:expect item @a[name=Alex] snowball 1
#sim:expect count @a[name=Alex,hasitem={item=snowball,location=slot.hotbar,slot=8}] 1

# 删除黑名单后不再产生任何存储实体：盔甲架只有 3 个传送点
#sim:expect count @e[type=armor_stand] 3

# ===== 13. 新玩家最右格被占用（keep）：不覆盖他的剑、没有菜单；定时提醒只发给他；空出这一格后自动放入 =====
#sim:player Dave 60 -60 0 survival
#sim:as server
replaceitem entity Dave slot.hotbar 8 iron_sword
#sim:select Dave 8
@@TICKS 2@@
#sim:expect score Dave sm_id 4
#sim:expect item @a[name=Dave] iron_sword 1
#sim:expect item @a[name=Dave] snowball 0
#sim:expect not tag @a[name=Dave] sm_hold
#sim:clearoutput
@@TIMER 1@@
#sim:expect output-new @a[name=Dave] 最右边一格被占用
#sim:expect not output @a[name=Alex] 最右边一格被占用
#sim:as server
clear Dave iron_sword
@@TICKS 1@@
#sim:expect item @a[name=Dave] snowball 1
#sim:expect tag @a[name=Dave] sm_hold
#sim:clearoutput
@@TIMER 1@@
#sim:expect not output-new 最右边一格被占用
