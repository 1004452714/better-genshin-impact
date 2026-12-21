# 说明
 - 文件前身是脚本群内同名文件，在原基础上参考tp.json结构，看箭画靶子写的提取脚本。所以版本更新后可能有会有未知问题，需要人工确认diff。
 - 使用黑名单机制是为了游戏版本更新后，能从diff明显看出新增点位，又不会被旧版本无效数据影响注意力。

## 使用

1. 稀疏 checkout 数据，在BGI项目根目录运行
  
   ```powershell
   git clone --filter=blob:none --sparse https://github.com/DimbreathBot/AnimeGameData.git tools/take-tp-json/AnimeGameData
   cd tools/take-tp-json/AnimeGameData
   git sparse-checkout set --no-cone `
     /BinOutput/Scene/Point /BinOutput/Global/Mark/ConfigMarkGlobal.json `
     /ExcelBinOutput/WorldAreaConfigData.json /ExcelBinOutput/PlaceNameConfigData.json `
     /ExcelBinOutput/MapLayerFloorExcelConfigData.json /ExcelBinOutput/DungeonEntryExcelConfigData.json `
     /ExcelBinOutput/DungeonExcelConfigData.json /ExcelBinOutput/RewardPreviewExcelConfigData.json `
     /ExcelBinOutput/RewardExcelConfigData.json /ExcelBinOutput/DisplayItemExcelConfigData.json `
     /ExcelBinOutput/MaterialExcelConfigData.json /ExcelBinOutput/TribalReputationExcelConfigData.json `
     /TextMap/TextMapCHS.json /TextMap/TextMap_MediumCHS.json
   ```

2. 生成（默认数据目录为脚本同级的 `AnimeGameData/`，默认输出到项目内的 `tp.json`）：

   ```powershell
   python tools/take-tp-json/generate_tp_data.py
   ```


3. 看输出的 `points` / `types` / `WARNINGS`，确认后提交 `tp.json`。

## 规则

**场景**：`SCENES` 里是已确认的 7 个场景（`3 Teyvat`、`5 Enkanomiya`、`6 TheChasm`、`11 SeaOfBygoneEras`、
`101 AncientSacredMountain`、`102 MoonCanon`、`103 TempleOfSpace`）。

**新场景发现**：候选场景来自 `WorldAreaConfigData` 中 `areaType == "LEVEL_1"` 的 `sceneID`（全表仅 13 个），
减去 `EXCLUDED_SCENE_IDS`（活动/测试场景：4、7、9、10、100、51195）后，
不在 `SCENES` 里的会自动生成（`mapName` 临时为 `Scene{id}`、`description` 为 `未知场景 {id}`），
新点位就会出现在 `tp.json` 的 diff 里。人工确认后：要正式支持就把 sceneId 补进 `SCENES`（填正确的
`mapName` / `description`，并同步 C# 侧 `MapTypes` 枚举，否则 `MapTypesExtensions.ParseFromName` 会抛异常）；
不需要就把它加进 `EXCLUDED_SCENE_IDS`。新地图必然会在 `WorldAreaConfigData` 里写 LEVEL_1 区域，
所以不用维护全量 sceneId 名单。

**类型**：`SceneTransPoint` → `Goddess`（`type=TOWER`）/ `TeleportWaypoint`（无 `type`）；
`VirtualTransPoint` → 按 `markIconTypeName` 分到 `NatlanObsidianTotemPole` / `NodKraiMeetingPoint` /
`Novokitezhgrad`，其余 `Other`；`DungeonEntry` → `Weekly`/`OnUnlocked` 为 `TrounceDomain`，
其余按点位 id 查 `DungeonEntryExcelConfigData.type` 映射。

**字段**
- `areas`：L1 必有，之后按 **L2 → PlaceName → MapLayerFloor** 各补一个，最多 3 个，保序去重。
- `rewards`：仅副本类型输出，取不到就不写。来源优先级 `dungeonIds` → `descriptionCycleRewardList` →
  `RewardExcelConfigData`，名称按码点升序。
- `position` / `tranPosition`：整数浮点去掉 `.0`。

**排除**（在脚本常量区维护）
- `EXCLUDED_REWARDS`：不输出的奖励名
- `EXCLUDED_ONE_TIME_DOMAIN_NAMES`：`OneTimeDomain` 名称黑名单
- `EXCLUDED_OTHER_NAMES`：`Other` 名称黑名单
- `EXCLUDED_SCENE_POINT_IDS`：按 `{sceneId: {id}}` 排除点位（id 跨场景会重复，必须带场景）

**兼容**：数据字段名会混淆且随版本变化，脚本按“值命中哪个集合”推断 `areaID2`、楼层 id 等字段，
不写死混淆字段名；版本更新后若 `empty areas` / `empty name` 数量异常，先检查稀疏 checkout 的文件是否齐全。
