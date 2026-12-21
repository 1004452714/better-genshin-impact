#!/usr/bin/env python3
# -*- coding: utf-8 -*-

from __future__ import annotations

import argparse
import json
import subprocess
import sys
from collections import defaultdict
from pathlib import Path

DEFAULT_DATA_DIR = Path(__file__).resolve().parent / "AnimeGameData"
# 相对脚本位置定位项目内的 tp.json
DEFAULT_OUTPUT = Path(__file__).resolve().parents[2] / "BetterGenshinImpact" / "GameTask" / "AutoTrackPath" / "Assets" / "tp.json"

# better-genshin-impact 的 MapTypes 枚举：sceneId -> mapName / description
# 新增场景时先看 diff 里出现的 SceneXxx，确认后在这里补上真正的 mapName / description
SCENES = [
    (3, "Teyvat", "提瓦特大陆"),
    (5, "Enkanomiya", "渊下宫"),
    (6, "TheChasm", "层岩巨渊·地下矿区"),
    (11, "SeaOfBygoneEras", "旧日之海"),
    (101, "AncientSacredMountain", "远古圣山"),
    (102, "MoonCanon", "霜月"),
    (103, "TempleOfSpace", "空之神殿"),
]

# 场景黑名单：WorldAreaConfigData LEVEL_1 里出现、但当前不生成的 sceneId（活动/测试场景）。
EXCLUDED_SCENE_IDS = {4, 7, 9, 10, 100, 51195}

# 非 Teyvat 场景的 country 固定值（参考 tp.json）
SCENE_COUNTRY = {
    5: "稻妻",
    6: "璃月",
    11: "枫丹",
    101: "纳塔",
    102: "挪德卡莱",
    103: "空之神殿",
}

# Teyvat 的 country 由一级区域（WorldAreaConfigData.areaID1）决定。
# elementType 能覆盖大部分区域，但 Ice 同时用于“至冬”和“挪德卡莱”，
# 缺失 elementType 的区域也无法判断，所以用一张 areaID1 -> country 常量表。
TEYVAT_AREA_COUNTRY = {
    1: "蒙德", 2: "蒙德", 3: "蒙德", 4: "蒙德", 10: "蒙德", 77: "蒙德",
    5: "璃月", 6: "璃月", 7: "璃月", 8: "璃月", 9: "璃月", 19: "璃月",
    40: "璃月", 41: "璃月", 47: "璃月",
    11: "稻妻", 12: "稻妻", 13: "稻妻", 14: "稻妻", 17: "稻妻", 18: "稻妻",
    20: "须弥", 21: "须弥", 22: "须弥", 23: "须弥", 24: "须弥", 25: "须弥",
    26: "须弥", 27: "须弥", 28: "须弥", 29: "须弥", 30: "须弥", 31: "须弥",
    32: "须弥",
    33: "枫丹", 34: "枫丹", 35: "枫丹", 36: "枫丹", 37: "枫丹", 38: "枫丹",
    39: "枫丹", 42: "枫丹",
    43: "纳塔", 44: "纳塔", 45: "纳塔", 46: "纳塔", 48: "纳塔", 49: "纳塔",
    51: "纳塔", 52: "纳塔", 53: "纳塔",
    55: "至冬", 56: "至冬", 57: "至冬", 58: "至冬", 59: "至冬", 60: "至冬",
    61: "至冬",
    70: "挪德卡莱", 71: "挪德卡莱", 72: "挪德卡莱", 73: "挪德卡莱",
    74: "挪德卡莱", 75: "挪德卡莱", 76: "挪德卡莱",
}

ELEMENT_COUNTRY = {
    "Wind": "蒙德",
    "Rock": "璃月",
    "Electric": "稻妻",
    "Grass": "须弥",
    "Water": "枫丹",
    "Fire": "纳塔",
}

GODDESS_ELEMENT_NAME = {
    "蒙德": "风",
    "璃月": "岩",
    "稻妻": "雷",
    "须弥": "草",
    "枫丹": "水",
    "纳塔": "火",
    "至冬": "冰",
}

