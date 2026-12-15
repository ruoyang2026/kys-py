# M1.1–M1.5 对标 C++ 修复清单

> 目标：除 Cifa 剧情内容外，系统内核与表现按 `kys-cpp-master/src` 复刻。
> 战斗部分按要求跳过复查；本清单聚焦 M1.1–M1.5 内核、存档、主/子场景、UI、平台层与脚本接口。

## 1. 人物 / 物品 / 成长内核

- [x] 建立统一 `RoleState` / `ItemState` 内核（`kys/game/types.py`），字段与 `Types.h` 对齐
- [x] 删除 `save.py:item_effect()` 与 `ui.py:ItemPanel._use()` 的 6 字段自造逻辑
- [x] 按 `Types.cpp:238 canUseItem`、`:329 useItem`、`:486 equip` 实现 0/1/2/3/4 类物品、条件校验、装备/秘籍换手、成长触发
- [x] 实现 `limit/learnMagic/getFinishedExpForItem/canFinishedItem/getLevelUpExp/canLevelUp/levelUp` 并供 UI/脚本/战斗共用
- [x] `BattleRules` 的物品/成长/升级逻辑委托统一内核，保留可注入 RNG 以对齐 `RandomDouble` 语义
- [x] `StatusPanel` 武学按 `MagicID > 0` 显示、等级为 `MagicLevel/100+1`，并显示修炼秘籍/武器/防具
- [x] 修复装备自比较、`User == 0` 被 `or -1` 误判等边界 bug

## 2. 数据与存档闭环

- [x] `Save` 的 `base/role` 读取按 `NewSave.h` 中文列名映射，不再依赖列顺序；写入同样按列名
- [x] 物品新旧 Schema 统一由 `battle.content.item_from_row` 适配，UI 使用 `ItemDef` / `ItemState`
- [x] 新增 `Save.save_all()`：一次写入 `base/bag/role/item/magic/submap/shop`、`s1/d1.grp`、`story` 与物品 `User`
- [x] 统一主地图、子场景、脚本、剧情 trigger、战后、自动存档的保存入口
- [x] 修复 `script_host.add_team/remove_team` 写死槽位 0；按当前存档槽落盘，队伍移除顺移压缩
- [x] 背包删除/消耗/剧情增减后按 `Event::arrangeBag` 合并、排序、清空空位
- [x] `Save.item_rows` 与 `self.items` 共享同一行引用，NPC/事件层与物品 `User` 修改可回写
- [ ] 松散存档（`N.db + allsin/alldef`）已验证读取；写入 zip 未做自动转换回归
- [ ] `NewSave.cpp::readValues` 对 `item/magic/submap/shop` 纯列名迁移只完成 role/base，其余仍依赖固定列序

## 3. 主地图 / 内景内核

- [x] 主地图加载 `buildx.002/buildy.002`（不除以 2，与 C++ 一致），`isBuilding`/`canWalk` 按 `MainScene.cpp:509/528`
- [x] 主地图 `canWalk` 不再用 `isWater/isWallTile` 自造拦路；仅 `isOutLine || isBuilding`
- [x] `checkEntrance` 改为精确两点匹配、`EntranceCondition`（0；2 且队伍轻功>=70）、进入前 `autoSave` 槽 11
- [x] 补 `key_walk_delay = 20ms`；点击建筑时在建筑范围内搜索入口点
- [x] 子场景 `canWalk` 按 `SubScene.cpp:642`：`isOutLine/isBuilding(0<v<9999)/isWater/isCannotPassEvent/isFall`
- [x] 子场景补 `JumpSubMap/JumpX/JumpY/JumpReturnX/Y` 跳转、`openGameMenu` 中类型 0 物品触发 `Event2`
- [ ] 主地图云/天气/昼夜/局部灯光/建筑遮挡/高度排序细节未逐项对齐，无 golden 回归
- [ ] 子场景灯笼、环境色、高度偏移、`JumpSubMap` 视觉切换与 `Event2` 完整脚本回传仍未做像素级回归
- [ ] Cifa `npc_*` HostAPI 未补齐；现有 `NpcStore/NpcRenderer/NpcInteraction` 分层保留且未注入 Cifa 内容

