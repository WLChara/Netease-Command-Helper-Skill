# 指令语法速查（网易版 1.21.120）

> 本文件根据 `data/commands.json` 自动生成。
> 只列出当前指令版本（44）下可用的写法；`<必填>` `[可选]`，`a|b` 为关键字枚举。
> 带“命令方块：否”的指令不能放进命令方块；权限 > 1 的指令在命令方块/函数中也不可用。
> 查任何枚举的完整取值：`sim.py enum <枚举名>`；查单条指令：`sim.py syntax <指令> -v`。

## 消息与界面

### /say

在聊天框中向其他玩家发送信息。（权限：OP/命令方块；命令方块：是）

```
/say <message: message>
```

### /tell

向一名或多名玩家发送私密消息。（别名 /w、/msg；权限：任何人；命令方块：是）

```
/tell <target: target> <message: message>
```

### /me

显示一条关于您自己的消息。（权限：任何人；命令方块：是）

```
/me <message: message>
```

### /tellraw

向其他玩家发送 JSON 消息。（权限：OP/命令方块；命令方块：是）

```
/tellraw <target: target> <raw json message: json>
```

### /title

控制屏幕标题。（权限：OP/命令方块；命令方块：是）

```
/title <player: target> clear
/title <player: target> reset
/title <player: target> <titleLocation: TitleSet> <titleText: message>
/title <player: target> times <fadeIn: int> <stay: int> <fadeOut: int>
```

### /titleraw

使用 JSON 消息控制屏幕标题。（权限：OP/命令方块；命令方块：是）

```
/titleraw <player: target> clear
/titleraw <player: target> reset
/titleraw <player: target> <titleLocation: TitleRawSet> <raw json titleText: json>
/titleraw <player: target> times <fadeIn: int> <stay: int> <fadeOut: int>
```

### /hud

更改 HUD 元素的可见性。（权限：OP/命令方块；命令方块：是）

```
/hud <target: target> <visible: HudVisibility> [hud_element: HudElement]
```

### /camera

发出摄像机指令（权限：OP/命令方块；命令方块：是）

