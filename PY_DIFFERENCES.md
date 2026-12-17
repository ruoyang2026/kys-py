# Python 版与 C++ 原版差异记录

> 状态说明：本文件记录所有 **Python 平台定制** 与 **尚未完成、禁止以简易实现结案的差异**。
> 原则：触发条件、调用顺序、参数、状态变更必须与 C++ 一致；时序/渲染/音频可做 Python 定制，但必须保持相同语义并记录；不允许把“简化版/占位”当成完成。

## 总原则

1. **触发点与逻辑严格一致**
   - 同一事件脚本、同一条件分支、同一 HostAPI 调用顺序/参数、同一存档/事件层/角色/队伍/背包副作用。
   - 以 JSONL trace（`KYS_TRACE`）和 C++ probe 做字段级 diff。
2. **表现允许 Python 定制，但语义一致**
   - 帧循环可以用 pygame 绘制/时钟实现，但不能跳过中间状态、减少/增加帧、提前返回阻塞函数。
   - 渲染/字体/音频底层允许平台差异；资源、ID 映射、绘制顺序、音量/循环/覆盖规则必须一致。
3. **禁止“简易设计”**
   - 不允许用“直接设置最终状态”“忽略参数”“空实现”替代 C++ 行为。
   - 任何尚未对齐的条目必须列在下面的“未达标/待替换”区，不能勾选完成。

## A. 已确认的 Python 平台适配（允许，记录在案）

| 项目 | C++ 原版 | Python 版适配 | 是否影响触发/逻辑 | 验证方式 |
|---|---|---|---|---|
| 帧时钟/节拍 | `RunNode::present` 约 16.666ms 刷新，`Engine::delay` 让出帧 | `Engine`/`pygame` 事件循环与 `clock` 驱动；逻辑帧序号、调用顺序必须一致 | 否；只改变墙钟耗时 | trace 帧序号、动画帧数、输入脚本回放 |
| 渲染后端 | SDL Renderer / `SDL_RenderGeometry` | pygame Surface + `blit`，`Engine.render_texture_light` 用 numpy 做顶点色三角插值 | 否；像素抗锯齿/缩放可能有阈值差 | draw-call trace + golden PNG 阈值 |
| 光照实现 | `Scene::wallLanternColors` / `renderLanternScene` | 同样的角点公式；`apply_lantern_scene` 改为缓存顶点光照遮罩 + `smoothscale` 双线性采样 + `BLEND_RGB_MULT` | 性能优化；公式一致，插值走双线性而非逐像素三角重心 | 合成光照图 + 截图 diff |
| 昼夜/局部灯光（实验） | C++ master `新增实验功能.md`：时间系统、主角局部灯光、子场景墙面受光 | Python 默认关闭（`game.experimental_lighting` 缺省 0）：跳过 `apply_lantern_scene`、墙砖逐顶点受光与逐精灵光照；设为 1 可恢复 | 否；纯画面表现，不影响行走/碰撞/事件/存档 | 开关对比截图 + 性能测试 |
| 输入事件 | SDL 事件与 `Engine` 按键映射 | pygame 事件，`events.map_key`/`keyconfig.to_event_key` 归一化 | 否；按键语义一致 | 输入脚本回放 |
| 音频后端 | SDL_mixer / MIDI/fluidsynth | `pygame.mixer`；资源 ID/调用顺序/音量/循环语义必须一致 | 否；采样波形不强行要求一致 | host/audio call trace |
| 资源位置 | 原版 `game/` 外部目录 | 资源已 vendoring 到 `assets/game/`，Cifa 在 `data/script/event-cifa/`，优先读仓库 | 否 | 无外部目录启动测试 |
| 脚本文本大小写 | `ScriptCifa::runScript` 对整份脚本 `tolower` 后解析 | Python 保留原始文本大小写，函数名大小写无关查找；对话/Cifa 字符串保持原样 | 可能影响包含英文大小写的文本显示；**待确认是否需完全复刻 C++ lower** | 对比脚本字节/对话文本 |
| 模块隔离 | C++ Event/Script 与 Scene 强耦合 | `framework/cifa.py`、`framework/script.py` 不 import `game`；`StoryManager` 编排；`GameScriptHost` 唯一桥接 | 否 | 隔离规则测试 + mock host |