## 4. M1.3 UI 套件

- [x] `ItemPanel` 改用 `ItemDef/ItemState/can_use_item/use_item/equip`，按类型 0/1/2/3/4 分支，支持目标角色、可使用校验、消耗/丢弃
- [x] `SavePanel` 改为 12 格（00–10 + 自动），写档仅 00–10，读档含自动档，写前 `arrangeBag`
- [x] `ShopPanel` 支持真实商店下标，`script_host.open_shop` 经场景打开 UI；购买扣钱/库存/银两按 shop 数据
- [x] `ConfigPanel` 按 `UIConfig.cpp` 扩为 14 项选项（音量、移动、战斗模式、33、表现、格挡、直接胜利、简繁、手柄、虚拟手柄、时间、高亮、全屏）
- [x] `KeyPanel` 实现 9 键改键/保存/取消，写入 `game.key`；主地图/子场景移动读取该配置
- [x] `TeamMenu` 按 `TeamMenu.cpp` 实现单选/多选、force_main、`canUseItem` 过滤、装备/秘籍隐藏不可用角色、使用中/不能使用标记、全选/确定；`ItemPanel` 确认物品后弹出目标角色选择
- [x] `TeamPanel` 支持 6 槽位选择、与相邻队员换位、Delete 移出非主角、即时持久化
- [x] `ItemPanel` 改为 10 类分类标签 + 7x3 图标网格（21 格分页），按 `UIItem.cpp::getItemDetailType` 分类：剧情/武器/防具/药品/属性/拳掌/御剑/耍刀/特殊/内功
- [x] 物品详情按 `showItemProperty` 分组展示金/紫/青三组：全部增量属性、内力性质、左右互搏、练出武功、全部需求、材料、产出物；指南针显示坐标、使用者头像/名称/正在使用
- [x] `ItemPanel` 支持键盘 7x3 光标移动与分页、分类切换、鼠标点击分类/图标、Enter 使用/装备/修炼、Delete 丢弃
- [ ] `ConfigPanel` 选项文案/顺序依据代码推断，INI 回写格式未做 C++ 字节级比对
- [ ] `KeyPanel` 改键仅接入移动键，战斗 5 键动作映射尚未接全
- [ ] UI 贴图/九宫格/按钮状态/分页/鼠标交互未建 golden 截图

## 5. 平台层与表现

- [x] `Font` 读取 `cc/TSCharacters.txt`（UTF-8 tab 格式）与 `cc/TSPhrases.txt`，先短语后单字做繁转简，简繁默认取配置
- [x] 文字绘制保留 C++ 的 ASCII 半宽/阴影/字号度量逻辑
- [ ] `TextureGroup` 的 `index.txt/index.ka`、混合扩展名、偏移/缩放/子帧加载未逐项对照 C++ 回归
- [ ] `Engine` 颜色/alpha/混合/亮度/缩放未逐项对照 C++，无像素级回归
- [ ] `framework/ui.py` 的 Menu/Button/TextBox/NinePatch 未逐项对照 C++
- [ ] 标题、主地图、内景、菜单、战斗 golden checkpoint 未建立

## 6. M1.5 剧情脚本接口

- [x] `open_shop` 从占位改为打开真实商店 UI
- [x] `battle` 战后通过 `save_all` 全量落盘
- [x] `add_team/remove_team` 修复目标槽位与持久化；`give_item/take_item` 使用统一背包规则
- [x] NPC `Event1/2/3` 派发与渲染保持分离，触发器数据由 `StoryManager` 提供
- [ ] HostAPI 角色/武学/数值查询修改仍可直接改存档 dict，未全部收口到 `RoleState`
- [ ] Cifa 完整解释器与 `Event.cpp` 指令集按后续专项排期，本次未新增 Cifa 剧情内容

## 本次验证