# DungeonEntryExcelConfigData.type -> tp.json 的 type
DUNGEON_ENTRY_TYPE = {
    "DUNGEON_ENTRY_TYPE_NORMAL": "OneTimeDomain",
    "DUNGEN_ENTRY_TYPE_RELIQUARY": "BlessDomain",
    "DUNGEN_ENTRY_TYPE_WEAPON_PROMOTE": "ForgeryDomain",
    "DUNGEN_ENTRY_TYPE_AVATAR_TALENT": "MasteryDomain",
    "DUNGEON_ENTRY_TYPE_TRIAL": "TrounceDomain",
}

DOMAIN_TYPES = {"BlessDomain", "ForgeryDomain", "MasteryDomain", "TrounceDomain"}
ALL_TYPES = {
    "TeleportWaypoint", "Goddess", "OneTimeDomain", "BlessDomain",
    "ForgeryDomain", "MasteryDomain", "TrounceDomain", "Other",
    "NatlanObsidianTotemPole", "NodKraiMeetingPoint", "Novokitezhgrad",
}

# 截止0.68版本，rewards字段好像也没有用上，为了避免较多的diff，把这些原本没有的奖励名称排除掉。
EXCLUDED_REWARDS = [
    "光溢幻象的冠冕",
    "光溢幻象的根源",
    "光溢幻象的甲胄",
    "冒险家",
    "冒险家的经验",
    "勇士之心",
    "北陆单手剑原胚",
    "北陆双手剑原胚",
    "北陆弓原胚",
    "北陆法器原胚",
    "北陆长柄武器原胚",
    "哀叙冰玉",
    "哀叙冰玉块",
    "哀叙冰玉断片",
    "哀叙冰玉碎屑",
    "垠土单手剑原胚",
    "垠土双手剑原胚",
    "垠土弓原胚",
    "垠土法器原胚",
    "垠土长柄武器原胚",
    "央陆单手剑原胚",
    "央陆双手剑原胚",
    "央陆弓原胚",
    "央陆法器原胚",
    "央陆长柄武器原胚",
    "奇迹",
    "学士",
    "守护之心",
    "幸运儿",
    "异梦溶媒",
    "战狂",
    "教官",
    "最胜紫晶",
    "最胜紫晶块",
    "最胜紫晶断片",
    "最胜紫晶碎屑",
    "武人",
    "流放者",
    "流浪大地的乐团",
    "涤净青金",
    "涤净青金块",
    "涤净青金断片",
    "涤净青金碎屑",
    "游医",
    "燃愿玛瑙",
    "燃愿玛瑙块",
    "燃愿玛瑙断片",
    "燃愿玛瑙碎屑",
    "生长碧翡",
    "生长碧翡块",
    "生长碧翡断片",
    "生长碧翡碎屑",
    "精锻用魔矿",
    "自在松石",
    "自在松石块",
    "自在松石断片",
    "自在松石碎屑",
    "行者之心",
    "角斗士的终幕礼",
    "赌徒",
]

# 排除的 OneTimeDomain name 黑名单
# 一次性副本，但因为存在早期作为传送点使用的常驻秘境点位，没法直接按OneTimeDomain类型全部排除。
# 另一方面担心游戏后期更新还会出这种类型的传送点位，所以使用黑名单排除已知点位。
EXCLUDED_ONE_TIME_DOMAIN_NAMES = [
    "「伏龙树」之底",
    "「圣地」的虚影",
    "「夜神空间」",
    "「奥古斯都」的秘密花圃",
    "「秘源遗迹」",
    "「边界」",
    "再次偏航",
    "厄舍的服装工厂",
    "叩访仙府",
    "回应地脉的召唤",
    "失落的阿卡狄亚",
    "密道入口",
    "山中隐秘之地",
    "开始比赛",
    "归寂之庭",
    "拉瓦特的私人实验室",
    "探索「『深渊』的诱惑」",
    "揭晓之处",
    "散发「业障」气息的洞天",
    "旧梦痴缠之故地",
    "未知的「圣所」",
    "未知的遗迹",
    "机巧阵陔",
    "梦想乐土之殁",
    "步入「边界」",
    "水之奥秘",
    "江村中弥的藏身地",
    "污染区的源头",
    "浮浪人藏身处",
    "深入敌阵",
    "深入洞穴",
    "深渊法师据点",
    "特拉佐莉的铸造工坊",
    "盐中之谜",
    "神秘的遗迹",
    "秘境入口",
    "稍作整顿",
    "被占领的旧地",
    "进入",
    "进入「玩具研究所」",
    "进入「黄金屋」",
    "进入天领奉行府",
    "进入藏身处",
    "进入赤望台",
    "进入遗迹",
    "进入降灵密室",
    "进入魔术工坊",
    "追上闯入遗迹的香菱",
    "追击深渊法师",
    "邪眼工厂",
    "隐秘之所",
    "隐秘山洞",
    "鸣海栖霞洞天",
    "鸣神岛·天守",
    "（test）玛拉妮地城入口",
    "（敲击茶釜）",
]