```
/camera <players: target> set <preset: CameraPresets> ease <easeTime: float> <easeType: Easing> pos <position: x y z> rot <xRot: value> <yRot: value>
/camera <players: target> set <preset: CameraPresets> ease <easeTime: float> <easeType: Easing> pos <position: x y z> facing <lookAtEntity: target>
/camera <players: target> set <preset: CameraPresets> ease <easeTime: float> <easeType: Easing> pos <position: x y z> facing <lookAtPosition: x y z>
/camera <players: target> set <preset: CameraPresets> ease <easeTime: float> <easeType: Easing> pos <position: x y z>
/camera <players: target> set <preset: CameraPresets> ease <easeTime: float> <easeType: Easing> rot <xRot: value> <yRot: value>
/camera <players: target> set <preset: CameraPresets> ease <easeTime: float> <easeType: Easing> facing <lookAtEntity: target>
/camera <players: target> set <preset: CameraPresets> ease <easeTime: float> <easeType: Easing> facing <lookAtPosition: x y z>
/camera <players: target> set <preset: CameraPresets> ease <easeTime: float> <easeType: Easing> [default]
/camera <players: target> set <preset: CameraPresets> pos <position: x y z> rot <xRot: value> <yRot: value>
/camera <players: target> set <preset: CameraPresets> pos <position: x y z> facing <lookAtEntity: target>
/camera <players: target> set <preset: CameraPresets> pos <position: x y z> facing <lookAtPosition: x y z>
/camera <players: target> attach_to_entity <entity: target>
/camera <players: target> detach_from_entity
/camera <players: target> target_entity <entity: target>
/camera <players: target> target_entity <entity: target> target_center_offset <xTargetCenterOffset: float> <yTargetCenterOffset: float> <zTargetCenterOffset: float>
/camera <players: target> remove_target
/camera <players: target> set <preset: CameraPresets> view_offset <xViewOffset: float> <yViewOffset: float>
/camera <players: target> set <preset: CameraPresets> entity_offset <xEntityOffset: float> <yEntityOffset: float> <zEntityOffset: float>
/camera <players: target> set <preset: CameraPresets> rot <xRot: value> <yRot: value> view_offset <xViewOffset: float> <yViewOffset: float>
/camera <players: target> set <preset: CameraPresets> rot <xRot: value> <yRot: value> entity_offset <xEntityOffset: float> <yEntityOffset: float> <zEntityOffset: float>
/camera <players: target> set <preset: CameraPresets> view_offset <xViewOffset: float> <yViewOffset: float> entity_offset <xEntityOffset: float> <yEntityOffset: float> <zEntityOffset: float>
/camera <players: target> set <preset: CameraPresets> rot <xRot: value> <yRot: value> view_offset <xViewOffset: float> <yViewOffset: float> entity_offset <xEntityOffset: float> <yEntityOffset: float> <zEntityOffset: float>
/camera <players: target> set <preset: CameraPresets> ease <easeTime: float> <easeType: Easing> view_offset <xViewOffset: float> <yViewOffset: float>
/camera <players: target> set <preset: CameraPresets> ease <easeTime: float> <easeType: Easing> entity_offset <xEntityOffset: float> <yEntityOffset: float> <zEntityOffset: float>
/camera <players: target> set <preset: CameraPresets> ease <easeTime: float> <easeType: Easing> rot <xRot: value> <yRot: value> view_offset <xViewOffset: float> <yViewOffset: float>
/camera <players: target> set <preset: CameraPresets> ease <easeTime: float> <easeType: Easing> rot <xRot: value> <yRot: value> entity_offset <xEntityOffset: float> <yEntityOffset: float> <zEntityOffset: float>
/camera <players: target> set <preset: CameraPresets> ease <easeTime: float> <easeType: Easing> view_offset <xViewOffset: float> <yViewOffset: float> entity_offset <xEntityOffset: float> <yEntityOffset: float> <zEntityOffset: float>
/camera <players: target> set <preset: CameraPresets> ease <easeTime: float> <easeType: Easing> rot <xRot: value> <yRot: value> view_offset <xViewOffset: float> <yViewOffset: float> entity_offset <xEntityOffset: float> <yEntityOffset: float> <zEntityOffset: float>
/camera <players: target> set <preset: CameraPresets> pos <position: x y z>
/camera <players: target> set <preset: CameraPresets> rot <xRot: value> <yRot: value>
/camera <players: target> set <preset: CameraPresets> facing <lookAtEntity: target>
/camera <players: target> set <preset: CameraPresets> facing <lookAtPosition: x y z>
/camera <players: target> set <preset: CameraPresets> [default]
/camera <players: target> clear
/camera <players: target> fade time <fadeInSeconds: float> <holdSeconds: float> <fadeOutSeconds: float> color <red: int> <green: int> <blue: int>
/camera <players: target> fade time <fadeInSeconds: float> <holdSeconds: float> <fadeOutSeconds: float>
/camera <players: target> fade color <red: int> <green: int> <blue: int>
/camera <players: target> fade
/camera <players: target> fov_set <fov_value: float> [fovEaseTime: float] [fovEaseType: Easing]
/camera <players: target> fov_clear [fovEaseTime: float] [fovEaseType: Easing]
```

### /camerashake

以指定的强度和持续时间对玩家摄像机应用摇晃效果。（权限：OP/命令方块；命令方块：是）

```
/camerashake add <player: target> [intensity: float] [seconds: float] [shakeType: CameraShakeType]
/camerashake stop [player: target]
```

### /fog

添加或移除迷雾设置文件（权限：OP/命令方块；命令方块：是）

```
/fog <victim: target> push <fogId: string> <userProvidedId: string>
/fog <victim: target> <mode: delete> <userProvidedId: string>
```

### /dialogue

为用户开启非用户角色对话。（权限：OP/命令方块；命令方块：是）

```
/dialogue open <npc: target> <player: target> [sceneName: string]
/dialogue change <npc: target> <sceneName: string> [players: target]
```

### /playsound

播放声音。（权限：OP/命令方块；命令方块：是）

```
/playsound <sound: string> [player: target] [position: x y z] [volume: float] [pitch: float] [minimumVolume: float]
```

### /stopsound

停止播放声音。（权限：OP/命令方块；命令方块：是）

```
/stopsound <player: target> [sound: string]
```

### /music

允许您控制正在播放的音乐曲目。（权限：OP/命令方块；命令方块：是）