## B. 未达标/待替换（当前不得称为完全一致，禁止“简化结案”）

### B1. 表现/交互 API

| HostAPI | C++ 依据 | Python 现状 | 必须改成 |
|---|---|---|---|
| `getkey` | `Event.cpp:1308 getEventKey`：输入框阻塞取键，方向键映射 154/156/158/152，其余原键 | 当前返回 `0` | 实现阻塞 `GetKeyBox`，同键码映射与鼠标/取消语义 |
| `drawrect` / `drawstring` | `Event.cpp:1324 drawEventImage`、Event `event_node_` 叠加层 | 立即 `fill_color/draw` + `present`，不参与事件帧叠加生命周期 | 改为 EventOverlay/DrawNode 队列，随事件帧绘制并在事件结束清理 |
| `drawmainimage` / `drawheadimage` | 同上，`DrawNode::Infos` (`mmap/smap/head`) | 立即 `render_texture` + `present` | 同上；注意地图类型（主地图 mmap/子场景 smap） |
| `showmessage` | `Event.cpp` 的 TextBox 等待框：Y/Enter/鼠标左键=1，Esc/右键=0 | 用 `SayBox`，只返回 1，无 Y/右键分支 | 实现独立等待框、准确坐标/尺寸/按键返回值 |
| `AddItem` / `addItemWithNotice` / `showTextNotice` | `Event.cpp:422/57` 居中TextBox显示物品图/名称/数量/提示，阻塞确认 | 加物品后不显示提示（headless 跳过） | 补齐非 headless 的 TextBox 显示、图标/文字布局与阻塞 |
| `menu` | `ScriptCifa.cpp` `MenuText` 在指定 `(x,y)` 显示选项，返回 `run()+1` | 使用 `ChoiceBox`，忽略 `x,y`，返回 `choice+1` | 按坐标/字体/选项布局实现 `MenuText` 等价物；保留返回 1..n |
| `askBattle` / `askJoin` / `askRest` | `Event.cpp:490/549/580` `menu2_` 指定文案与 `MenuText` 位置 | 用通用 `ChoiceBox` 文案“確認/取消” | 对齐原文案、位置、选项/结果语义 |
| `Talk/newTalk/oldTalk` | `Talk.cpp` 4 行分页、40 半宽换行、头像/样式/位置、`talk->run(false)` 阻塞 | `TalkBox` 已按主要布局实现（页/换行/上下/头像样式/语音映射） | 逐项核对头像绘制缩放/偏移、字体度量、`style=2/3/5/4/1/0`、`use_script=0` 分支与精确坐标 |
| `playAnimation` | `Event.cpp:737` 循环 `i=begin; i!=end; i+=inc`，每帧 `setPic+drawAndPresent`，结束设终图 | 已实现近似逐帧循环；需确认是否多一帧终态、与 `drawAndPresent` 统一 | 用固定帧 trace 对比帧数、pics 序列、终态；事件 `-1` 人物强制图同步 |
| `play2Amination` / `play3Amination` | `Event.cpp:1003/1021`；注意 C++ `play3Amination` 的 `e3 = Event(event_index2)` 笔误 | 已做逐帧；`play3` 当前按独立参数实现，未按 C++ 笔误 | 明确选择：严格复刻 C++ 笔误或记录为已批准的 bug-fix 定制；帧序列与 `drawAndPresent` 对齐 |
| `subMapViewFromTo` | `Event.cpp:701` 独立 `SubScene::setViewPosition` + 逐格 `drawAndPresent`，不改 `man_x/man_y` | 当前临时改 `sub_scene.man_x/man_y` 模拟移动，镜头与人物耦合 | SubScene 增加 `view_x_/view_y_` 与 `set_view_position/draw_and_present`，镜头移动不改变人物坐标 |
| `walkFromTo` | `Event.cpp:779` 无平滑时逐格 `tryWalk+setTowards+drawAndPresent`；平滑时 `walkScriptStep` | 当前直接瞬移设置终点/朝向 | 按 C++ 两分支实现逐步帧循环，路径越界/障碍行为一致 |
| `LightScene/DarkScene` | `Scene.cpp:542/559` 11 帧 alpha `clamp(i*25)`，每帧 `drawAndPresent`（含子节点事件/完整 drawAll） | Python 已有 11 步 `scene.draw + fill + present`，未走 `dealEventSelfChilds/drawAll` 与同一帧驱动 | 引入统一 `draw_and_present`，逐帧完整绘制与事件处理，headless 可跳过但 trace 保留帧计划 |
| `runsql` | `Save::runSql` 只接受 update，并处理内存索引映射 | 仅执行 SQLite `update` 后重建部分索引，字段映射/约束未完全验证 | 对齐 C++ `runSql` 的表/字段/类型语义并加测试 |
| `getrole/setrole` 等 cModifier | `ScriptCifa.cpp:11 cModifier` 按 `NewSave` 字段名/name0/offset 读写，支持 int/string/数组字段 | 仅支持部分英文/中文字段映射，未支持 offset 与全部数组字段 | 使用 `NewSave` 字段元数据完整映射（含 offset/name0/string/int），并做读写 roundtrip 测试 |
| `getshop/setshop` | 通过 `cModifier("Shop", ...)` 访问 Shop 全字段 | 仅支持 item/total/price 1..5 基础读取 | 补全全部 Shop 字段/数组/名字与错误索引语义 |
| `instruct_*` (Cifa) | `ScriptCifa.cpp` 中 `REGISTER_CIFA(instruct_N)` 映射旧指令枚举 | `call_function` 对未实现 `instruct_*` 返回 0 | 原版 994 脚本未直接使用；若要完整兼容必须逐个映射到 Event 旧指令 VM，不得留空 |
| `callevent` | `Event::callEvent` 递归执行事件并带当前场景/事件上下文 | 已按 `find_event_cifa` 递归执行；事件上下文传递需与 C++ 一致 | 增加递归深度/上下文/事件返回语义测试 |