- `python -m pytest -q`：107 passed
- `python tools/check_encoding.py`：通过
- 无头 UI 冒烟：10 个物品分类、7x3 网格、TeamMenu、TeamPanel 绘制通过
- 新增 `tests/test_m1_fixes.py`、`tests/test_ui_item_team.py` 覆盖统一内核、装备换手、升级随机序列、背包整理、全量存档、主地图建筑/入口条件、子场景水/建筑判定、TeamMenu 过滤/多选、ItemPanel 分类/分页/吃药/换装、TeamPanel 换位/移出

## 复核发现：仍未完全遵循原版、需要继续改的项

### 高优先级（行为/流程不一致）
- [ ] 读档流程未闭环：`SubScene.open_ui()` 忽略 `UIOverlay` 返回的读档槽位（0–11）；`MainScene.load_save()` 遇到 `base.InSubMap >= 0` 只打印提示，不按 `UISave::load` 恢复子场景、`SubMapX/SubMapY`
- [ ] `StatusPanel` 仅是简化状态页：缺 C++ `UIStatus` 的完整字段布局、右侧/底部菜单（医疗、解毒、离队、装备武功 1–4、二组武功、装备物品）、装备详细增减属性、Team/Head 切换；当前只补了武学显示与基础装备名
- [ ] `ShopPanel` 未按 `UIShop.cpp` 实现确认购买弹窗（确认/取消）、取消/清空按钮、按键连发节流、购买后 `exitWithResult`；`open_shop(shop_id)` 当前按列表下标取商店，C++ 为 `Save::getShop(id)` 按商店 ID；购买后未即时全量落盘
- [ ] `ConfigPanel` 与 `UIConfig.cpp` 不等价：选项文案/顺序为推断；`GameUtil.config.save()` 用 configparser 回写会小写 key、重排 section、丢注释；`time_mode`/`dynamic_day_night`、手柄、虚拟手柄、左上高亮等选项未真正应用；音量/索引换算只做了近似
- [ ] `ItemPanel` 未实现 C++ 的鼠标拖拽（拖起图标 alpha 128、释放到角色/区域、`dropped_item_` 语义）；额外加入的 Delete 直接丢弃在 C++ `UIItem` 中不存在；鼠标单击即触发使用，与 C++ 的按下/释放与焦点状态同步逻辑不完全一致
- [ ] 物品详情文字标签部分为推断（如“需阳性内力/需阴性内力/需要经验/需要材料/仅限XXX”），需按 C++ 原文逐字核对；`NeedMPType` 等格式与 C++ 可能不一致；`MakeItem` 只显示名称、未保留 C++ 的计数/格式细节
- [ ] 主地图表现未复刻：天气/云层、昼夜/环境色、局部灯光、建筑高度偏移与遮挡排序、水面行船图（`isWater` 后换船图）均未实现或未核对；`MainScene.load_save` 已知子场景入口未实现
- [ ] 子场景表现未复刻：灯笼/环境色/亮度、高度偏移、`JumpSubMap` 新场景完整切换（当前为就地改字段，未 run 新 SubScene）、NPC/事件回写 `s1/d1.grp` 的持久化回归

### 中优先级（内核/存档/平台细节）
- [ ] `Save` 的 `item/magic/submap/shop` 仍按位置/values 解析，未全部改为 `NewSave.cpp::readValues` 列名映射；松散存档只验证读，写回 zip/自动转换路径未验证
- [ ] `Item::MoneyItemID` 仍硬编码 `174`，C++ 支持 `[constant] MoneyItemID/CompassItemID` 配置；当前只有指南针走了配置读取
- [ ] `save_all()` 每次脚本触发/战斗/事件都 `arrangeBag()` 并写全表，C++ 多数修改在内存中、由存档 UI/特定路径统一整理；
- [ ] `KeyPanel` 仅移动键接入主地图/子场景；战斗动作键 `Light/Heavy/Long/Slash/Item` 未接入实际战斗输入；默认 `game.key` 仅 8 个值与 9 键结构需核对
- [ ] `script_host` 仅覆盖 open_shop/battle/add_team/remove_team/give_item/take_item 等少量 API；角色/武学/数值多数仍直接改存档 dict，Cifa `npc_*` HostAPI 未补齐；`battle_debug_win` 直接返回成功未走战斗结算
- [ ] `TeamPanel` 的换位/Delete 移出是额外加的队伍管理交互，C++ `TeamMenu` 本身没有这些操作；C++ 系统 UI 左侧 6 个 Head 的主控角色切换与队伍选择方式当前未照搬
- [ ] `Font` 仅完成繁简词表/短语接入与简繁默认值修正，绘制仍走 `UIRenderer`，未逐项验证 C++ 按字节/字形缓存、阴影、换行、英文宽度；`TextureGroup` 的 `index.txt/index.ka`、混合扩展名、偏移/缩放/子帧加载未逐项回归
- [ ] `Engine` 颜色/alpha/blend/亮度/缩放与 `framework/ui.py` 的 Menu/Button/TextBox/NinePatch 未逐项对照 C++，无 golden 截图/像素回归