# Other 分类中按 name 排除的点位
# 一般是活动显示传送点或者剧情任务点位，不是常驻传送点位，游戏更新需要人工维护。
EXCLUDED_OTHER_NAMES = [
    "荒泷豪鼓祭",
    "与纯水精灵安的冒险",
    "格式塔的探索",
    "海露港港口",
    "悬浮小屋",
    "维恩歌莱号甲板",
    "揭示之书",
    "详寻殊异之理",
    "极·冲天车车",
    "超·激昂战队",
    "真·魔女猎人",
    "冰映之镜宫",
    "战策承总·悬识攻研",
    "逃生舱坠落点",
    "奔月者号",
]

# 按 (sceneId, id) 排除的点位（id 在不同 scene 会重复）
# 主要是七天神像、传送锚点、秘境点位，没找到与常规点位区分的方式，直接手工按 id 排除。游戏更新需要人工维护。
EXCLUDED_SCENE_POINT_IDS = {
    # 提瓦特大陆（Teyvat，sceneId=3）
    3: {175, 185, 1204, 1351, 1400, 1720, 1769, 1792, 1804, 1838, 2363},
    # 渊下宫（Enkanomiya，sceneId=5）
    5: {39},
    # 旧日之海（SeaOfBygoneEras，sceneId=11）
    11: {26},
    # 远古圣山（AncientSacredMountain，sceneId=101）
    101: {1},
    # 霜月（MoonCanon，sceneId=102）
    102: {1},
    # 空之神殿（TempleOfSpace，sceneId=103）
    103: {27},
}





def load_json(path: Path):
    with path.open("r", encoding="utf-8") as f:
        return json.load(f)


def normalize_number(value):
    """去掉整数浮点数的小数尾巴：1440.0 -> 1440。主要是为了减少跟旧 tp.json 的 diff"""
    if isinstance(value, float) and value.is_integer():
        return int(value)
    return value


def load_scene_list(data_dir: Path, world_area):
    """SCENES 是已知场景的 mapName/description；候选场景来自 WorldAreaConfigData LEVEL_1 的 sceneID，
    再减去 EXCLUDED_SCENE_IDS（活动/测试场景）。新版本新增的地图会有 LEVEL_1 区域，不在黑名单里就会自动纳入。"""
    scenes = list(SCENES)
    known = {scene_id for scene_id, _, _ in scenes}
    candidates = {row.get("sceneID") for row in world_area if row.get("areaType") == "LEVEL_1"}
    for scene_id in sorted(candidates):
        if scene_id in known or scene_id in EXCLUDED_SCENE_IDS or not isinstance(scene_id, int):
            continue
        if not load_points(data_dir, scene_id):
            continue
        known.add(scene_id)
        scenes.append((scene_id, f"Scene{scene_id}", f"未知场景 {scene_id}"))
    return scenes


def load_points(data_dir: Path, scene_id: int):
    """读某个场景的点位字典；文件缺失或格式异常返回 {}。"""
    path = data_dir / "BinOutput" / "Scene" / "Point" / f"scene{scene_id}_point.json"
    if not path.exists():
        return {}
    root = load_json(path)
    if not isinstance(root, dict):
        return {}
    return root.get("points") or {}