```
/music queue <trackName: string> [volume: float] [fadeSeconds: float] [repeatMode: MusicRepeatMode]
/music play <trackName: string> [volume: float] [fadeSeconds: float] [repeatMode: MusicRepeatMode]
/music stop [fadeSeconds: float]
/music volume <volume: float>
```

### /particle

制作一个粒子发射器（权限：OP/命令方块；命令方块：是）

```
/particle <effect: string> [position: x y z]
```

### /playanimation

使一个或多个实体播放一次性动画。假设所有变量都设置正确。（权限：OP/命令方块；命令方块：是）

```
/playanimation <entity: target> <animation: string> [next_state: string] [blend_out_time: float] [stop_expression: string] [controller: string]
```

### /aimassist

启用瞄准辅助（权限：OP/命令方块；命令方块：是）

```
/aimassist <players: target> set [x angle: float] [y angle: float] [max distance: float] [target mode: AimAssistTargetMode] [preset id: string]
/aimassist <players: target> clear
```

### /controlscheme

设置或清除控制方案。（权限：OP/命令方块；命令方块：是）

```
/controlscheme <players: target> set <control scheme: controlscheme>
/controlscheme <players: target> clear
```

### /inputpermission

设置玩家的输入是否会影响其角色。（权限：OP/命令方块；命令方块：是）

```
/inputpermission set <targets: target> <permission: permission> <state: state>
/inputpermission query <targets: target> <permission: permission> [state: state]
```

## 实体与玩家

### /give

将物品给予一名玩家。（权限：OP/命令方块；命令方块：是）

```
/give <player: target> <itemName: Item> [amount: int] [data: int] [components: json]
```

### /clear

清除玩家物品栏中的物品。（权限：OP/命令方块；命令方块：是）

```
/clear [player: target] [itemName: Item] [data: int] [maxCount: int]
```

### /effect

添加或删除状态效果。（权限：OP/命令方块；命令方块：是）

```
/effect <player: target> clear [effect: Effect]
/effect <player: target> <effect: Effect> [seconds: int] [amplifier: int] [hideParticles: Boolean]
/effect <player: target> <effect: Effect> infinite [amplifier: int] [hideParticles: Boolean]
```

### /enchant

对玩家选定的物品增加一项附魔（权限：OP/命令方块；命令方块：是）

```
/enchant <player: target> <enchantmentName: Enchant> [level: int]
/enchant <player: target> <enchantmentId: int> [level: int]
```

### /kill

击杀实体（玩家、生物等）。（权限：OP/命令方块；命令方块：是）

```
/kill [target: target]
```

### /summon

召唤一个实体。（权限：OP/命令方块；命令方块：是）

```
/summon <entityType: EntityType> [spawnPos: x y z] [yRot: value] [xRot: value] [spawnEvent: EntityEvents] [nameTag: string]
/summon <entityType: EntityType> <nameTag: string> [spawnPos: x y z]
/summon <entityType: EntityType> [spawnPos: x y z] <facing: TeleportFacing> <lookAtPosition: x y z> [spawnEvent: EntityEvents] [nameTag: string]
/summon <entityType: EntityType> [spawnPos: x y z] <facing: TeleportFacing> <lookAtEntity: target> [spawnEvent: EntityEvents] [nameTag: string]
```

### /teleport

传送实体（玩家、生物等）。（别名 /tp；权限：OP/命令方块；命令方块：是）

```
/teleport <destination: x y z> [checkForBlocks: Boolean]
/teleport <destination: x y z> [yRot: value] [xRot: value] [checkForBlocks: Boolean]
/teleport <destination: x y z> <facing: TeleportFacing> <lookAtPosition: x y z> [checkForBlocks: Boolean]
/teleport <destination: x y z> <facing: TeleportFacing> <lookAtEntity: target> [checkForBlocks: Boolean]
/teleport <victim: target> <destination: x y z> [yRot: value] [xRot: value] [checkForBlocks: Boolean]
/teleport <victim: target> <destination: x y z> [checkForBlocks: Boolean]
/teleport <victim: target> <destination: x y z> <facing: TeleportFacing> <lookAtPosition: x y z> [checkForBlocks: Boolean]
/teleport <victim: target> <destination: x y z> <facing: TeleportFacing> <lookAtEntity: target> [checkForBlocks: Boolean]
/teleport <destination: target>
/teleport <victim: target> <destination: target> [checkForBlocks: Boolean]
```

### /tag