### 低优先级（清理/验证）
- [ ] `ui.py` 中旧的 `ItemPanel` 定义仍留在新定义之前（运行时被覆盖，但属死代码，应删除）
- [ ] 标题、主地图、内景、菜单、战斗的 golden checkpoint 回归：本轮先建立无头 UI 冒烟与关键行为测试，像素级 golden 仍待补
- [x] 需要补读档进入子场景、商店确认、配置 INI 保留格式、TeamMenu 与主界面 Head 选择的集成测试（详见 `tests/test_m1_priority.py`）

## 第二轮修复（优先级 1-9）

- [x] 1 读档流程：`MainScene` 支持 `InSubMap>=0` 进入子场景、`SubScene` 菜单读档跳转到目标子场景或退回主地图，并新增 `RESULT_LOADED_MAIN` 同步流程
- [x] 2 `StatusPanel` 按 `UIStatus.cpp` 重写：完整属性/技能/武功/修炼/武器/防具/装备武学/装备物品字段，医疗/解毒/离队/4 个武功位/装备物品/武器/防具/秘籍操作与 TeamMenu/子菜单/固定角色 ItemPanel 弹窗
- [x] 3 `ShopPanel` 按 `UIShop.cpp`：确认购买弹窗、确认/取消/清空按钮、按键连发节流、银两不足提示、购买后退出与全量落盘、按商店下标取店
- [x] 4 `ConfigPanel`：采用 `UIConfig.cpp` 原文标签/选项；确认时统一保存并应用；`Config` 改为保留注释、key 大小写、section 顺序的 INI 回写
- [x] 5 `ItemPanel`：实现鼠标按下拖起、移动、alpha 128 跟随、释放触发目标选择、`dropped_item_id` 语义；移除 C++ 没有的 Delete 丢弃
- [x] 6 主/子场景表现：接入 `DayNightSystem` 环境色/昼夜、局部暖光、CloudGroup、主地图水面船图与休息动画、子场景高度/灯笼近似；`JumpSubMap` 就地切换并触发进入事件
- [x] 7 存档：`item/magic/submap/shop` 按中文列名映射（含旧/新物品 Schema）；松散存档 `N.db + allsin/alldef` 读写与 zip 自动转换；`MoneyItemID` 走 `Rules`/`[constant]`
- [x] 8 输入与脚本：`Light/Heavy/Long/Slash/Item` 接入 classic 战斗菜单/格挡/确认/取消；HostAPI 增加角色数值/武学/装备武学/队伍/物品/银两/地图/子场景/NPC 查询修改
- [x] 9 清理 `ui.py` 旧重复类/未用常量；Engine 补全屏/左上高光标志，RunNode 补虚拟手柄标志；新增 `tests/test_m1_priority.py`
- [x] 剩余项中的系统 UI 左侧 6 个 Head 主控切换已补；壁灯四角方向光/遮挡像素光照已补；TeamPanel 额外交互保留但不再作为系统 UI 入口
- [ ] 仍暂缓/未完成：Hades/Sekiro/RTS/Paper 战斗模式、Cifa 完整解释器与剩余 Event 指令、完整 golden 像素回归（仅完成无头冒烟与 golden 比较工具）

## 第四轮优先项（UI 左侧 Head + 壁灯方向光 + 差异框架）