def load_tribal_totem_names(data_dir: Path, text_of_hash, scenes):
    """NatlanObsidianTotemPole 的 name，按点位 id 从 TribalReputationExcelConfigData 取。

    字段名会被混淆，不能写死：point id 通过与 NatlanObsidianTotemPole 点位 id 集合的值匹配，
    name 用标准的 titleTextMapHash。
    """
    path = data_dir / "ExcelBinOutput" / "TribalReputationExcelConfigData.json"
    if not path.exists():
        return {}
    totem_ids = set()
    for scene_id, _, _ in scenes:
        for key, p in load_points(data_dir, scene_id).items():
            if p.get("$type") == "VirtualTransPoint" and p.get("markIconTypeName") == "MarkReputation_Natlan":
                totem_ids.add(int(key))
    out = {}
    for row in load_json(path):
        point_ids = [v for v in row.values() if isinstance(v, int) and not isinstance(v, bool) and v in totem_ids]
        if len(point_ids) != 1:
            continue
        title = text_of_hash(row.get("titleTextMapHash"))
        if not title:
            for v in row.values():
                if isinstance(v, int) and not isinstance(v, bool):
                    t = text_of_hash(v)
                    if t.startswith("「") and t.endswith("」"):
                        title = t
                        break
        if title:
            out[point_ids[0]] = "曜石图腾柱·" + title
    return out


def get_git_head(data_dir: Path) -> str:
    try:
        out = subprocess.check_output(
            ["git", "-C", str(data_dir), "rev-parse", "HEAD"],
            stderr=subprocess.DEVNULL,
        )
        return out.decode("utf-8", "ignore").strip()
    except Exception:
        return ""


def load_text_resolver(data_dir: Path, language: str):
    """返回 text_of_id(textMapId) 和 text_of_hash(hash) 两个查找函数。"""
    texts: dict[str, str] = {}
    for name in (f"TextMap{language}.json", f"TextMap_Medium{language}.json"):
        p = data_dir / "TextMap" / name
        if p.exists():
            texts.update(load_json(p))

    manual = load_json(data_dir / "ExcelBinOutput" / "ManualTextMapConfigData.json")
    text_id_to_hash = {
        x["textMapId"]: x["textMapContentTextMapHash"]
        for x in manual
        if "textMapId" in x and "textMapContentTextMapHash" in x
    }

    def text_of_id(text_map_id):
        if not text_map_id:
            return ""
        h = text_id_to_hash.get(text_map_id)
        if h is None:
            return ""
        return texts.get(str(h), "")

    def text_of_hash(h):
        if h is None:
            return ""
        return texts.get(str(h), "")

    return texts, text_of_id, text_of_hash


def build_area_lookups(world_area, text_of_hash):
    """(sceneID, areaID1) -> name ; (sceneID, areaID1, areaID2) -> name"""
    l1 = {}
    l2 = {}
    area2_by_area1 = defaultdict(set)
    for row in world_area:
        name = text_of_hash(row.get("areaNameTextMapHash"))
        if row.get("areaType") == "LEVEL_1":
            l1[(row.get("sceneID"), row.get("areaID1"))] = name
        elif row.get("areaType") == "LEVEL_2":
            l2[(row.get("sceneID"), row.get("areaID1"), row.get("areaID2"))] = name
            area2_by_area1[(row.get("sceneID"), row.get("areaID1"))].add(row.get("areaID2"))
    return l1, l2, area2_by_area1