### B2. 音频/资源/存档

| 项目 | C++ 依据 | Python 现状 | 必须改成 |
|---|---|---|---|
| `playWave/playASound` | `Audio::playASound(num)` 按资源列表索引播放 wav，`volume_wav` 规则 | `Audio.play_sound(str(id))` 直接按文件查找；映射表/越界/多轨规则可能不同 | 对齐 Audio 初始化资源列表、ID→文件、同时播放轨道/音量规则；记录 audio trace |
| `playVoice` | `Audio::playVoice(voice_id)` 先 `stopWav()`，固定单轨、mp3/wav 查找 | `play_voice` 未停止上一语音，单轨覆盖不完全一致 | 实现单语音轨、停止前一条、mp3/wav fallback、voice id 映射 |
| `playMusic` | `Audio::playMusic` 50ms fade-in、循环、music_positions 续播 | `Audio.play_music` pygame 直接 loop，无 50ms fade/续播表 | 实现 fade-in/续播/循环/音量语义或记录为已批准平台差异 |
| `RandomDouble` | C++ `Random`/`RandomDouble` 随机序列用于脚本/战斗 | `script_host._cifa_random` 和 `_cifa_fight_for_top` 使用 Python `random`；`types` 默认 RNG 也用 Python | 注入同一 RNG 源（C++ 兼容算法）用于差分；默认 Python RNG 记录为平台定制或替换 |
| 资源路径 | 原版 `game/` | 已 vendoring 到 `assets/game/`，默认运行不再依赖原版；`tools/` 对比工具仍可显式指原版 | 保持默认无外部依赖；新增素材必须纳入 `assets/game/` 并更新审计 |
| 存档编码/松散存档 | `SaveSlot/NewSave` | zip/loose 读写、`story.json`/sidecar 已实现；story 字段是 Python 生态扩展 | 记录 `story.json` 为 Python 定制；C++ 兼容存档不应依赖它 |

### B3. Cifa/Event 内核