- [x] 系统 UI 按 `UI.cpp`/`UISystem.cpp` 重构：顶部 3 个标签（狀態/物品/系統，键 1/2/3）；左侧 6 个 `Head` 卡片（头像/等级/HP/MP/体力/中毒/死亡变暗/使用中标记）
- [x] 状态页：左侧 Head 直接选择主控/查看角色，Up/Down 切角色、Enter 进入操作；状态属性随选中 Head 同步
- [x] 物品页：左侧 Head 显示当前物品是否可用/使用中；鼠标悬停或点击 Head 设置 `try_role_id`，确认物品直接作用于该角色（对应 `UIItem::try_role_`），无悬停时弹出 `TeamMenu`
- [x] 系统页按 `UISystem.cpp` 4 项（讀取進度/保存進度/遊戲配置/離開遊戲）与退出确认（我點錯了/離開遊戲/返回開頭）；`SavePanel` 支持读/写 mode 与槽位 1–10/自动档
- [x] 壁灯四角方向光：`SubScene::wall_lantern_colors` 逐字复刻 `Scene::wallLanternColors`（四角采样、沿墙方向、facing、距离平滑、warm 通道补偿）
- [x] 壁灯像素光照：`Engine.render_texture_light` 使用 numpy 按 SDL 对角线三角插值 4 角顶点色，实现 `renderTextureMesh` 语义；支持 `brightness_v` 加色高光 pass 与 `texture_top_left_highlight`
- [x] `renderLanternScene` 语义：`apply_lantern_scene` 按网格顶点颜色与三角插值对场景做暖光/环境色乘法；主地图与子场景接入
- [x] 主/子场景建筑、NPC、装饰、主角使用 `render_texture_light`，墙体按 `isWallTile` 方向决定光照，地面/墙面/角色顺序保持深度排序
- [x] C++ probe / Python trace 差分框架：
  - `kys/core/trace.py` JSONL trace（`KYS_TRACE` 启用），记录 types/save/map/subscene/UI 事件
  - `tools/parity_probe.py` 统一种子用例与外部 C++ probe JSONL 协议（stdin/stdout）
  - `tools/trace_diff.py` 逐事件字段级 diff
  - `tools/golden_check.py` 截图阈值/像素差统计
  - `tests/test_parity.py` + `tests/test_m1_priority.py` 覆盖框架与光照/Head 测试
- [ ] 待补：C++ probe 可执行文件需要 C++ 工具链或加入 kys-cpp 构建工程（当前环境无可用 g++/MSVC，已提供协议与 Python 端）；需在具备工具链环境做一次 C++/Python 字段级差分
- [ ] 待补：完整 golden 截图集合（标题/主地图/室内/6 菜单/商店/战斗）与 C++ 原版逐 checkpoint 验证

## 第四轮验证

- `python -m pytest -q`：125 passed
- `python tools/check_encoding.py`：通过
- 无头 UI 冒烟：UIOverlay/Status/Item/Team/Shop/Config/Key/TeamMenu/ItemModal 绘制通过
- 无头子场景绘制：夜间壁灯/环境光路径通过

## 第五轮：剧情 Cifa 接入（阶段 1，规则已写入 ROADMAP 第 11 节）