def build_area_fill_lookups(data_dir: Path, world_area, text_of_hash, scenes):
    """areas 第二项兜底来源：WorldArea LEVEL_2 全局名 / PlaceName 改名 / MapLayerFloor 楼层名。"""
    level2_by_id = {}
    for row in world_area:
        if row.get("areaType") == "LEVEL_2":
            n = text_of_hash(row.get("areaNameTextMapHash"))
            if n:
                level2_by_id[(row.get("sceneID"), row.get("areaID2"))] = n

    floor_names = {}
    for row in load_json(data_dir / "ExcelBinOutput" / "MapLayerFloorExcelConfigData.json"):
        ns = set()
        for v in row.values():
            if isinstance(v, int) and not isinstance(v, bool):
                n = text_of_hash(v)
                if n and "未知" not in n and "test" not in n.lower():
                    ns.add(n)
        if ns:
            floor_names[row.get("id")] = ns

    place_names = defaultdict(set)
    for row in load_json(data_dir / "ExcelBinOutput" / "PlaceNameConfigData.json"):
        sid = row.get("subAreaID")
        n = text_of_hash(row.get("switchNameTextMapHash"))
        if isinstance(sid, int) and n:
            place_names[sid].add(n)

    # 字段名会被混淆，按「值命中集合的数量」识别字段，不写死字段名
    c_area2 = defaultdict(int)
    c_floor = defaultdict(int)
    for scene_id, _, _ in scenes:
        for p in load_points(data_dir, scene_id).values():
            for k, v in p.items():
                if not isinstance(v, int) or isinstance(v, bool):
                    continue
                if (scene_id, v) in level2_by_id:
                    c_area2[k] += 1
                if v in floor_names and (scene_id, v) not in level2_by_id:
                    c_floor[k] += 1
    area2_field = max(c_area2, key=c_area2.get) if c_area2 else None
    floor_field = max(c_floor, key=c_floor.get) if c_floor else None
    return {
        "level2_by_id": level2_by_id,
        "floor_names": floor_names,
        "place_names": place_names,
        "area2_field": area2_field,
        "floor_field": floor_field,
    }


def find_area2_id(point, scene_id, area_id, area2_by_area1):
    """更新后的数据把 areaID2 的字段名混淆了（之前是 OAHHFDEDOML，现在是 KGMHCENIDHG）。

    不写死字段名：取点在 areaID1 对应的合法 areaID2 集合中的整数字段值。
    """
    candidates = area2_by_area1.get((scene_id, area_id)) or set()
    if not candidates:
        return None
    for k, v in point.items():
        if k == "areaId":
            continue
        if isinstance(v, int) and not isinstance(v, bool) and v in candidates:
            return v
    return None


def get_country(scene_id, area_id, area_row, l1):
    if scene_id in SCENE_COUNTRY:
        return SCENE_COUNTRY[scene_id]
    if scene_id == 3:
        c = TEYVAT_AREA_COUNTRY.get(area_id)
        if c:
            return c
        # 兜底：按 elementType；未知返回 ''
        el = (area_row or {}).get("elementType")
        return ELEMENT_COUNTRY.get(el, "")
    return ""


def collect_areas(point, scene_id, area_id, area_row, l1, l2, area2_by_area1, area_fill=None):
    names = []
    if area_row:
        n = l1.get((scene_id, area_id))
        if n:
            names.append(n)
    aid2 = find_area2_id(point, scene_id, area_id, area2_by_area1)
    if aid2 is not None:
        n2 = l2.get((scene_id, area_id, aid2))
        if n2:
            names.append(n2)
    if area_fill:
        if aid2 is None and area_fill.get("area2_field"):
            aid2 = point.get(area_fill["area2_field"])
            n2 = area_fill["level2_by_id"].get((scene_id, aid2))
            if n2:
                names.append(n2)
        if len(names) < 3:
            for n in sorted(area_fill["place_names"].get(aid2, ())):
                if n not in names:
                    names.append(n)
                    break
        if len(names) < 3:
            floor_id = point.get(area_fill.get("floor_field") or "")
            for n in sorted(area_fill["floor_names"].get(floor_id, ())):
                if n not in names:
                    names.append(n)
                    break
    return list(dict.fromkeys(names))


def load_mark_configs(data_dir: Path):
    """读 ConfigMarkGlobal 的 markIconConfig。

    更新后的数据把顶层字段名也混淆了，按“值里有 MarkXxx 键”的结构找。
    """
    p = data_dir / "BinOutput" / "Global" / "Mark" / "ConfigMarkGlobal.json"
    root = load_json(p)
    for value in root.values():
        if isinstance(value, dict) and value and isinstance(next(iter(value.values())), dict):
            keys = list(value)[:50]
            if any(isinstance(k, str) and k.startswith("Mark") for k in keys):
                return value
    return {}


def mark_title(mark_name, mark_configs, text_of_id):
    cfg = mark_configs.get(mark_name) or {}
    for v in cfg.values():
        if isinstance(v, str) and ("TITLE" in v.upper() or v.endswith("_TITLE")):
            t = text_of_id(v)
            if t:
                return t
    return ""