管理存储在实体中的标签。（权限：OP/命令方块；命令方块：是）

```
/tag <entity: target|*> <action: TagChangeAction> <name: TagValues>
/tag <entity: target|*> list
```

### /damage

对指定实体实施伤害。（权限：OP/命令方块；命令方块：是）

```
/damage <target: target> <amount: int> [cause: DamageCause]
/damage <target: target> <amount: int> <cause: DamageCause> entity <damager: target>
```

### /ride

使实体骑乘其他实体，使实体停止骑乘，使坐骑驱赶骑手，或召唤坐骑或骑手。（权限：OP/命令方块；命令方块：是）

```
/ride <riders: target> start_riding <ride: target> [teleportRules: TeleportRules] [howToFill: FillType]
/ride <riders: target> stop_riding
/ride <rides: target> evict_riders
/ride <rides: target> summon_rider <entityType: EntityType> [spawnEvent: string] [nameTag: string]
/ride <riders: target> summon_ride <entityType: EntityType> [rideRules: RideRules] [spawnEvent: string] [nameTag: string]
```

### /event

触发指定对象的事件（权限：OP/命令方块；命令方块：是）

```
/event entity <target: target> <eventName: EntityEvents>
```

### /replaceitem

替换物品栏中的物品。（权限：OP/命令方块；命令方块：是）

```
/replaceitem block <position: x y z> <slotType: BlockEquipmentSlot> <slotId: int> <itemName: Item> [amount: int] [data: int] [components: json]
/replaceitem entity <target: target> <slotType: EntityEquipmentSlot> <slotId: int> <itemName: Item> [amount: int] [data: int] [components: json]
/replaceitem block <position: x y z> <slotType: BlockEquipmentSlot> <slotId: int> <oldItemHandling: ReplaceMode> <itemName: Item> [amount: int] [data: int] [components: json]
/replaceitem entity <target: target> <slotType: EntityEquipmentSlot> <slotId: int> <oldItemHandling: ReplaceMode> <itemName: Item> [amount: int] [data: int] [components: json]
```

### /xp

添加或删除玩家经验值。（权限：OP/命令方块；命令方块：是）

```
/xp <amount: int> [player: target]
/xp <amount: intl> [player: target]
```

### /gamemode

设置一名玩家的游戏模式。（权限：OP/命令方块；命令方块：是）

```
/gamemode <gameMode: GameMode> [player: target]
/gamemode <gameMode: int> [player: target]
```

### /spawnpoint

设置玩家的生成点。（权限：OP/命令方块；命令方块：是）

```
/spawnpoint [player: target] [spawnPos: x y z]
```

### /clearspawnpoint

移除玩家的生成点。（权限：OP/命令方块；命令方块：是）

```
/clearspawnpoint [player: target]
```

### /spreadplayers

将实体传送到随机位置。（权限：OP/命令方块；命令方块：是）

```
/spreadplayers <x: value> <z: value> <spreadDistance: float> <maxRange: float> <victim: target> [maxHeight: value]
```

### /loot

将特定的战利品表放入指定的物品栏或世界中。（权限：OP/命令方块；命令方块：是）