- [x] 规则写入 `ROADMAP.md` 第 11 节：framework 与 game 隔离、StoryManager 编排、script_host 唯一桥接、主干窄钩子、剧情数据独立、验证方式
- [x] `framework/cifa.py` 扩展：数组字面量/下标、大小写无关 host 函数、内置 `floor/random/to_string/print/exit`、未定义变量赋值容错、遗留截断脚本容错、step 上限可传
- [x] `StoryManager`：UTF-8/GB18030 编码 fallback；原版 `game/script/event-cifa/{event_id}.cifa/.c` 查找；Event1/2/3 上下文（子场景 ID/事件槽/坐标/物品）传入 Host；`run_cifa_file`
- [x] `GameScriptHost` 增加 Cifa/Event 兼容 HostAPI 与大小写别名：Talk/newTalk/oldTalk、AddItem/AddItemWithoutHint、ModifyEvent、TryBattle/AskBattle/AskJoin/Join/AskRest/Rest、Light/DarkScene、角色属性/武学/队伍/背包/银两/事件层/场景/NPC 等；74 个脚本实际调用函数全部可解析执行
- [x] 原版 994 个 `.cifa` 脚本 dry-run 全部通过；`tests/test_cifa_story_data.py` 覆盖全量脚本 dry-run 与事件脚本查找/执行
- [x] 阶段 2：`Talk/newTalk/oldTalk` 接入 `TalkBox`（`Talk.cpp` 40 半宽换行、每页 4 行、上下位置、头像左右/隐藏样式、语音 ID、分页确认）
- [x] 阶段 2：`LightScene/DarkScene` 接入场景淡入淡出（11 步 alpha clamp(i*25)），headless 下跳过
- [x] 阶段 3：补齐 `callevent/getshop/setshop/runsql/drawrect/drawstring/drawlength/showmessage/menu/subMapViewFromTo/delay/drawmainimage/drawheadimage/askSoftStar` 等 HostAPI；`playAnimation/play2Amination/play3Amination` 支持交互逐帧、headless 收敛到终态；`SubScene.force_man_pic` 接入；`autosave` 更新当前场景坐标
- [x] 阶段 4：新增 `kys/game/event_kdef.py` 旧版 kdef 指令 VM（int16 指令序列、bool 双分支偏移、tryBattle 专用编码、checkHave5Item/50e 分支、常用 OPS 表）；`StoryManager` 在 Cifa 缺失时回退 kdef；原版当前资源无 `kdef.grp/idx`，已用合成指令测试覆盖
- [ ] 后续阶段：转场音效/动画时序像素级核对、C++ probe 差分执行（当前环境无 C++ 工具链）
- [ ] 暂缓：Hades/Sekiro/RTS/Paper 战斗模式

## 第五轮验证

- `python -m pytest -q`：128 passed
- `python tools/check_encoding.py`：通过
- 原版 994 个 Cifa 脚本 dry-run：994/994 通过

## 原版剧情脚本入库

- [x] 将原版 994 个 `event-cifa/*.cifa`（10,614 行，约 616 KB）复制到 `data/script/event-cifa/`，随 Python 项目仓库一起提交
- [x] 将 `talkutf8.txt` 复制到 `data/resource/talkutf8.txt`，供 oldTalk/语音索引使用
- [x] `StoryManager.find_event_cifa()` 优先读取仓库内 `data/script/event-cifa`，找不到时回退游戏目录；`script_host._talk_lines_load()` 同样优先仓库内资源
- [x] `tests/test_cifa_story_data.py` 改为优先对仓库内 994 个脚本做全量 dry-run

## 独立项目素材入库

- [x] 将原版运行素材复制到 `assets/game/`：`resource/`(566 文件)、`font/`(2)、`cc/`(4)、`config/`(1)、`list/`(2)、`music/`(24)、`sound/`(78)、`voice/`(243)、`save/`(11)、`script/` lua(2)
- [x] `main.py` 默认 `game_dir=assets/game`，`run.bat`/`battle.bat` 默认使用仓库内 `assets\game`；外部 `game_dir` 仅作为显式覆盖参数
- [x] 测试默认素材目录改为仓库内 `assets/game`；`pytest 130 passed`，`main.py --shot` 标题/主地图无外部目录启动验证通过
- [x] 新增 `PY_DIFFERENCES.md`：登记已批准的 Python 平台定制、触发点一致性检查表，以及所有尚未达标/禁止以简易实现结案的 API 差异（getkey/draw*/showmessage/menu/对话/动画/镜头/音频/RNG/50e 等）；ROADMAP 第 11 节加入差异登记规则

## 第三轮验证

- `python -m pytest -q`：118 passed
- `python tools/check_encoding.py`：通过
- 无头 UI 冒烟：StatusPanel/ItemPanel/TeamPanel/ShopPanel/ConfigPanel/KeyPanel/TeamMenu/ItemModal 绘制通过
- 新增 `tests/test_m1_priority.py` 覆盖子场景读档、配置保留格式、列名映射、松散存档、MoneyItemID、商店确认购买、状态医疗、HostAPI、改键映射与昼夜公式