def classify_scene_trans_point(point):
    if point.get("type") == "TOWER":
        return "Goddess"
    if point.get("type") in (None, ""):
        return "TeleportWaypoint"
    # PORTAL 等新类型不在参考 tp.json 的类型词表里，跳过
    return None


def classify_virtual_trans_point(point):
    m = point.get("markIconTypeName") or ""
    if m == "MarkReputation_Natlan":
        return "NatlanObsidianTotemPole"
    if m.startswith("MarkNodKraiOffering_"):
        return "NodKraiMeetingPoint"
    if m == "MarkXJJC":
        return "Novokitezhgrad"
    return "Other"


def build_dungeon_entry_index(dungeon_entry_rows):
    """(sceneId, dungeonEntryId) -> set(DungeonEntryExcelConfigData.type)"""
    idx = defaultdict(set)
    for row in dungeon_entry_rows:
        idx[(row.get("sceneId"), row.get("dungeonEntryId"))].add(row.get("type"))
    return idx


def classify_dungeon_entry(point, scene_id, de_index, point_id=None):
    """返回 tp.json 的 type，未知返回 None。"""
    de = point.get("dungeonEntryType")
    if de == "Tower":
        return "Other"
    if de == "Weekly":
        return "TrounceDomain"
    if point.get("mapVisibility") == "OnUnlocked":
        return "TrounceDomain"

    # 场景点位的 key 就是 DungeonEntryExcelConfigData.dungeonEntryId
    if point_id is not None:
        types = de_index.get((scene_id, point_id)) or set()
        if len(types) == 1:
            t = next(iter(types))
            if t in DUNGEON_ENTRY_TYPE:
                return DUNGEON_ENTRY_TYPE[t]

    # 旧数据里用 titleTextID 的数字后缀去对 dungeonEntryId（新数据已对不上，仅作兜底）
    title = str(point.get("titleTextID") or "")
    suffix = title.rsplit("_", 1)[-1]
    if suffix.isdigit():
        types = de_index.get((scene_id, int(suffix))) or set()
        if len(types) == 1:
            t = next(iter(types))
            if t in DUNGEON_ENTRY_TYPE:
                return DUNGEON_ENTRY_TYPE[t]

    if de == "Daily":
        # 圣遗物本按 dungeonIds 区分；dungeonRandomList 的要靠经验判断
        if point.get("dungeonIds"):
            return "BlessDomain"
        if point.get("dungeonRandomList"):
            # 无法仅从点位字段区分天赋/武器本，留给未解析日志
            return None
    if de is None:
        return "OneTimeDomain"
    return None


def get_rewards(point, dungeon_rows_by_id, reward_preview, display_items, materials, text_of_hash, entry_row=None, reward_rows_by_id=None):
    """尽力从 RewardPreview 取奖励名称；取不到返回 []。"""
    rewards = []
    for did in point.get("dungeonIds") or []:
        row = dungeon_rows_by_id.get(did)
        if not row:
            continue
        pid = row.get("passRewardPreviewID")
        if pid is None:
            continue
        for rp in reward_preview:
            if rp.get("id") != pid:
                continue
            for it in rp.get("previewItems") or []:
                if not it:
                    continue
                iid = it.get("id")
                di = display_items.get(iid)
                if di:
                    nm = text_of_hash(di.get("nameTextMapHash"))
                    if nm and nm not in rewards and nm not in EXCLUDED_REWARDS and nm not in ("冒险阅历", "摩拉", "好感经验"):
                        rewards.append(nm)
                    continue
                ma = materials.get(str(iid))
                if ma:
                    nm = text_of_hash(ma.get("nameTextMapHash"))
                    if nm and nm not in rewards and nm not in EXCLUDED_REWARDS and nm not in ("冒险阅历", "摩拉", "好感经验"):
                        rewards.append(nm)
            break
    if not rewards and entry_row:
        # Daily 随机本没有 dungeonIds，奖励在 DungeonEntryExcelConfigData.descriptionCycleRewardList
        # 里按品质循环，取最高 rankLevel 的一档即可
        candidates = []
        for items in entry_row.get("descriptionCycleRewardList") or []:
            for iid in items:
                ma = materials.get(str(iid))
                if not ma:
                    continue
                nm = text_of_hash(ma.get("nameTextMapHash"))
                if nm and nm not in EXCLUDED_REWARDS:
                    candidates.append((ma.get("rankLevel") or 0, nm))
        if candidates:
            top = max(rank for rank, _ in candidates)
            for rank, nm in candidates:
                if rank == top and nm not in rewards:
                    rewards.append(nm)
    if not rewards and entry_row and reward_rows_by_id:
        reward_id = entry_row.get("IKKAHFCOEBE")
        reward_row = reward_rows_by_id.get(reward_id) if reward_id is not None else None
        for it in (reward_row or {}).get("rewardItemList") or []:
            if not it:
                continue
            iid = it.get("itemId")
            di = display_items.get(iid)
            if di:
                nm = text_of_hash(di.get("nameTextMapHash"))
            else:
                ma = materials.get(str(iid))
                nm = text_of_hash(ma.get("nameTextMapHash")) if ma else ""
            if nm and nm not in rewards and nm not in EXCLUDED_REWARDS and nm not in ("冒险阅历", "摩拉", "好感经验"):
                rewards.append(nm)
    rewards.sort()
    return rewards


