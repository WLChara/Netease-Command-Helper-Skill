# -*- coding: utf-8 -*-
"""语义校验：方块状态、物品组件、rawtext。解析成功后调用，返回 (errors, warnings)。"""
from . import data

ITEM_COMPONENTS = {
    "minecraft:can_place_on": "需要 {\"blocks\": [\"方块ID\", ...]}",
    "minecraft:can_destroy": "需要 {\"blocks\": [\"方块ID\", ...]}",
    "minecraft:item_lock": "需要 {\"mode\": \"lock_in_slot\" 或 \"lock_in_inventory\"}",
    "minecraft:keep_on_death": "需要 {}",
}
RAWTEXT_KEYS = {"text", "selector", "score", "translate", "with", "rawtext"}
JAVA_TEXT_KEYS = {"color", "bold", "italic", "underlined", "strikethrough", "obfuscated", "clickEvent",
                  "hoverEvent", "extra", "font", "insertion", "keybind", "nbt"}


def check_block(name, states):
    """校验方块状态；返回错误文本或 None。"""
    b = data.blocks().get(name)
    if b is None or not states or b.get("states_unknown"):
        return None
    allowed = b.get("states", {})
    for k, v in states.items():
        if k not in allowed:
            return "方块 %s 没有状态“%s”（可用：%s）" % (name, k, ", ".join(sorted(allowed)) or "无")
        vals = allowed[k]
        if vals and v not in vals and not (isinstance(v, bool) and int(v) in vals):
            return "方块状态 %s 的值 %r 无效（可选：%s）" % (k, v, ", ".join(map(str, vals)))
    return None


def check_components(obj):
    errs = []
    if not isinstance(obj, dict):
        return [data.fmt("commands.generic.componentError") + "：组件必须是 JSON 对象"]
    for k, v in obj.items():
        if k not in ITEM_COMPONENTS:
            errs.append(data.fmt("commands.generic.componentError") +
                        "：不支持的组件“%s”。基岩版 give/replaceitem 只支持 %s；附魔请用 /enchant，物品不支持 NBT"
                        % (k, "、".join(ITEM_COMPONENTS)))
            continue
        if k in ("minecraft:can_place_on", "minecraft:can_destroy"):
            ok = isinstance(v, dict) and isinstance(v.get("blocks"), list) and \
                all(isinstance(x, str) for x in v["blocks"])
            if not ok:
                errs.append(data.fmt("commands.generic.componentError") + "：%s %s" % (k, ITEM_COMPONENTS[k]))
                continue
            for bid in v["blocks"]:
                short = data.strip_ns(bid)
                if ":" in bid and not bid.lower().startswith("minecraft:"):
                    continue
                if short not in data.blocks():
                    errs.append("%s 中的方块“%s”不存在" % (k, bid))
        elif k == "minecraft:item_lock":
            if not (isinstance(v, dict) and v.get("mode") in ("lock_in_slot", "lock_in_inventory")):
                errs.append(data.fmt("commands.generic.componentError") + "：%s %s" % (k, ITEM_COMPONENTS[k]))
        elif k == "minecraft:keep_on_death":
            if not isinstance(v, dict):
                errs.append(data.fmt("commands.generic.componentError") + "：%s %s" % (k, ITEM_COMPONENTS[k]))
    return errs


def check_rawtext(obj):
    """返回 (errors, warnings)。错误文本取自游戏的 commands.tellraw.error.*。"""
    errs, warns = [], []
    if not isinstance(obj, dict) or "rawtext" not in obj:
        msg = data.fmt("commands.tellraw.error.noData")
        if isinstance(obj, dict) and ("text" in obj or "translate" in obj):
            msg += "（这是 Java 版写法，基岩版要写成 {\"rawtext\":[{\"text\":\"...\"}]}）"
        else:
            msg += "（顶层必须是 {\"rawtext\":[...]}）"
        return [msg], warns
    _check_rawtext_list(obj["rawtext"], errs, warns)
    extra = set(obj) - {"rawtext"}
    if extra & JAVA_TEXT_KEYS:
        warns.append("顶层的 %s 会被基岩版忽略；颜色和样式请在 text 里用 § 格式码（如 §6 金色、§l 粗体）"
                     % "、".join(sorted(extra & JAVA_TEXT_KEYS)))
    return errs, warns


def _check_rawtext_list(lst, errs, warns):
    if not isinstance(lst, list):
        errs.append(data.fmt("commands.tellraw.error.notArray"))
        return
    for comp in lst:
        if not isinstance(comp, dict):
            errs.append(data.fmt("commands.tellraw.error.itemIsNotObject"))
            continue
        if "text" in comp and not isinstance(comp["text"], str):
            errs.append(data.fmt("commands.tellraw.error.textNotString"))
        if "selector" in comp and not isinstance(comp["selector"], str):
            errs.append(data.fmt("commands.tellraw.error.selectorNotString"))
        if "translate" in comp and not isinstance(comp["translate"], str):
            errs.append(data.fmt("commands.tellraw.error.translateNotString"))
        if "score" in comp:
            sc = comp["score"]
            if not isinstance(sc, dict):
                errs.append(data.fmt("commands.tellraw.error.scoreNotObject"))
            else:
                if not isinstance(sc.get("name"), str):
                    errs.append(data.fmt("commands.tellraw.error.scoreNameNotString"))
                if not isinstance(sc.get("objective"), str):
                    errs.append(data.fmt("commands.tellraw.error.scoreObjectiveNotString"))
        if "with" in comp:
            wv = comp["with"]
            if isinstance(wv, dict) and "rawtext" in wv:
                _check_rawtext_list(wv["rawtext"], errs, warns)
            elif not isinstance(wv, list):
                errs.append(data.fmt("commands.tellraw.error.withNotArrayOrRawText"))
        if "rawtext" in comp:
            _check_rawtext_list(comp["rawtext"], errs, warns)
        if not (set(comp) & (RAWTEXT_KEYS - {"with"})):
            errs.append("rawtext 元素缺少 text/selector/score/translate：%s" % (comp,))
        java = set(comp) & JAVA_TEXT_KEYS
        if java:
            warns.append("rawtext 中的 %s 会被基岩版忽略；颜色和样式请在 text 里用 § 格式码（如 §6 金色、§l 粗体）"
                         % "、".join(sorted(java)))


def check_args(args):
    """对一个重载解析出的参数列表做语义校验。"""
    errs, warns = [], []
    block = None
    for a in args:
        kind = a.spec.get("kind")
        name = a.spec.get("name")
        if kind == "enum" and a.spec.get("enum") == "Block":
            block = data.strip_ns(a.value) if isinstance(a.value, str) else None
        elif kind == "block_states" and block is not None:
            m = check_block(block, a.value)
            if m:
                errs.append(m)
        elif kind == "json":
            if name == "components":
                errs.extend(check_components(a.value))
            elif name in ("raw json message", "raw json titleText"):
                e2, w2 = check_rawtext(a.value)
                errs.extend(e2)
                warns.extend(w2)
    return errs, warns
