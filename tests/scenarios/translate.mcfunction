# translate 模板：顺序参数 %%s、位置参数 %%1～%%9、按分数选文本（%%%%s）
# 依据：Bedrock Wiki > Raw Text（Ordering with %%# / Conditional Rawtext With translate）
#sim:player Alex 10 -60 0
#sim:player Bob 20 -60 0
scoreboard objectives add role dummy
scoreboard players set Steve role 1
scoreboard players set Alex role 2
scoreboard players set Bob role 3
tellraw @a {"rawtext":[{"translate":"Hello %%s and %%s","with":["Steve","Alex"]}]}
#sim:expect output Hello Steve and Alex
tellraw @a {"rawtext":[{"translate":"Hello %%2 and %%1","with":["Steve","Alex"]}]}
#sim:expect output Hello Alex and Steve
titleraw @a actionbar {"rawtext":[{"translate":"Role: %%%%s","with":{"rawtext":[{"score":{"name":"*","objective":"role"}},{"text":"Member"},{"text":"Moderator"},{"text":"Admin"}]}}]}
#sim:expect output Role: Member
#sim:expect output Role: Moderator
#sim:expect output Role: Admin
# 嵌套：选中的选项本身是带参数的 translate
scoreboard players set #n role 2
tellraw Steve {"rawtext":[{"translate":"%%%%s","with":{"rawtext":[{"score":{"name":"#n","objective":"role"}},{"text":"空"},{"translate":"共 %%s 人","with":{"rawtext":[{"score":{"name":"Bob","objective":"role"}}]}}]}}]}
#sim:expect output 共 3 人