def main(argv=None):
    ap = argparse.ArgumentParser(description="Generate better-genshin-impact tp.json from AnimeGameData")
    ap.add_argument("--data-dir", default=str(DEFAULT_DATA_DIR), help="AnimeGameData 根目录")
    ap.add_argument("--out", default=str(DEFAULT_OUTPUT), help="输出 tp.json 路径")
    ap.add_argument("--language", default="CHS")
    ap.add_argument("--version", default=None, help="默认取 data-dir 的 git HEAD")
    args = ap.parse_args(argv)

    data_dir = Path(args.data_dir)
    out_path = Path(args.out)

    texts, text_of_id, text_of_hash = load_text_resolver(data_dir, args.language)
    world_area = load_json(data_dir / "ExcelBinOutput" / "WorldAreaConfigData.json")
    scenes = load_scene_list(data_dir, world_area)
    tribal_totem_names = load_tribal_totem_names(data_dir, text_of_hash, scenes)
    dungeon_entry_rows = load_json(data_dir / "ExcelBinOutput" / "DungeonEntryExcelConfigData.json")
    de_index = build_dungeon_entry_index(dungeon_entry_rows)
    dungeon_entry_by_key = {(r.get("sceneId"), r.get("dungeonEntryId")): r for r in dungeon_entry_rows}
    mark_configs = load_mark_configs(data_dir)
    l1, l2, area2_by_area1 = build_area_lookups(world_area, text_of_hash)
    area_fill = build_area_fill_lookups(data_dir, world_area, text_of_hash, scenes)

    # 区域行，用于 country 的 elementType 兜底
    area_row_lookup = {}
    for row in world_area:
        if row.get("areaType") == "LEVEL_1":
            area_row_lookup[(row.get("sceneID"), row.get("areaID1"))] = row

    dungeon_rows_by_id = {}
    try:
        for d in load_json(data_dir / "ExcelBinOutput" / "DungeonExcelConfigData.json"):
            dungeon_rows_by_id[d.get("id")] = d
    except FileNotFoundError:
        pass
    reward_preview = load_json(data_dir / "ExcelBinOutput" / "RewardPreviewExcelConfigData.json")
    reward_rows_by_id = {r.get("rewardId"): r for r in load_json(data_dir / "ExcelBinOutput" / "RewardExcelConfigData.json")}
    display_items = {d.get("id"): d for d in load_json(data_dir / "ExcelBinOutput" / "DisplayItemExcelConfigData.json")}
    materials = {str(d.get("id")): d for d in load_json(data_dir / "ExcelBinOutput" / "MaterialExcelConfigData.json")}

    version = args.version or get_git_head(data_dir)

    scenes_out = []
    warnings = defaultdict(int)
    type_counts = defaultdict(int)

    for scene_id, map_name, description in scenes:
        raw_points = load_points(data_dir, scene_id)
        if not raw_points:
            warnings[f"missing scene file: scene{scene_id}_point.json"] += 1
            continue

        points_out = []
        for key, p in raw_points.items():
            st = p.get("$type")
            if st == "SceneTransPoint":
                ptype = classify_scene_trans_point(p)
            elif st == "VirtualTransPoint":
                ptype = classify_virtual_trans_point(p)
            elif st == "DungeonEntry":
                ptype = classify_dungeon_entry(p, scene_id, de_index, int(key))
            else:
                ptype = None
            if ptype is None:
                continue

            if int(key) in EXCLUDED_SCENE_POINT_IDS.get(scene_id, set()):
                warnings["excluded scene id"] += 1
                continue

            area_id = p.get("areaId")
            area_row = area_row_lookup.get((scene_id, area_id))
            areas = collect_areas(p, scene_id, area_id, area_row, l1, l2, area2_by_area1)
            if not areas:
                warnings["empty areas"] += 1
                continue
            areas = collect_areas(p, scene_id, area_id, area_row, l1, l2, area2_by_area1, area_fill)

            country = get_country(scene_id, area_id, area_row, l1)

            # name
            name = ""
            if ptype in DOMAIN_TYPES or ptype == "OneTimeDomain" or (ptype == "Other" and st == "DungeonEntry"):
                name = text_of_id(p.get("titleTextID"))
            elif ptype == "TeleportWaypoint":
                name = "传送锚点"
            elif ptype == "Goddess":
                if country == "挪德卡莱":
                    name = "新月神像"
                else:
                    name = "七天神像-" + GODDESS_ELEMENT_NAME.get(country, "")
            else:
                name = mark_title(p.get("markIconTypeName"), mark_configs, text_of_id)
                if not name and ptype == "NatlanObsidianTotemPole":
                    name = tribal_totem_names.get(int(key), "")
                if not name and ptype == "NatlanObsidianTotemPole" and areas:
                    name = "曜石图腾柱·" + areas[-1]

            if not name:
                warnings["empty name"] += 1
                continue

            if ptype == "Other" and name in EXCLUDED_OTHER_NAMES:
                warnings["excluded Other"] += 1
                continue

            if ptype == "OneTimeDomain" and name in EXCLUDED_ONE_TIME_DOMAIN_NAMES:
                warnings["excluded OneTimeDomain"] += 1
                continue

            pos = p.get("pos")
            tpos = p.get("tranPos")
            if not pos or not tpos:
                warnings["missing pos/tranPos"] += 1
                continue

            pt = {
                "id": int(key),
                "type": ptype,
                "name": name,
                "country": country,
                "areas": areas,
                "position": [normalize_number(pos.get("x")), normalize_number(pos.get("y")), normalize_number(pos.get("z"))],
                "tranPosition": [normalize_number(tpos.get("x")), normalize_number(tpos.get("y")), normalize_number(tpos.get("z"))],
            }
            if ptype in DOMAIN_TYPES:
                rw = get_rewards(
                    p, dungeon_rows_by_id, reward_preview, display_items, materials, text_of_hash,
                    dungeon_entry_by_key.get((scene_id, int(key))), reward_rows_by_id,
                )
                if rw:
                    pt["rewards"] = rw

            points_out.append(pt)
            type_counts[ptype] += 1

        points_out.sort(key=lambda x: x["id"])
        scenes_out.append({
            "sceneId": scene_id,
            "mapName": map_name,
            "description": description,
            "points": points_out,
        })

    result = {"language": args.language, "version": version, "data": scenes_out}
    out_path.parent.mkdir(parents=True, exist_ok=True)
    with out_path.open("w", encoding="utf-8") as f:
        json.dump(result, f, indent=2, ensure_ascii=False)
        f.write("\n")

    total = sum(len(s["points"]) for s in scenes_out)
    print(f"tp data written: {out_path}")
    print(f"scenes={len(scenes_out)} points={total} version={version}")
    print("types:", dict(sorted(type_counts.items())))
    if warnings:
        print("WARNINGS:", dict(warnings))
    return 0


if __name__ == "__main__":
    sys.exit(main())