```
/loot spawn <position: x y z> loot <loot_table: string> [<tool>|mainhand|offhand: Tool]
/loot spawn <position: x y z> kill <entity: target> [<tool>|mainhand|offhand: Tool]
/loot spawn <position: x y z> mine <TargetBlockPosition: x y z> [<tool>|mainhand|offhand: Tool]
/loot give <players: target> loot <loot_table: string> [<tool>|mainhand|offhand: Tool]
/loot give <players: target> kill <entity: target> [<tool>|mainhand|offhand: Tool]
/loot give <players: target> mine <TargetBlockPosition: x y z> [<tool>|mainhand|offhand: Tool]
/loot insert <position: x y z> loot <loot_table: string> [<tool>|mainhand|offhand: Tool]
/loot insert <position: x y z> kill <entity: target> [<tool>|mainhand|offhand: Tool]
/loot insert <position: x y z> mine <TargetBlockPosition: x y z> [<tool>|mainhand|offhand: Tool]
/loot replace entity <entity: target> <slotType: EntityEquipmentSlot> <slotId: int> <count: int> loot <loot_table: string> [<tool>|mainhand|offhand: Tool]
/loot replace entity <entity: target> <slotType: EntityEquipmentSlot> <slotId: int> loot <loot_table: string> [<tool>|mainhand|offhand: Tool]
/loot replace entity <entity: target> <slotType: EntityEquipmentSlot> <slotId: int> <count: int> kill <entity: target> [<tool>|mainhand|offhand: Tool]
/loot replace entity <entity: target> <slotType: EntityEquipmentSlot> <slotId: int> kill <entity: target> [<tool>|mainhand|offhand: Tool]
/loot replace entity <entity: target> <slotType: EntityEquipmentSlot> <slotId: int> <count: int> mine <TargetBlockPosition: x y z> [<tool>|mainhand|offhand: Tool]
/loot replace entity <entity: target> <slotType: EntityEquipmentSlot> <slotId: int> mine <TargetBlockPosition: x y z> [<tool>|mainhand|offhand: Tool]
/loot replace block <position: x y z> <slotType: BlockEquipmentSlot> <slotId: int> <count: int> loot <loot_table: string> [<tool>|mainhand|offhand: Tool]
/loot replace block <position: x y z> <slotType: BlockEquipmentSlot> <slotId: int> loot <loot_table: string> [<tool>|mainhand|offhand: Tool]
/loot replace block <position: x y z> <slotType: BlockEquipmentSlot> <slotId: int> <count: int> kill <entity: target> [<tool>|mainhand|offhand: Tool]
/loot replace block <position: x y z> <slotType: BlockEquipmentSlot> <slotId: int> kill <entity: target> [<tool>|mainhand|offhand: Tool]
/loot replace block <position: x y z> <slotType: BlockEquipmentSlot> <slotId: int> <count: int> mine <TargetBlockPosition: x y z> [<tool>|mainhand|offhand: Tool]
/loot replace block <position: x y z> <slotType: BlockEquipmentSlot> <slotId: int> mine <TargetBlockPosition: x y z> [<tool>|mainhand|offhand: Tool]
```

## 记分板与逻辑

### /scoreboard

跟踪和显示各种目标的得分。（权限：OP/命令方块；命令方块：是）

```
/scoreboard objectives add <objective: ScoreboardObjectives> dummy [displayName: string]
/scoreboard objectives remove <objective: ScoreboardObjectives>
/scoreboard objectives list
/scoreboard objectives setdisplay <displaySlot: ScoreboardDisplaySlotSortable> [objective: ScoreboardObjectives] [sortOrder: ScoreboardSortOrder]
/scoreboard objectives setdisplay belowname [objective: ScoreboardObjectives]
/scoreboard players list [playername: target|*]
/scoreboard players reset <player: target|*> [objective: ScoreboardObjectives]
/scoreboard players test <player: target|*> <objective: ScoreboardObjectives> <min: int|*> [max: int|*]
/scoreboard players random <player: target|*> <objective: ScoreboardObjectives> <min: int> <max: int>
/scoreboard players <action: ScoreboardPlayersNumAction> <player: target|*> <objective: ScoreboardObjectives> <count: int>
/scoreboard players operation <targetName: target|*> <targetObjective: ScoreboardObjectives> <operation: Operator> <selector: target|*> <objective: ScoreboardObjectives>
```

### /execute

代表一个或多个实体执行命令（权限：OP/命令方块；命令方块：是）

```
/execute as <origin: target> <chainedCommand: execute 子命令…>
/execute at <origin: target> <chainedCommand: execute 子命令…>
/execute in <dimension: Dimension> <chainedCommand: execute 子命令…>
/execute positioned <position: x y z> <chainedCommand: execute 子命令…>
/execute positioned as <origin: target> <chainedCommand: execute 子命令…>
/execute rotated <yaw: value> <pitch: value> <chainedCommand: execute 子命令…>
/execute rotated as <origin: target> <chainedCommand: execute 子命令…>
/execute facing <position: x y z> <chainedCommand: execute 子命令…>
/execute facing entity <origin: target> <anchor: ActorLocation> <chainedCommand: execute 子命令…>
/execute align <axes: string> <chainedCommand: execute 子命令…>
/execute anchored <anchored: ActorLocation> <chainedCommand: execute 子命令…>
/execute if|unless block <position: x y z> <block: Block> [chainedCommand: execute 子命令…]
/execute if|unless block <position: x y z> <block: Block> <blockStates: 方块状态> [chainedCommand: execute 子命令…]
/execute if|unless block <position: x y z> <block: Block> <data: int> [chainedCommand: execute 子命令…]
/execute if|unless blocks <begin: x y z> <end: x y z> <destination: x y z> <scan mode: BlocksScanMode> [chainedCommand: execute 子命令…]
/execute if|unless entity <target: target> [chainedCommand: execute 子命令…]
/execute if|unless score <target: target> <objective: ScoreboardObjectives> <operation: CompareOperator> <source: target> <objective: ScoreboardObjectives> [chainedCommand: execute 子命令…]
/execute if|unless score <target: target> <objective: ScoreboardObjectives> matches <range: 范围> [chainedCommand: execute 子命令…]
/execute run <command: 指令>
```

