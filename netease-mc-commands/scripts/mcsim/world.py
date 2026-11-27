# -*- coding: utf-8 -*-
"""虚拟世界：方块、实体、玩家、记分板、游戏规则、时间天气。所有修改都会记录到 changes 供输出。"""
import math
import random

from . import data

DIMENSIONS = ["overworld", "nether", "the_end"] + ["dm%d" % i for i in range(3, 21)]
WORLD_MIN_Y = {"overworld": -64, "nether": 0, "the_end": 0}
WORLD_MAX_Y = {"overworld": 319, "nether": 127, "the_end": 255}

DEFAULT_GAMERULES = {
    "commandblockoutput": True, "commandblocksenabled": True, "dodaylightcycle": True, "doentitydrops": True,
    "dofiretick": True, "doimmediaterespawn": False, "doinsomnia": True, "dolimitedcrafting": False,
    "domobloot": True, "domobspawning": True, "dotiledrops": True, "doweathercycle": True,
    "drowningdamage": True, "falldamage": True, "firedamage": True, "freezedamage": True,
    "keepinventory": False, "mobgriefing": True, "naturalregeneration": True,
    "projectilescanbreakblocks": True, "pvp": True, "recipesunlock": True, "respawnblocksexplode": True,
    "sendcommandfeedback": True, "showbordereffect": True, "showcoordinates": False, "showdaysplayed": False,
    "showdeathmessages": True, "showrecipemessages": True, "showtags": True, "tntexplodes": True,
    "tntexplosiondropdecay": False, "locatorbar": True,
    "functioncommandlimit": 10000, "maxcommandchainlength": 65535, "playerssleepingpercentage": 100,
    "randomtickspeed": 1, "spawnradius": 5,
}
MAX_HEALTH = {"player": 20, "zombie": 20, "skeleton": 20, "creeper": 20, "spider": 16, "cow": 10, "pig": 10,
              "sheep": 8, "chicken": 4, "villager_v2": 20, "villager": 20, "iron_golem": 100, "wither": 600,
              "ender_dragon": 200, "armor_stand": 6, "npc": 20, "wolf": 8, "horse": 30}
EYE_HEIGHT = {"player": 1.62}
HITBOX = {"player": (0.6, 1.8), "zombie": (0.6, 1.9), "skeleton": (0.6, 1.9), "creeper": (0.6, 1.7),
          "item": (0.25, 0.25), "xp_orb": (0.25, 0.25), "armor_stand": (0.5, 1.975), "cow": (0.9, 1.3),
          "pig": (0.9, 0.9), "sheep": (0.9, 1.3), "chicken": (0.6, 0.8), "spider": (1.4, 0.9),
          "villager_v2": (0.6, 1.9), "iron_golem": (1.4, 2.9), "npc": (0.6, 2.1)}
GM_NAMES = {"survival": "生存模式", "creative": "创造模式", "adventure": "冒险模式", "spectator": "旁观模式",
            "default": "默认"}
ARMOR_SLOTS = {"slot.armor.head": "head", "slot.armor.chest": "chest", "slot.armor.legs": "legs",
               "slot.armor.feet": "feet", "slot.armor.body": "body"}


class ItemStack(object):
    __slots__ = ("id", "count", "data", "components")

    def __init__(self, id_, count=1, data_=0, components=None):
        self.id = id_
        self.count = count
        self.data = data_
        self.components = components

    def __repr__(self):
        return "%s×%d" % (self.id, self.count) + ("(%d)" % self.data if self.data else "")