| 项目 | C++ 依据 | Python 现状 | 必须改成 |
|---|---|---|---|
| 截断脚本容错 | C++ Cifa 对语法错误应报错 | `CifaParser` 在 EOF 自动补 `}`（兼容原版损坏脚本 676.cifa） | 记录为**已批准的兼容性定制**：仅对原版已知截断脚本容错，或改为仅加载时记录错误并跳过 |
| 未声明变量赋值 | C++ Cifa 变量规则 | Python 赋值未定义变量默认按 0 初值 | 记录为平台容错；需确认不掩盖脚本错误（可改为仅对数组等已知场景） |
| 旧版 kdef VM | `Event.cpp` 64 条指令 + `instruct_50e` | 新 `event_kdef.py` 已支持主指令/bool 分支/`tryBattle`/50 分支；50e 仅部分 case 0..5,11 | 原版资源当前无 `kdef.grp/idx`；若要支持旧 mod/旧数据必须补全 `instruct_50e` 与全部边界 |
| 脚本触发/事件上下文 | `Event::callEvent` 设置 `submap_id_/event_index_/item_id_/x_/y_` 并清 talk/event_node | `StoryManager.on_submap_event` 已注入上下文并优先加载仓库 Cifa；`Event1/2/3` 与触发器匹配已有 | 继续对齐 `ModifyEvent`/`OpenSubMap`/`CheckEventID`/Event2 物品回传的字段与当前事件索引语义 |

### B4. 主场景/UI/平台（历史清单未完成项）

| 项目 | C++ 依据 | 现状 | 后续 |
|---|---|---|---|
| 壁灯方向光/遮挡 | `Scene::wallLanternColors`、`SubScene::draw` | 公式/顶点插值/lantern scene 已实现，未做逐像素 C++ golden | 固定场景 checkpoint 截图 diff |
| `TalkBox` 头像/文字精确像素 | `Talk.cpp` | 主要布局已按源码实现，字体/头像渲染偏移需像素核对 | 固定 `Talk` 样例逐帧/逐像素核对 |
| 系统 UI 左侧 6 Head/菜单 | `UI.cpp`/`UISystem.cpp` | Head 选择/状态同步/系统四项/配置已重构；仍缺完整鼠标/按键逐项测试与像素对比 | 补 UI golden 与输入脚本 |
| 天气/云/昼夜/建筑高度细节 | `MainScene/SubScene/Scene` | 云/环境色/开灯近似已接入；部分遮挡/天气细节未逐像素核对 | golden + draw-call diff |
| `Event.cpp` 64 指令全部 50e | `Event.cpp:1348` | `event_kdef.py` 主路径可用，50e 部分 | 补齐并测试所有 case |
| C++ probe 差分 | 需要编译 C++ 探针 | Python trace/diff/golden 框架已有；**当前环境无 MSVC/g++，尚未生成 C++ probe 可执行文件** | 在可用工具链环境编译 probe 后跑全量 Host trace/save diff/golden |

## C. 触发点一致性检查表（每次改动必须保持）

- 事件入口：`SubScene.on_submap_event(kind, event_id, slot, x, y, item_id)` 必须映射 C++ `Event::callEvent` 的 `Event1/2/3` 语义。
- 上下文：`current_submap_id/current_event_index/current_event_x/current_event_y/current_item_id` 在任何脚本调用前设置。
- 调用顺序：`Talk` 阻塞到翻页完成；`Shop` 阻塞到退出；`Battle` 返回胜负后继续；`Light/Dark`、动画在脚本中同步完成再继续后续指令。
- 状态副作用：`ModifyEvent` 字段 `-2/-1` 语义、位置迁移更新 layer3、`Role/Item/Team/Bag/Shop` 修改在保存/脚本后续调用可见。
- 无 UI/headless 测试模式仅跳过绘制/等待，**不得跳过逻辑计算与状态变更**；trace 必须记录相同逻辑事件。

## D. 更新约定

- 每次新增 Python 定制，必须在本文件登记：涉及 API、C++ 源码位置、触发逻辑是否一致、Python 差异、理由、验证方式。
- 禁止把未对齐的实现标成“已复刻”；未完成项必须保留在 B 区并写明替换计划。
- 代码与文档同步提交；相关测试放 `tests/test_cifa_story_data.py`、`tests/test_m1_priority.py`、`tests/test_parity.py` 等。