### /testfor

计数与指定条件相匹配的实体（玩家、生物、物品等）。（权限：OP/命令方块；命令方块：是）

```
/testfor <victim: target>
```

### /testforblock

测试某个方块是否位于特定位置。（权限：OP/命令方块；命令方块：是）

```
/testforblock <position: x y z> <tileName: Block> [dataValue: int]
/testforblock <position: x y z> <tileName: Block> [blockStates: 方块状态]
```

### /testforblocks

测试两个地区的方块是否匹配。（权限：OP/命令方块；命令方块：是）

```
/testforblocks <begin: x y z> <end: x y z> <destination: x y z> [mode: TestForBlocksMode]
```

### /function

运行在相应的功能文件中找到的命令。（权限：OP/命令方块；命令方块：是）

```
/function <name: filepath>
```

### /schedule

当加载一个区域，或在一定时间后，安排一个执行的动作。（权限：OP/命令方块；命令方块：是）

```
/schedule delay add <function: filepath> <time: int> [DelayMode: DelayMode]
/schedule delay add <function: filepath> <time: intt> [DelayMode: DelayMode]
/schedule delay add <function: filepath> <time: ints> [DelayMode: DelayMode]
/schedule delay add <function: filepath> <time: intd> [DelayMode: DelayMode]
/schedule delay clear <function: filepath>
/schedule clear <function: filepath>
/schedule on_area_loaded add <from: x y z> <to: x y z> <function: filepath>
/schedule on_area_loaded add circle <center: x y z> <radius: int> <function: filepath>
/schedule on_area_loaded add tickingarea <name: string> <function: filepath>
/schedule on_area_loaded clear tickingarea <name: string> [function: filepath]
/schedule on_area_loaded clear function <function: filepath>
```

### /scriptevent

触发脚本事件并显示 ID 和消息。（权限：OP/命令方块；命令方块：是）

```
/scriptevent <messageId: string> <message: message>
```

## 方块与结构

### /setblock

将一个方块更改为另一种方块。（权限：OP/命令方块；命令方块：是）

```
/setblock <position: x y z> <tileName: Block> [tileData: int] [oldBlockHandling: SetBlockMode]
/setblock <position: x y z> <tileName: Block> <blockStates: 方块状态> [oldBlockHandling: SetBlockMode]
/setblock <position: x y z> <tileName: Block> [oldBlockHandling: SetBlockMode]
/setblock <position: x y z> <dimension: int> [oldBlockHandling: SetBlockMode]
```

### /fill

用特定方块填充全部或部分地区。（权限：OP/命令方块；命令方块：是）

```
/fill <from: x y z> <to: x y z> <tileName: Block> [tileData: int] [oldBlockHandling: FillMode]
/fill <from: x y z> <to: x y z> <tileName: Block> <tileData: int> replace [replaceTileName: Block] [replaceDataValue: int]
/fill <from: x y z> <to: x y z> <tileName: Block> <blockStates: 方块状态> [oldBlockHandling: FillMode]
/fill <from: x y z> <to: x y z> <tileName: Block> [oldBlockHandling: FillMode]
/fill <from: x y z> <to: x y z> <tileName: Block> <blockStates: 方块状态> replace [replaceTileName: Block] [replaceBlockStates: 方块状态]
/fill <from: x y z> <to: x y z> <tileName: Block> replace [replaceTileName: Block] [replaceBlockStates: 方块状态]
```

### /clone

将一个地区的方块克隆到另一个地区。（权限：OP/命令方块；命令方块：是）