class Entity(object):
    def __init__(self, world, uid, type_, pos, dim="overworld", name=None, rot=(0.0, 0.0)):
        self.world = world
        self.uid = uid
        self.type = type_
        self.name = name                # 玩家名
        self.name_tag = None            # 实体命名（summon 的 nameTag）
        self.pos = [float(pos[0]), float(pos[1]), float(pos[2])]
        self.rot = [float(rot[0]), float(rot[1])]   # [yaw(ry), pitch(rx)]
        self.dim = dim
        self.tags = set()
        self.alive = True
        self.max_health = MAX_HEALTH.get(type_, 20)
        self.health = self.max_health
        self.effects = {}
        self.gamemode = "survival"
        self.xp_level = 0
        self.xp_points = 0
        self.inventory = [None] * 36
        self.selected = 0
        self.offhand = None
        self.armor = {}
        self.spawnpoint = None
        self.input_permissions = {}
        self.riding = None
        self.permission = 1

    @property
    def is_player(self):
        return self.type == "player"

    def display_name(self):
        if self.is_player:
            return self.name
        if self.name_tag:
            return self.name_tag
        z = data.entities().get(self.type, {}).get("zh")
        return z or self.type

    def label(self):
        """用于输出的短标识：玩家名 / 实体名#uid"""
        if self.is_player:
            return self.name
        return "%s#%d" % (self.display_name(), self.uid)

    def families(self):
        return data.entities().get(self.type, {}).get("family") or ([self.type])

    def eye_height(self):
        return EYE_HEIGHT.get(self.type, 1.0)

    def hitbox(self):
        """(宽, 高)，用于 dx/dy/dz 体积选择。"""
        return HITBOX.get(self.type, (0.6, 1.8))

    def mainhand(self):
        return self.inventory[self.selected]

    def all_slots(self, location=None):
        """(location, index, stack) 迭代。"""
        if location in (None, "slot.hotbar"):
            for i in range(9):
                yield "slot.hotbar", i, self.inventory[i]
        if location in (None, "slot.inventory"):
            for i in range(9, 36):
                yield "slot.inventory", i - 9, self.inventory[i]
        if location in (None, "slot.weapon.mainhand"):
            yield "slot.weapon.mainhand", 0, self.mainhand()
        if location in (None, "slot.weapon.offhand"):
            yield "slot.weapon.offhand", 0, self.offhand
        for loc, k in ARMOR_SLOTS.items():
            if location in (None, loc):
                yield loc, 0, self.armor.get(k)

    def has_item(self, req):
        item = data.strip_ns(req["item"])
        total = 0
        seen = set()
        for loc, idx, st in self.all_slots(req.get("location")):
            if st is None or st.id != item:
                continue
            if loc == "slot.weapon.mainhand" and req.get("location") is None:
                continue  # 主手物品已在快捷栏中计数
            if "slot" in req and not req["slot"].test(idx):
                continue
            if "data" in req and st.data != req["data"]:
                continue
            if id(st) in seen:
                continue
            seen.add(id(st))
            total += st.count
        q = req.get("quantity")
        if q is None:
            return total > 0
        return q.test(total)

    def give(self, stack, max_stack=64):
        """放入物品栏，返回放入数量。"""
        left = stack.count
        for i in list(range(36)):
            s = self.inventory[i]
            if s is not None and s.id == stack.id and s.data == stack.data and s.count < max_stack:
                n = min(left, max_stack - s.count)
                s.count += n
                left -= n
                if left == 0:
                    break
        for i in range(36):
            if left == 0:
                break
            if self.inventory[i] is None:
                n = min(left, max_stack)
                self.inventory[i] = ItemStack(stack.id, n, stack.data, stack.components)
                left -= n
        return stack.count - left

    def snapshot(self):
        return {
            "uid": self.uid, "type": self.type, "name": self.display_name(), "dim": self.dim,
            "pos": [round(v, 3) for v in self.pos], "rot": [round(v, 2) for v in self.rot],
            "tags": sorted(self.tags), "alive": self.alive, "health": self.health,
            "effects": {k: v["amplifier"] for k, v in self.effects.items()},
            "gamemode": self.gamemode if self.is_player else None,
            "xp_level": self.xp_level if self.is_player else None,
            "inventory": [repr(s) for s in self.inventory if s] if self.is_player else None,
        }


class Scoreboard(object):
    def __init__(self, world):
        self.world = world
        self.objectives = {}      # name -> {"criteria":..., "display": ...}
        self.scores = {}          # name -> {holder_key: int}
        self.display = {}         # slot -> (objective, order)

    def add_objective(self, name, criteria="dummy", display=None):
        self.objectives[name] = {"criteria": criteria, "display": display or name}
        self.scores.setdefault(name, {})

    def remove_objective(self, name):
        self.objectives.pop(name, None)
        self.scores.pop(name, None)
        for slot in list(self.display):
            if self.display[slot][0] == name:
                del self.display[slot]

    def get(self, obj, holder):
        return self.scores.get(obj, {}).get(holder)

    def set(self, obj, holder, value):
        old = self.scores[obj].get(holder)
        self.scores[obj][holder] = int(value)
        if old != value:
            self.world.change("score", "%s [%s]: %s → %d" % (self.world.holder_label(holder), obj,
                                                             "无" if old is None else old, value))

    def reset(self, holder, obj=None):
        for name, sc in self.scores.items():
            if obj and name != obj:
                continue
            if holder in sc:
                del sc[holder]
                self.world.change("score", "%s [%s]: 已重置" % (self.world.holder_label(holder), name))


