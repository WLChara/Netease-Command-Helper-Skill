# -*- coding: utf-8 -*-
"""加载 Skill 自带的数据文件（指令语法树、枚举、ID 表、中文消息）。"""
import json
import os
import re

DATA_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), "data")
_cache = {}


def load(name):
    if name not in _cache:
        with open(os.path.join(DATA_DIR, name + ".json"), encoding="utf-8") as f:
            _cache[name] = json.load(f)
    return _cache[name]


def commands():
    return load("commands")["commands"]


def meta():
    return load("commands")["meta"]


def enums():
    return load("enums")


def items():
    return load("items")


def blocks():
    return load("blocks")


def entities():
    return load("entities")


def effects():
    return load("effects")


def enchantments():
    return load("enchantments")


def messages():
    return load("messages_zh")


_alias_map = None


def find_command(name):
    """按名称或别名查找指令，返回 (规范名, 定义) 或 (None, None)。指令名不区分大小写。"""
    global _alias_map
    cmds = commands()
    if _alias_map is None:
        _alias_map = {}
        for n, c in cmds.items():
            _alias_map[n.lower()] = n
            for a in c.get("aliases", []):
                _alias_map.setdefault(a.lower(), n)
    n = _alias_map.get(name.lower())
    if n is None:
        return None, None
    return n, cmds[n]


_FMT_RE = re.compile(r"%(?:(\d+)\$)?([-+ 0#]*\d*(?:\.\d+)?)([sdf])")


def fmt(key, *args):
    """按 lang 格式（%1$s / %s / %d / %.2f）格式化中文消息；缺失时返回 key 加参数。"""
    text = messages().get(key)
    if text is None:
        return key + ("(" + ", ".join(str(a) for a in args) + ")" if args else "")
    seq = [0]

    def rep(m):
        if m.group(1):
            idx = int(m.group(1)) - 1
        else:
            idx = seq[0]
            seq[0] += 1
        if idx >= len(args):
            return m.group(0)
        v = args[idx]
        spec, conv = m.group(2), m.group(3)
        try:
            if conv == "d":
                return ("%" + spec + "d") % int(v)
            if conv == "f":
                return ("%" + spec + "f") % float(v)
        except (TypeError, ValueError):
            pass
        return str(v)

    return _FMT_RE.sub(rep, text)


def strip_ns(ident):
    ident = ident.strip()
    if ident.lower().startswith("minecraft:"):
        return ident[len("minecraft:"):].lower()
    return ident.lower()