```
/clone <begin: x y z> <end: x y z> <destination: x y z> [maskMode: MaskMode] [cloneMode: CloneMode]
/clone <begin: x y z> <end: x y z> <destination: x y z> filtered <cloneMode: CloneMode> <tileName: Block> <tileData: int>
/clone <begin: x y z> <end: x y z> <destination: x y z> filtered <cloneMode: CloneMode> <tileName: Block> [blockStates: 方块状态]
```

### /structure

在世界中保存或加载一个结构。（权限：OP/命令方块；命令方块：是）

```
/structure save <name: string> <from: x y z> <to: x y z> [includeEntities: Boolean] [includeBlocks: Boolean]
/structure save <name: string> <from: x y z> <to: x y z> [saveMode: StructureSaveMode]
/structure save <name: string> <from: x y z> <to: x y z> [includeEntities: Boolean] [saveMode: StructureSaveMode] [includeBlocks: Boolean]
/structure delete <name: string>
/structure load <name: string> <to: x y z> [rotation: Rotation] [mirror: Mirror] [includeEntities: Boolean] [includeBlocks: Boolean] [waterlogged: Boolean] [integrity: float] [seed: string]
/structure load <name: string> <to: x y z> [rotation: Rotation] [mirror: Mirror] [animationMode: StructureAnimationMode] [animationSeconds: float] [includeEntities: Boolean] [includeBlocks: Boolean] [waterlogged: Boolean] [integrity: float] [seed: string]
```

### /place

在世界中放置拼图结构、功能或功能规则。（权限：管理员；命令方块：否）

```
/place structure <structure: JigsawStructure> [pos: x y z] [ignoreStartHeight: Boolean] [keepJigsaws: Boolean] [includeEntities: Boolean] [liquidSettings: LiquidSettings]
/place jigsaw <pool: filepath> <jigsawTarget: string> <maxDepth: int> [pos: x y z] [keepJigsaws: Boolean] [includeEntities: Boolean] [liquidSettings: LiquidSettings]
/place feature <feature: features> [position: x y z]
/place featurerule <featurerule: featureRules> [position: x y z]
```

### /locate

显示距离最近的给定类型的建筑或生物群系位置。（权限：OP/命令方块；命令方块：是）

```
/locate structure <structure: StructureFeature> [useNewChunksOnly: Boolean]
/locate biome <biome: Biome>
```

### /tickingarea

添加、删除或列出常加载区域。（权限：OP/命令方块；命令方块：是）

```
/tickingarea add <from: x y z> <to: x y z> [name: string] [preload: Boolean]
/tickingarea add circle <center: x y z> <radius: int> [name: string] [preload: Boolean]
/tickingarea remove <position: x y z>
/tickingarea remove <name: string>
/tickingarea remove_all
/tickingarea list [all-dimensions]
/tickingarea preload <position: x y z> [preload: Boolean]
/tickingarea preload <name: string> [preload: Boolean]
```

## 世界设置

### /gamerule

设置或查询游戏规则价值。（权限：OP/命令方块；命令方块：是）

```
/gamerule
/gamerule <rule: BoolGameRule> [value: Boolean]
/gamerule <rule: IntGameRule> [value: int]
/gamerule <rule: FloatGameRule> [value: float]
```

### /time

更改或查询世界的游戏时间。（权限：OP/命令方块；命令方块：是）

```
/time add <amount: int>
/time set <amount: int>
/time set <time: TimeSpec>
/time query <time: TimeQuery>
```

### /weather

设置天气。（权限：OP/命令方块；命令方块：是）

```
/weather <type: WeatherType> [duration: int]
/weather <query: WeatherQuery>
```

### /toggledownfall

切换天气。（权限：OP/命令方块；命令方块：是）

```
/toggledownfall
```

### /difficulty

设置难度等级。（权限：OP/命令方块；命令方块：是）

```
/difficulty <difficulty: Difficulty>
/difficulty <difficulty: int>
```

### /setworldspawn

设置世界的生成。（权限：OP/命令方块；命令方块：是）

```
/setworldspawn [spawnPoint: x y z]
```

### /daylock

锁定和解锁昼夜更替。（别名 /alwaysday；权限：OP/命令方块；命令方块：是）

```
/daylock [lock: Boolean]
```

### /mobevent

会控制允许哪些生物事件运行。（权限：OP/命令方块；命令方块：是）

```
/mobevent <event: MobEvent> [value: Boolean]
```

### /recipe