class World(object):
    def __init__(self, seed=0, flat=True):
        self.rng = random.Random(seed)
        self.blocks = {}
        self.flat = flat
        self.entities = []
        self._uid = 0
        self.scoreboard = Scoreboard(self)
        self.gamerules = dict(DEFAULT_GAMERULES)
        self.time = 0               # 一天内的刻 0..23999
        self.day = 0
        self.gametime = 0
        self.weather = "clear"
        self.difficulty = "normal"
        self.world_spawn = (0, -60, 0)
        self.functions = {}         # "ns/name" -> [lines]
        self.tick_functions = []    # tick.json 中的函数，每刻执行
        self.strict = False         # --strict：遇到没有可靠模型的行为时停止验证
        self.scheduled = []         # (tick, function)
        self.tickingareas = {}
        self.structures = {}
        self.bossbars = {}
        self.changes = []           # [(kind, text)]
        self.outputs = []           # [(channel, target, text)]

    # ---- 变更记录 ----
    def change(self, kind, text):
        self.changes.append((kind, text))

    def output(self, channel, target, text):
        self.outputs.append((channel, target, text))

    # ---- 方块 ----
    def default_block(self, dim, x, y, z):
        if dim == "overworld" and self.flat:
            if y == -64:
                return "bedrock"
            if -63 <= y <= -62:
                return "dirt"
            if y == -61:
                return "grass_block"
        return "air"

    def in_world(self, dim, y):
        return WORLD_MIN_Y.get(dim, -64) <= y <= WORLD_MAX_Y.get(dim, 319)

    def get_block(self, dim, x, y, z):
        key = (dim, int(x), int(y), int(z))
        if key in self.blocks:
            return self.blocks[key]
        return (self.default_block(dim, x, y, z), {})

    def set_block(self, dim, x, y, z, name, states=None, record=True):
        key = (dim, int(x), int(y), int(z))
        old = self.get_block(dim, x, y, z)
        new = (name, dict(states or {}))
        if old == new:
            return False
        self.blocks[key] = new
        if record:
            self.change("block", "(%d, %d, %d)%s: %s → %s" % (
                key[1], key[2], key[3], "" if dim == "overworld" else "@" + dim,
                fmt_block(old), fmt_block(new)))
        return True

    # ---- 实体 ----
    def spawn(self, type_, pos, dim="overworld", name=None, rot=(0.0, 0.0)):
        self._uid += 1
        e = Entity(self, self._uid, type_, pos, dim, name=name, rot=rot)
        self.entities.append(e)
        return e

    def add_player(self, name, pos=None, gamemode="survival", permission=4, dim="overworld"):
        if pos is None:
            pos = (self.world_spawn[0] + 0.5, self.world_spawn[1], self.world_spawn[2] + 0.5)
        p = self.spawn("player", pos, dim, name=name)
        p.gamemode = gamemode
        p.permission = permission
        return p

    def player(self, name):
        for e in self.entities:
            if e.is_player and e.name == name:
                return e
        return None

    def players(self):
        return [e for e in self.entities if e.is_player]

    def remove(self, e):
        if e.is_player:
            e.alive = False
            e.health = 0
        else:
            e.alive = False
            if e in self.entities:
                self.entities.remove(e)

    # ---- 记分板持有者 ----
    def holder_of(self, e):
        return ("p:" + e.name) if e.is_player else ("e:%d" % e.uid)

    def holder_label(self, h):
        if h.startswith("p:"):
            return h[2:]
        if h.startswith("e:"):
            uid = int(h[2:])
            for e in self.entities:
                if e.uid == uid:
                    return e.label()
            return "实体#%d" % uid
        return h[2:]

    def fake_holder(self, name):
        p = self.player(name)
        return ("p:" + name) if p else ("f:" + name)

    def snapshot(self):
        return {
            "time": self.time, "day": self.day, "weather": self.weather, "difficulty": self.difficulty,
            "entities": [e.snapshot() for e in self.entities],
            "objectives": {k: v for k, v in self.scoreboard.objectives.items()},
            "scores": {o: {self.holder_label(h): v for h, v in sc.items()} for o, sc in self.scoreboard.scores.items()},
            "blocks": {"%s %d %d %d" % k: fmt_block(v) for k, v in sorted(self.blocks.items())},
            "gamerules_changed": {k: v for k, v in self.gamerules.items() if DEFAULT_GAMERULES.get(k) != v},
        }


def fmt_block(b):
    name, st = b
    if not st:
        return name
    return "%s[%s]" % (name, ",".join('"%s"=%s' % (k, ('"%s"' % v) if isinstance(v, str) else
                                                     (str(v).lower() if isinstance(v, bool) else v))
                                       for k, v in sorted(st.items())))


def local_to_world(base, rot, left, up, forward):
    """^左 ^上 ^前 → 世界坐标偏移（Bedrock：yaw 0 朝 +Z，yaw 90 朝 -X；pitch 正值向下看）。"""
    yaw = math.radians(rot[0])
    pitch = math.radians(rot[1])
    f = (-math.sin(yaw) * math.cos(pitch), -math.sin(pitch), math.cos(yaw) * math.cos(pitch))
    lft = (math.cos(yaw), 0.0, math.sin(yaw))
    u = (f[1] * lft[2] - f[2] * lft[1], f[2] * lft[0] - f[0] * lft[2], f[0] * lft[1] - f[1] * lft[0])
    return [base[i] + lft[i] * left + u[i] * up + f[i] * forward for i in range(3)]


def look_rotation(src, dst):
    dx, dy, dz = dst[0] - src[0], dst[1] - src[1], dst[2] - src[2]
    yaw = math.degrees(math.atan2(-dx, dz))
    horiz = math.sqrt(dx * dx + dz * dz)
    pitch = math.degrees(-math.atan2(dy, horiz)) if (horiz or dy) else 0.0
    return [yaw, pitch]