为玩家解锁配方书中的配方。（权限：OP/命令方块；命令方块：是）

```
/recipe give <player: target> <recipe: UnlockableRecipeValues>
/recipe take <player: target> <recipe: UnlockableRecipeValues>
```

## 管理与其他

### /op

授予一名玩家操作员状态。（权限：管理员；命令方块：否）

```
/op <player: target>
```

### /deop

撤销一名玩家的操作员状态。（权限：管理员；命令方块：否）

```
/deop <player: target>
```

### /kick

从服务器踢出一名玩家。（权限：OP/命令方块；命令方块：是）

```
/kick <name: target> <reason: message>
```

### /list

列出服务器上的玩家。（权限：任何人；命令方块：是）

```
/list
```

### /help

提供帮助/命令列表。（别名 /?；权限：任何人；命令方块：是）

```
/help [command: CommandName]
/help <page: int>
```

### /permission

重新加载并应用许可。（别名 /ops；权限：所有者；命令方块：否）

```
/permission <action: PermissionsAction> [xuid: string] [custom: string]
/permission <action: PermissionsAction> <player: target> [permission: PermissionLevel]
```

### /reload

从所有行为包中重新加载所有函数和脚本文件。（权限：OP/命令方块；命令方块：是）

```
/reload
/reload [all]
```

### /transfer

将玩家转移至另一个服务器。（权限：所有者；命令方块：否）

```
/transfer <pfidOrMSA: string> <server: string> [port: int]
```

### /setmaxplayers

设置此游戏会话的最大玩家数量。（权限：主机；命令方块：否；**网易特有**）

```
/setmaxplayers <maxPlayers: int>
```

### /querytarget

获取单个或多个给定目标实体的转型、名称和 id 信息。（权限：OP/命令方块；命令方块：否）

```
/querytarget <victim: target>
```

### /gettopsolidblock

会获得特定位置下方的顶部非空气方块的位置（权限：OP/命令方块；命令方块：否）

```
/gettopsolidblock <position: x y z>
```

## 其他标准指令

### /dedicatedwsserver

尝试在所提供的 URL 上连接到 WebSocket 服务器。（别名 /connect；权限：任何人；命令方块：否）

```
/dedicatedwsserver <serverUri: message>
```

### /enableedunpc

commands.enableedunpc.description（权限：OP/命令方块；命令方块：是；**网易特有**）

```
/enableedunpc <enable: Boolean>
```

### /listd

commands.listd.description（权限：主机；命令方块：否；**网易特有**）

```
/listd [details: ListDetails]
```

### /ownerid

commands.ownerid.description（权限：所有者；命令方块：否；**网易特有**）

```
/ownerid [id: string]
```

### /removeedunpc

commands.removeedunpc.description（权限：OP/命令方块；命令方块：是；**网易特有**）

```
/removeedunpc
```

### /restart

commands.restart.descrption（权限：任何人；命令方块：否；**网易特有**）

```
/restart <default: string>
```

### /servercfg

Update mcserver cfg data（权限：所有者；命令方块：否；**网易特有**）

```
/servercfg <data: rawtext>
```

### /servertag

commands.servertag.description（权限：所有者；命令方块：否；**网易特有**）

```
/servertag <tag: string>
```

### /voice

commands.voice.description（权限：所有者；命令方块：否；**网易特有**）

```
/voice <action: VoiceAction> [xuid: string] [operatorlevel: string] [BanTimestamp: string]
```

## 普通世界中不可用的指令

以下指令虽然在语法表中，但属于教育版、专用服务器控制台、调试用途，或者可用性未确认，写地图/函数包时不要使用：

- **教育版**：/ability、/agent、/codebuilder、/codebuilder_actorinfo、/getchunkdata、/getchunks、/getspawnpoint、/globalpause、/immutableworld、/lesson、/resourceuri、/takepicture、/worldbuilder
- **专用服务器控制台**：/achquery、/allowlist、/blocklist、/changesetting、/clearrealmevents、/geteduserverinfo、/reloadconfig、/reloadpacketlimitconfig、/save、/sendshowstoreoffer、/stop
- **调试**：/gametest、/rawrecord、/script
- **未确认（可能需要实验玩法；官方 1.21.120 公开语法表中没有）**：/bossbar、/countblock、/equip、/itemswithtag、/recipesfor、/tagsfromitem
