# kys-py 复刻路线图

> 目标：把 `kys-cpp` 的《金庸群侠传》复刻成 pygame 框架，先做到“素材可换、逻辑可查、内容可改”，再在此基础上做定制化改造。
> 本文以 2026-12-14 的工程状态为基线，所有阶段都给出可验收的标准，避免“感觉差不多了”。

---

## 0. 三个大目标与验收口径

| 编号 | 目标 | 一句话验收 |
|---|---|---|
| **G1** | 用 C++ 版素材基本可玩，≥90% 还原 | 按攻略主线可通关；20 个关键画面像素差 <2%；战斗公式单测全绿；60 FPS |
| **G2** | 素材、剧情、地点、数据全部外露且可编辑 | 改一张图/一条剧情/一个数值，不需要改 Python 代码，不需要重新编译 |
| **G3** | 在 G2 基础上做定制化改造 | 新增角色/武功/剧情/地图/UI 主题，全部通过数据与插件完成 |

“90% 还原”不靠主观判断，用下面五个指标卡：

1. **画面**：20 个 golden checkpoint（标题、主地图 4 个、内景 4 个、菜单 6 个、战斗 6 个），像素差 <2%，或 SSIM >0.97；动画层允许掩膜。
2. **流程**：按攻略 checklist 通关一周目（14 天书、结局触发、隐藏剧情）。
3. **数值**：伤害/成长/命中/资质/轻功/暗器/A* 路径等纯函数单测覆盖，期望值直接取自源码常量。
4. **手感**：菜单响应、走路延迟、战斗节奏与 C++ 版逐帧对齐（±1 帧）。
5. **性能**：1280×720 下稳定 60 FPS；战斗 40 人单位不掉帧。

---

## 1. 现状基线（2026-12-14）

### 已完成

- [已完成] 平台层最小闭环：`Engine`（窗口、1280×720 逻辑分辨率、letterbox 缩放、颜色调制、延迟绘制队列）
- [已完成] 资源层：`TextureManager`（zip/目录、`index.txt`/`index.ka` 偏移、`12_0..12_9` 子帧、WebP/PNG）
- [已完成] 文本层：`Font`（chinese.ttf、逐字缓存、ASCII 半宽、阴影、繁简钩子）、`UIRenderer`（窗口空间绘制保证清晰）
- [已完成] 框架层：`RunNode` 嵌套运行树、事件分发顺序、`Menu/Button/MenuText` 几何导航
- [已完成] 场景层：`Scene/Camera/TileMap/Sprite/ParticleSystem/NinePatch/Panel/Label/ListBox/Dialog`
- [已完成] 资源主题：`Theme` + `theme.json`，支持按组换目录、按组缩放、语义别名、F5 热重载
- [已完成] 第一个游戏场景：`TitleScene`，与 C++ 版像素差 **0.30%**（已到雨滴随机噪声底）
- [已完成] 粒子系统：`ParticleSystem/ParticleExample` 同构移植（numpy 状态、RAIN/FIRE/SNOW/EXPLOSION）
- [已完成] 性能：瓦片烘焙、`blits` 批量绘制、纹理/九宫格/粒子 LUT 缓存、60 FPS 时钟
- [已完成] 对照工具修正：`cap_win.py` 改用 `PrintWindow(PW_CLIENTONLY|RENDERFULLCONTENT)`，稳定抓客户区
- [已完成] 主地图预览：解析 `earth/surface/building.002`，等距投影、图层顺序、建筑排序、逐格行走、碰撞、主角动画（`--map`，62 FPS）
- [已完成] 存档只读：`kys/game/save.py` 直接解压 `save/N.zip` 并用 `sqlite3.deserialize` 读取，`--slot N` 从真实存档坐标启动
- [已完成] 内景：解析 `s1.grp/d1.grp`（84 个子场景 × 6 层 × 64×64 + 200 事件），`--submap 70` 可进入“小蝦米居”，入口/出口在主地图与内景间切换
- [已完成] 对照工具链：`tools/cap_win.py`（抓 C++ 窗口）、`tools/shotdiff.py`（像素差）、`tools/mcp_shot.py`（预留给新构建）
- [已完成] 框架演示：`--demo` 展示瓦片、相机、精灵、粒子、九宫格面板、列表、按钮、调试 HUD

### 已知缺口 / 待修

| 项 | 说明 | 处理阶段 |
|---|---|---|
| 标题雨滴 | 已移植，标题 diff 0.30%（与 C++ 自噪声底相同） | 已完成 |
| 演示帧率 | 已做烘焙/批量/缓存，58–60 FPS；首帧烘焙约 0.4 s | 已完成 |
| 启动耗时 | 实测 `set_mode` 约 3.7–4.6 s，且与 software/opengl/d3d11/d3d12 驱动无关（本机环境问题）；`tools/startup_bench.py` 可复测 | M1.1 |
| 场景缩放 | 已确认：`scene` 640×360 渲染后整幅拉伸到 1280×720 UI，文字在窗口空间绘制；依据 `SDL_RenderTexture(dst=NULL)` 与 `Scene::getPositionOnWindow` 的缩放公式 | 已确认 |
| C++ 版与源码有代差 | exe（2026-08）早于源码（2026-12），文字绘制/UI 尺寸可能不同；以源码为准、exe 只做行为参照 | 全程 |
| MIDI 音乐 | pygame-ce 的 SDL_mixer 在 Windows 可直接加载 MIDI，已放开限制 | 已完成 |
| 输入注入 | `tools/cpp_probe.py` 的 PostMessage/鼠标事件无法稳定送入 C++ 窗口（焦点/raw input），暂作手工对照 | 后续 |
| 繁简转换 | `cc/TSCharacters.txt` 编码未核验，当前测试字符为恒等映射 | M1.3 |
| 存档 | 读写全部 7 表 + `s1/d1` blobs 已通；C++ 双向读档未自动化验证 | M1.4 |
| 剧情 | Cifa 解释器尚未移植 | M1.5 |
| 战斗 | 经典回合制 B0–B5 已完成：统一规则/命令/AI/时间线/结算/快速验收 + 正式 Event battle + 选人菜单 + 半即时 ATB + 33 号叠加；仅其他模式（Hades/Sekiro/RTS/Paper）暂缓 | M1.6/M1.7 |
| 自动化测试 | 目前只有截图对照，无 pytest | M1.1 起持续补 |
| 移植覆盖率 | `tools/port_status.py` 当前 23.6%（8726/37037 行） | 持续跟踪 |
| 主地图预览 | `--map` 可走真实地图，62 FPS；内景 `--submap` 59 FPS；经过事件、内景高度排序未接 | M1.2 |

### 目录约定（新增内容放这里）

```
kys-py/
  main.py                 入口（--theme / --demo / --shot）
  kys/core/               平台层：engine, textures, font, uirenderer, audio, config, theme, events
  kys/framework/          框架层：node, scene, ui, tilemap, sprite, particles
  kys/game/               规则与场景：title, demo，后续 mainscene/subscene/battle/event...
  assets/<theme>/theme.json   资源主题（换美术只改这里）
  tools/                  对照、截图、编码检查、后续数据导出/编辑器
  out/                    截图与差异图
  ROADMAP.md              本文
```

---

## 2. 架构铁律（不遵守就会返工）

1. **四层分离**：`core`（只依赖 pygame）→ `framework`（不 import pygame）→ `game`（规则）→ `assets`（数据/美术）。换底座只改 `core`。
2. **同构移植**：每个 `.py` 顶部标注 `Ported from src/Xxx.cpp @ dac70cb`；函数名、枚举、字段顺序、常量值保持一致，方便与上游 diff。
3. **移植期不做优化**：不合并循环、不改数据结构、不改时序。优化集中在 `core`，玩法层保持“像 C++”。
4. **一切内容数据化**：地图、事件、角色、物品、武功、商店、UI 布局、音频映射，全部外置；代码只保留规则与解释器。
5. **对照驱动**：任何表现层改动，必须能通过 `compare.bat` 或 golden 截图回归。
6. **编码纪律**：所有文本文件 UTF-8（无 BOM）；禁止用 PowerShell `Get-Content/Set-Content` 往返含中文的文件（会按 GBK 解码导致乱码，本项目已踩过一次）。
7. **性能预算**：1280×720 / 60 FPS；单帧瓦片绘制 <4 ms；文本缓存命中率 >95%。

### 2.1 交互路径优先级（重要）

- **G1 只保证一条路径：桌面键盘 + 鼠标。** 所有验收、golden 截图、通关测试都以这条路径为准。
- 其他输入路径（手柄、虚拟摇杆、触屏、鼠标拖拽/滚轮、连续按住的方向键）**只保留接口占位或最小实现，优先级 P3**，不得阻塞主线。
- 新增交互前先确认不破坏键鼠路径；验收清单不包含其他路径。
- 需要多端/手柄时，按 M3.4 单独立项，不在 M1/M2 消耗工期。

### 2.2 文档对齐清单（非战斗，来自 doc/）

| 文档 | 要点 | 当前状态 |
|---|---|---|
| DOS版资源转换和存档格式 | zip 内含 `1.db`+`s1/d1.grp`；松散存档 `N.db`+`allsin/alldef`（槽 0）或 `sN/dN`；优先 zip、可回退；BIG5/`Encode`；S/D 可存 BLOB；S/D 为 16 位 | zip + 松散回退已支持；BIG5/BLOB 待做；S/D 16 位正确 |
| UI绘画顺序 | 文字必须在窗口像素空间绘制；命令队列方案；若用独立 UI 纹理必须输出像素尺寸 | 已对齐；九宫格/UI 图已改为走队列 |
| 新增实验功能（非战斗） | `smooth_walking` 0/33/66/150；`handleFrameStart` 先提交到达再派发输入；菜单取消未完成步；鼠标反算用显示镜头；子场景 view/man 分离；昼夜与局部灯光 | 前四项已完成；view/man 分离、昼夜/灯光待做 |
| 图片资源 | `index.txt` 优先；`n_0..n_9` 子帧；zip 优先；偏移扣除；一组一扩展名；`tile_scale`；`mmap-earth` 预烘焙；`fightframe.txt` | 大部分已实现；`mmap-earth` 已支持；`smap-earth/battle-earth/fightframe.txt` 待做 |
| 架构简介 | RunNode 绘制栈/嵌套 run/事件顺序；`backRun` 常驻节点；`dealEvent2`；`drawAndPresent`；窗口变化扩展 UI；Role/Item 静态表 | RunNode 主体已对齐；常驻节点/脚本动画/UI 扩展待做；静态表已补 `rules.py` |
| 依赖库 | Cifa、iconv、smallpot 视频、yaml-cpp、hanz2piny、OpenCC 词表、asio 联机 | Cifa/iconv/视频/YAML 待做；联机不做 |
| MCP | `--mcp-stdio` 状态/输入/截图，日志走 stderr | 旧 exe 无 MCP；建议在 py 版实现，用于自动化回归 |

**P0 状态**：`smooth_walking`、`handleFrameStart`、菜单取消步、松散存档回退、Role/Item 静态表——已完成。
**P1 状态**：UI 纹理走队列、`mmap-earth`、鼠标反算显示镜头——已完成；`smap-earth/battle-earth`、昼夜/灯光、子场景 view/man 分离——待做。

### 2.3 内容分层与实施顺序（场景 → NPC → 交互 → 剧本）

原则：**先让东西存在且看得见，再让它能被操作，最后才是会说话/有剧情。** 不允许跳过可见性直接写长剧情。

| 层 | 内容 | 数据 | 表现 | 交互 | 当前 |
|---|---|---|---|---|---|
| 1 场景 | 地图/图层/入口/出口 | 已读 | 已渲染 | 入口已接 | 完成 |
| 2 NPC/物件 | 子场景事件层（位置、图、动画帧、碰撞、事件号） | 已读 | **已渲染（深度/动画/护盾无关）** | `Event1/2/3` 已接派发 | 基础完成（M1.2.5） |
| 3 交互 | 朝向、同格/朝向格、Enter、到达触发、物品 API | 已读 | — | 主地图剧情点已通；NPC Enter/到达已通，Event2 API 已留 | 部分 |
| 4 剧本 | 对话、选项、任务、奖励 | 已有 VM | 对话 UI 已通 | 可按 Event ID/触发器绑定；内容仍少 | 部分 |
| 5 系统 | 战斗、商店、经济 | 已读 | 战斗已接；商店脚本入口未接 | 战斗 Host 已接；商店脚本仍占位 | 战斗完成/商店后续 |

补充规则：

- 新内容按“**场景 + NPC 定义 → 交互点 → 剧本**”三步提交；AI 只填数据层，交互层与引擎由我们维护。
- 每层独立验收：**看得见 → 点得到 → 说得通**；上一层的回归通过后才进入下一层。
- 这也是 M1.2 当初只写了“行走/入口”、漏掉 NPC 表现的原因：NPC 呈现被隐含在“事件层”里，没有拆成独立里程碑；现在补为 **M1.2.5**。

---

### 2.4 战斗模式梳理与推荐（经典回合制之外）

| 模式 | 性质 | 依赖 | 成熟度 |
|---|---|---|---|
| 半即时（进度条） | 经典回合制 + ATB 计时，`battle_mode=1` | 复用 `BattleScene` 格子/菜单/动作 | 高（随经典模式完成） |
| 33 号远征队规则 | 格挡/弹反、盾、反击、追加攻击，`expedition33=1` | **叠加在经典或半即时上** | 中（主体已实现，自由瞄准/弱点/破盾未完成） |
| Hades | 即时 ACT | 继承 `BattleSceneAct`，与 Sekiro 共用经典绘制 | 低（实验性，作者已停止深挖） |
| Sekiro | 即时弹反/架势/气绝 | 继承 `BattleSceneAct`，共用绘制 | 低（实验性、偏粗糙） |
| RTS 小队战术 | 框选/命令/即时战术，`battle_mode=4` | 独立 `BattleSceneRTS`，初期复制即时代码 | 低（第一阶段，后续规划中） |
| Paper | 3D 纸片绘制层，`battle_presentation=1` | 可叠加在经典/Hades/Sekiro/主地图 | 实验性，非规则 |

**依赖关系**：`经典 BattleScene → 半即时 → 33 规则（可叠加）`；`BattleSceneAct → Hades / Sekiro / RTS`；Paper 只替换绘制，不决定规则。

**推荐**：主线做 **半即时 + 33 号弹反**。理由：复用最成熟的经典骨架；保留 6 人队伍与 2D 等距战场；弹反窗口契合武侠“见招拆招”；可配置回退经典。RTS 最贴合多人武侠但成熟度最低，放第二阶段；Hades/Sekiro 只做实验/1v1 支线；Paper 作为后续可选的绘制层。

**实现计划**：M1.6a 经典回合制 → M1.6b 半即时（进度条，`Speed/4` 累积、`>1000` 行动、`-1000`）→ M1.6c 33 号叠加（时机窗口、盾、反击、追加、`AttackTwice` 改窗口）。

**快速体验入口**：`python main.py <game> --battle [--battle-mode 0|1]`（0=经典，1=半即时；可用 ini `battle_mode` 默认）。随机队伍自动对战；`M` 切换模式、`1/2/3` 速度、`R` 重开、`Space` 暂停、`Esc` 退出。

---

### 2.5 统一战斗引擎方案（正式战斗 + 快速验收）

**目标**：一套战斗引擎，两个入口——正式战斗接入游戏剧情/存档/奖励；`--battle` 只是同一引擎的“快速验收壳”，不再维护第二套演示逻辑。

**分层**

| 层 | 内容 | 约束 |
|---|---|---|
| L0 数据 | `warfld` 战场、`war.sta`、`fight/fightXXX` + `fightframe.txt`、`eft/eftXXX`、role/magic/item | 全部读真实资源 |
| L1 规则（纯逻辑） | `BattleState`、回合/ATB、移动范围与 A*、武功范围/伤害/状态、AI、胜负/经验 | 不碰渲染；RNG 可注入种子；可 headless 单测 |
| L2 时间线（阻塞动画链） | `ActionPlan → Timeline`：动作 style 帧、命中帧才结算、特效从动作中点开始、死亡 `dead_alpha 255→0` 淡出后才移除 | 下一行动必须等当前 action 播完；对齐原版 `drawAndPresent` |
| L3 视图 | 真实战场/角色帧/`eft` 特效/飘字/横幅/两侧头像血蓝条/战斗菜单/光标 | 只读 State 与 Timeline |
| L4 外壳 | `game`：剧情/Event 触发、选人、经验/掉落、写档；`demo`：`--battle` 随机队伍、自动/手动、速度、seed、调试 | 两个外壳共用 Scene/View/Timeline |

**模块与文件**

```
kys/game/battle/
  data.py      # 战场层、fightframe、eft 帧数、战斗配置
  state.py     # Unit / BattleState / 可注入 RNG
  rules.py     # 回合与 ATB、移动/范围、伤害/状态、AI、结算
  timeline.py  # ActionPlan 逐帧播放（动作/特效/命中/死亡淡出）
  view.py      # 地图/角色/特效/飘字/HUD/菜单绘制
  scene.py     # 正式战斗场景（菜单、光标、选目标）
  demo.py      # --battle 快速验收壳（随机或指定队伍、自动/手动、速度）
  modes/       # classic.py, semi.py, expedition33.py（后续 rts 等）
```

**验收入口**：`python main.py <game> --battle [--battle-mode 0|1] [--battle-map N] [--battle-seed S] [--battle-speed 1|2|4] [--battle-debug]`
键位：`M` 模式、`1/2/3` 速度、`Space` 暂停、`R` 重开、`F` 单帧、`G` 跳过当前动画、`Esc` 退出。手动/自动是同一引擎的两种输入来源，demo 可切手动走正式菜单路径。

**阶段**

| 阶段 | 内容 | 工期 | 验收 |
|---|---|---|---|
| B0 | 时间线补齐：按 `fightframe` 5 段动作选 style、逐帧动作、特效从动作中点播、命中帧出伤害、死亡淡出再移除 | 1–2d | demo 能看到动作/特效/命中/死亡淡出 |
| B1 | 规则层：地形碰撞、移动范围（`calSelectLayer`）、A*、武功范围/伤害/状态、AI、胜负 | 2–3d | headless 固定 seed 单测 + 伤害/移动对照 |
| B2 | 战斗 UI：攻击/武功/物品/等待菜单、光标与目标选择、可手动操作 | 2–3d | demo 可手动打完一场 |
| B3 | 正式接入：Event `battle` 指令、选人、经验/掉落、写档 | 2–3d | 剧情触发战斗并结算回地图 |
| B4 | 半即时 ATB 进入正式/快速战斗（`battle_mode=1`：`Progress += Speed/4`、`>1000` 行动、行动后 `-1000` 并重置行动标记、底部 ATB 条） | 1–2d | 同一战斗经典/半即时可切 |
| B5 | 33 号叠加（格挡窗口、盾、反击、追加、`AttackTwice`） | 2–3d | 弹反/盾/反击在 demo 与正式均可验收 |
| B6 | 可选：RTS（第二阶段）、Hades/Sekiro（实验/支线）、Paper（绘制层） | 另排 | — |

**验收规约**：同一 `--battle-seed` 下 demo 与正式入口必须产生相同 `ActionPlan` 与结算；golden 截图 4 张（动作帧、特效帧、命中飘字、死亡淡出）；pytest 覆盖规则层；`--battle-debug` 显示当前 action/style/frame/effect_frame/pending events。

**当前进度（2026-12-15，B0–B5 已完成）**

- B0/B3.4：`kys/game/battle/timeline.py` + `classic.py` 接入动作帧、特效 `eft`、音效、命中帧飘字、HP/MP 渐变、死亡淡出；动作/特效/音效编号全部来自 `MagicDef/ItemDef`。
- B1/B3.1/B3.2：`model.py/content.py/rng.py/state.py/grid.py/rules.py` 严格移植 C++ 规则与数据；`SaveContentRepository` 读真实存档/`war.sta`/`warfld`，`DictContentRepository` 支持 MOD/测试替换。
- B2/B3.3：`commands.py/ai.py/engine.py` 实现全部菜单行动、范围/效果层、`autoSelect` 评分 AI 与 `BattleSession` 回合状态机；`classic.py` 可手动/自动打完。
- B3 接入：`setup.py` 的 `formal_battle_setup` 按 `BattleInfo` 组队/布阵；`settlement.py` 移植 `calExpGot`（经验分配、升级、修炼秘笈、制药）；`ScriptVM` 的 `battle` 指令接入 `GameScriptHost.battle`（支持 `get_exp/fail_exp`、`win_label/lose_label`），战斗后可写回存档。
- B4 快速验收与半即时 ATB：`random_battle_setup` 固定种子随机编队（不重复角色、保证武学、自带药品/暗器、避开障碍）；`--classic` 支持 `--battle-seed/--battle-speed/--battle-auto/--battle-debug/--battle-scenario`；键位 `T` 自动/手动、`R` 下一随机种子重开、`1/2/3` 速度、`Esc` 退出；HUD 显示种子/回合/编队/模式/速度，`--battle-debug` 显示 timeline 调试信息。`BattleSession(semi_real=True)` 严格按 C++ `updateFrame` 实现半即时 ATB：初始按 `(Progress,ID,X,Y)` 排序、无人在 `Progress > 1000` 时全体 `Progress += Speed/4`、行动后 `Progress -= 1000` 并 `resetRolesAct`，与经典模式共用 Grid/规则/命令/AI/时间线/结算；正式脚本按 `game.battle_mode=1` 进入半即时，`--classic --battle-mode 1` 可快速验收；`classic.py` 增加 C++ 风格底部 ATB 条（`title/202` + `head` 按 `Progress/2` 定位）。
- B3 选人菜单：`team_menu.py` 移植 `TeamMenu` mode1 多选（方向键、Enter/空格切换、A 全选、O 确定）；`GameScriptHost.battle` 在 `AutoTeamMate[0] < 0` 时先选人，再把所选角色 ID 传给 `formal_battle_setup(ally_ids=...)`；`AutoTeamMate` 战斗跳过菜单。
- B5 33 号叠加：`BattleUnit.Sheild`（敌方初始 `Level/10+1`）；`CommandService(expedition33, easy_block)` 与 `Command.timing_success/timing_decided`；`ActionOutcome.blocked/timing_success/counter_magics`。武学与暗器接入 C++ 格挡窗口（`frame_count ± timing_window`，`AttackTwice` 加宽到 12）、E 键时机提示（`title/204/300`，准备/按E键/成功）、格挡成功清伤 + 目标加盾 + 攻击者扣盾/随机武功反击（`calMagicHurt`）、我方时机成功破盾增伤、目标护盾吸收单次伤害、33 模式下 `AttackTwice` 不连击、`ProgressChange` 联动；侧栏显示 `title/201` 护盾图标；配置 `game.expedition33/easy_block`，快速入口支持 `--expedition33/--easy-block`。
- 表现层对标 C++：角色朝向初始化与行动朝向（`setFaceTowardsNearest`/`calTowards`、`calRolePic` 帧布局）、帧缺失时 `AttackTwice/33` 与非 33 的不同 fallback、屏幕震动（`Attack/20` 随机偏移）、命中/受击/死亡淡出、单位头顶 HP 条与 `title/201` 护盾、`title/203` 格挡闪光、`title/204`/`title/300` 时机圆环与按键提示、`blockAnimation`（16 帧闪光 + 8 帧后撤 + 8 帧前冲 + 反击 `eft` 叠加 + `atk10`）与 `attackTimingSuccessAnimation`（6 帧后撤 + 6 帧前冲 + 效果层 `eft` 叠加）、`title/202` 半即时 ATB 条、战斗音乐播放/退出恢复。全部使用 `kys-cpp-4in1/game/resource` 与 `sound` 原版素材。
- 测试：`tests/test_battle_{data,rules,commands,timeline,setup,settlement,semi,expedition33}.py` 与 `tests/test_team_menu.py` 覆盖数据、公式、命令、时间线、随机编队、正式战斗、战果结算、脚本分支、半即时 ATB、选人菜单与 33 号规则。

**需求方确认暂缓（本次不实现）**：B6 其他模式（Hades / Sekiro / RTS / Paper）。

---

## 3. 里程碑 M1：基本可玩（≥90%）

**总验收**：按攻略通关；20 个 checkpoint 达标；战斗公式单测全绿；60 FPS；MOD 目录可直接运行。

### M1.1 平台层补全与性能（6–8 人日）[进行中]

已完成：粒子系统对齐、瓦片烘焙、`blits` 批量绘制、纹理/九宫格/粒子缓存、60 FPS 时钟、对照抓图修正、`--pointer` 输入注入、鼠标移动合并、MIDI/voice 音频、`tools/port_status.py`、加法混合模式、手柄接口占位、`tools/cpp_symbols.py`（23 枚举/73 常量基线）、pytest 6 项。
剩余（均为 P3，不阻塞）：虚拟摇杆、启动耗时、A* 与鼠标寻路（已完成）。

| 任务 | 交付 |
|---|---|
| 粒子系统对齐 | 移植 `ParticleExample/RAIN/FIRE`，标题画面差异降到 <0.2% |
| 瓦片批绘制 | 预缩放缓存（surface+size 为 key）、`convert()`、整层一次 blit、脏矩形可选 |
| 纹理缓存 | 颜色调制结果缓存（id+color），避免每帧 copy；子帧动画按全局 present 计数 |
| 混合模式 | `BLEND_ADD/MOD/MUL` 与预乘 alpha 的差异点清单 + 逐点替换 |
| 音频 | MIDI→OGG 批处理工具；`Audio` 支持 music/sound/voice 三通道与音量 |
| 输入 | 复刻 `GameEventQueue` 的移动合并语义；手柄/虚拟摇杆接口占位 |
| 调试 | F1 HUD（FPS、draw call、缓存命中）、F2 截图、F5 热重载、F6 重载脚本 |
| 测试 | pytest 骨架 + `tools/symbol_parity.py`（C++ 枚举/常量/函数名与 Python 对照） |

**验收**：标题画面 golden diff <0.2%；demo 在 1280×720 稳定 60 FPS。

### M1.2 主地图 / 内景行走（8–12 人日）

进度：`earth/surface/building.002` 解析、等距投影、建筑排序、主角图、逐格行走（66 ms/格、连续行走、八方向朝向）、水深/墙/建筑碰撞、鼠标点击 A* 寻路、读档启动（`--slot`）、`s1/d1.grp` 内景图层与事件、`smap` 内景渲染（`--submap`）、主地图入口检测与内景出口返回均已可用（`--map` 62 FPS，内景 54–59 FPS）；NPC 渲染/碰撞/交互见 M1.2.5（已完成基础层）；待做主地图经过事件、`buildx/buildy`；内景高度偏移尝试后回退（需要按 C++ 的 h<=2 分支逐行复刻）。

| 任务 | 交付 |
|---|---|
| 场景缩放定论 | 用旧 exe 实测 `scene` 640×360 的呈现方式，写进 `Scene` 配置（stretch/native/2x） |
| 地图数据 | `mmap.zip/smap.zip`、`earth.002`、`building/buildx/buildy/surface`、`warfld.grp/idx` 解析 |
| 图层 | 地面层、建筑层、遮挡层、云/天气、昼夜（`DayNightSystem`） |
| 行走 | `Scene` 走路状态机：按键延迟、连续行走、鼠标寻路、A*、朝向、脚步动画 |
| 触发 | 到达/入口/经过事件、场景切换、相机跟随与边界 |
| 验收 | 牛家村→客栈→内景自由行走；4 个地图 checkpoint 达标 |

### M1.2.5 NPC 呈现与交互（3–4 人日）[基础完成]

> 补课项：M1.2 只做了“地图能走、入口能进”，NPC 表现与交互当时被隐含在“事件层”里，没有拆出来。按 2.3 的顺序，先补“看得见”，再补“点得到”。

进度：已实现独立 `kys/game/npc.py`（`NpcStore/NpcRenderer/NpcInteraction`）并接入 `subscene.py`：事件层读取、`CurrentPic/2` 渲染、`BeginPic<EndPic` 动画推进、建筑/主角/NPC/装饰深度排序、`CannotWalk` 碰撞、Enter 触发 `Event1`、到达触发 `Event3`、物品触发 `Event2` API，以及 `StoryManager.on_submap_event`（支持触发器匹配与按事件 ID 查找既有脚本；不新增 Cifa 内容）。无事件字段的纯展示 NPC 可正常渲染。待做：Cifa HostAPI 的 `npc_*` 命令与子场景 UI 使用物品回传 `Event2` 的完整入口。

**原版机制（不破坏，直接沿用）**

- 存储：每个子场景 64×64 的第 4 层（layer 3）是 `EventIndex`，格子 → 0..199 事件槽；每槽 `SubMapEvent` = `CannotWalk, Index, Event1/2/3, CurrentPic, EndPic, BeginPic, PicDelay, X/Y`。
- 定义：NPC 就是“占一个事件槽 + 在 `EventIndex` 层登记格子”；`Event::modifyEvent` 改字段，`setPosition` 把新格子登记进 layer 3（旧格清 -1）。原版没有独立 NPC 表，**Cifa 通过该命令定义/移动 NPC**。
- 渲染：`SubScene::draw` 按深度遍历可见格：地面 → 建筑（含高度）→ 主角（按深度插入）→ **事件图 `CurrentPic / 2`** → 装饰。只要 `EventIndex >= 0` 且 `CurrentPic > 0` 就绘制，**完全不看 Event1/2/3**。
- 交互：`checkEvent1`（Enter/朝向格 → `Event1`）、`checkEvent2`（使用物品 → `Event2`）、`checkEvent3`（到达格 → `Event3`）；`CannotWalk`/建筑决定阻挡。交互与渲染各自独立。
- 动画：`BeginPic < EndPic` 时按 tick 推进 `CurrentPic`，或按 `PicDelay` 取模。

**我们的分层（对应模块，互不依赖）**

- `NpcStore`（定义层）：读写事件槽与 `EventIndex`；API `define/move/set_pic/set_anim/set_block/event_ids`；只碰数据，不绘制。
- `NpcRenderer`（渲染层）：每帧只读 `NpcStore`，按深度绘制 `smap[CurrentPic/2]`；**没有交互也渲染**。
- `NpcInteraction`（交互层）：Enter/朝向、物品、到达三种检查；只读 `Event1/2/3`，调用 StoryVM；不决定是否渲染。
- Cifa HostAPI：`npc_define(...)`、`npc_move(...)`、`npc_pic(...)`、`npc_anim(...)` 映射 `NpcStore`；改动回写 `d1.grp`，保持原格式。
- 规则：**渲染不依赖交互；交互不修改 pic；定义可静态（存档 d1）或运行时（Cifa）**。


| 任务 | 交付 | 验收 |
|---|---|---|
| NPC 数据绑定 | 事件层 `Index` → `SubMapEvent`；`CurrentPic/BeginPic/EndPic/PicDelay`；隐藏/朝向 | 70 号内景出现 NPC |
| NPC 渲染 | 与建筑同深度排序、偏移、停留/行走帧、遮挡 | 主角绕行时遮挡正确 |
| NPC 碰撞 | NPC 所在格阻挡（配合已有 `CannotWalk`） | 不能穿人 |
| 交互-Enter | 面朝 NPC 或同格按 Enter → 触发 `Event1` | 弹出对话 |
| 交互-经过 | 走过/到达触发 `Event2/Event3` | 经过只触发一次 |
| 对话接入 | 走 ScriptVM/Cifa 子集；无脚本时显示占位文本 | 对话可推进并返回 |
| 验收 | 70 号内景看到 NPC、Enter 对话、经过触发各一次 | |

### M1.3 UI 套件完整（10–14 人日）[已完成]


进度：七个面板全部可用——状态 / 物品（使用、丢弃、写档）/ 队伍 / 商店（买入：数量、库存、现有银两、合计、写档；原版 UIShop 只有买入）/ 存档（读写）/ 设置（可改并落盘）/ 按键；`InputBox`、`ConfirmBox` 已入库。键鼠单路径验收通过。

| 任务 | 交付 |
|---|---|
| 状态/物品/队伍/商店/存档/设置/按键设置 | 逐面板移植 `UIStatus/UIItem/TeamMenu/UIShop/UISave/UIConfig/UIKeyConfig` |
| 通用控件 | 文本框、滚动条、分页列表、确认框、输入框（含 IME）、提示条 |
| 繁简 | 核验 `TSCharacters.txt` 编码，补 `SimpleCC` 词表与测试 |
| 验收 | 6 个菜单 checkpoint 达标；键鼠/手柄均可操作 |

### M1.4 数据与存档（8–10 人日）

进度：读档 7 表 + `s1/d1.grp` 已完成；写档覆盖 `base/bag/role/shop/item/magic/submap` 与 `s1/d1` 图层事件，zip 重打包；回环测试通过。待做：C++ 版双向读档的自动化验证、初始数据表整理。

| 任务 | 交付 |
|---|---|
| 类型 | `Types.h` 全量：Role/Item/Magic/SubMapInfo/Shop/Event 等，字段顺序与 C++ 一致 |
| 存档 | `Save/NewSave` SQLite schema 完全一致；双向读档（C++ 存 → py 读，反之亦然） |
| 初始数据 | 初始存档、`warfld`、等级表、特殊物品、随机角色表 |
| 配置 | `kysmod.ini` 全键位解析；默认值以 C++ 代码为准 |
| 验收 | 用 C++ 版存档直接继续游戏；字段级 diff 工具通过 |

### M1.5 剧情与脚本（12–16 人日）

> 按当前决定：M1.5 暂缓，先把 M1.3/M1.4 做完整；恢复时从 Cifa 解释器与 Event 指令集开始。
>
> 依赖关系（按 2.3 顺序）：**M1.2.5 先把 NPC 画出来并可交互**，再把 NPC 的 `Event1/2/3` 绑定到现有 ScriptVM/Cifa 子集，最后才做完整 Cifa 迁移。剧本运行时已完成最小版，但“谁来说话、在哪里说”属于 M1.2.5。

#### 执行方案（已确认）

**9,000 行是运行时，不是剧情**：Cifa 4,599 + Bytecode 3,008 + Event 1,615 + ScriptCifa 503。剧情本身在 `game/script/event-cifa/*.cifa`，是外部数据。

**三层隔离**：`剧情数据(JSON)` → `ScriptVM(命令白名单)` → `HostAPI(版本化)` → 游戏服务（Scene/Save/UI/Battle）。脚本禁止 import 引擎；所有副作用走 HostAPI；状态集中在 `GameState.flags`。

**阶段**：
- S0：Schema、HostAPI、校验器、mock host。
- S1：最小 VM（say/choice/set_flag/if_flag/jump/enter_submap/exit_submap/teleport/give_item/take_item/add_team/remove_team/wait/end）+ 对话/选项 UI + 触发器；跑通“主地图→70 号内景→对话→拿物品→返回”。

**最小闭环已完成（标题→新游戏/读档→主地图→剧情点/交互→内景剧情→落盘→返回）**。

**进度（S0/S1/S2）**：`framework/script.py`（VM，含 battle/open_shop 桩）、`game/script_host.py`（HostAPI + SayBox/ChoiceBox）、`game/story.py`（触发器 + flags/once 持久化到存档 `story.json`）、`data/triggers.json` 与 `data/scripts/base/intro_house.json`（含选项分支）、`tools/validate_content.py`、脚本/存档持久化测试。`--submap 70` 进入即触发对话与选项；S2 之后 flags 与一次性触发器随存档保存。
- S2：flags 入存档、条件/变量、商店/战斗桩。
- S3：AI 批量内容管线（Schema+范例+校验+headless 冒烟+golden 截图）。
- S4：Cifa 兼容（优先 DLL+ctypes，其次纯 Python 移植 + 上游单测）。

**S3/S4 已完成（最小可用）**：	ools/new_quest.py（触发器+脚本模板并自动校验/冒烟）、	ools/validate_content.py（JSON+Cifa 语法）、	ools/smoke_content.py（MockHost 逐脚本执行）；ramework/cifa.py 实现最小 Cifa 子集（数字/字符串/变量/算术比较/if/while/return/宿主函数），
est_spot.cifa 已由它执行，JSON 与 Cifa 脚本共存。

**AI 接手 Cifa 剧情方案**：AI 只写 data/，一次一个事件；输入固定为 HostAPI 函数表 + Cifa 子集语法 + 两个范例；产出 scripts/<pack>/<event>.cifa 与 	riggers.json 条目；必须通过 
ew_quest → validate → smoke → golden(shotdiff) → 人工 diff 四道闸；单脚本建议 ≤200 行、ID 带包名前缀、once 与触发器冲突由校验器检查；禁止 import 引擎，只能用 HostAPI。解释器按需扩展（for/数组/++/--/用户函数/struct），原版脚本逐事件迁移，缺函数先补 HostAPI 映射；语义兜底为 ctypes 编译 cifa DLL。

**内容布局**：`data/triggers.json` + `data/scripts/<pack>/<quest>.json`；触发器按 `(map_type, map_id, cell/区域, enter/pass/interact)` 注册，`once` 与冲突检测；MOD 按 `base → mod` 覆盖。

**内容生产顺序（与 2.3 一致）**：AI 先产出“场景 + NPC 定义”（位置、图、朝向、碰撞、事件号），通过可见性验收后再产出交互点，最后才写剧本；禁止先写长篇对话再补 NPC。

**AI 批量规则**：引擎代码冻结，AI 只改 `data/`；每次生成一个任务；必须通过 schema、引用完整性、headless 冒烟、golden 截图四道闸；人工只审剧情 diff。

| 任务 | 交付 |
|---|---|
| Cifa | 移植 `Cifa.cpp/CifaBytecode.cpp`，用上游 2992 行单测做等价性验证 |
| 事件指令 | `Event.cpp` 50 指令全量；`e_GetValue`/`x50`/全局副作用顺序一致 |
| 剧情流程 | 对话、选项、队伍加入、战斗触发、场景跳转、变量与标记 |
| 验收 | 开场到出村全流程；3 段主线剧情与 C++ 行为一致；脚本零修改可跑 |

### M1.6 经典回合战斗（18–25 人日）

进度：经典回合制已按统一引擎完成：`kys/game/battle/`（模型/内容仓库/纯规则/命令/AI/时间线/正式布阵/战果结算）+ `classic.py` 手动/自动可打完，支持真实西游/战场数据、全部行动、范围预览、特效/飘字/死亡淡出、随机验收入口与固定种子复现。正式 Event `battle` 指令已接入脚本 Host（含 `get_exp/fail_exp` 与胜负分支），战后经验分配、升级、修炼秘笈、制药与存档回写已完成；`--classic` 支持 `--battle-seed/--battle-speed/--battle-auto/--battle-debug/--battle-scenario`；半即时 ATB（`battle_mode=1`）已按 C++ `updateFrame` 接入正式与快速战斗（共用同一套模型/规则/命令/AI/时间线，仅行动调度与 ATB 条不同）；正式战斗选人多选菜单与 33 号叠加（护盾、格挡时机、反击/破盾增伤、暗器联动）已完成。待做：B6 其他战斗模式（Hades / Sekiro / RTS / Paper，暂缓）。

| 任务 | 交付 |
|---|---|
| 战场 | `BattleMap` 地形、遮挡、可走性、相机 |
| 单位 | `BattleSceneAct` 动作、动画帧、朝向、移动、受击、死亡 |
| 菜单 | `BattleMenu` 攻击/武功/物品/等待/逃跑、范围选择、目标选择 |
| 规则 | 伤害/命中/暴击/毒/内伤/暗器/医疗/解毒，全部纯函数 + 单测 |
| AI | 敌方行动选择、寻路、技能选择 |
| 表现 | 武功特效、飘字、屏幕震动、音效、胜负结算、经验升级 |
| 验收 | 10 场代表性战斗（单挑/群战/地形/毒/暗器/BOSS）行为一致 |

### M1.7 其他战斗模式（可选，每种 8–12 人日）

半即时（进度条）、Hades、只狼、RTS、纸片渲染。建议 G1 完成后再做。

### M1.8 收尾与发布（8–12 人日）

攻略通关、MOD 兼容、打包（PyInstaller/Nuitka）、崩溃兜底、日志、性能复测。

**M1 合计：约 60–97 人日（单人全职 3–4.5 个月，AI 辅助可压缩 25–35%）**

---

## 4. 里程碑 M2：内容全部外露、可编辑

**总验收**：换一套美术、改一段剧情、加一个地点、调一个数值，全部不改 Python、不重编译。

### M2.0 数据盘点（5–7 人日）

- 产出《数据源清单》：每个数据当前在 C++ 代码/存档/二进制文件中的位置、格式、依赖。
- 产出《格式说明》：`.002` 地图、`warfld.grp/idx`、`index.ka`、`fightframe.txt`、Cifa 脚本、SQLite 表。
- 复用参考：`gamer/UPedit-kyscpp`（现成的地图编辑器源码）。

### M2.1 资源主题规范 v1（5–7 人日）

- `theme.json` 升级：每组支持 `path/scale/zip/ext/anchor/index`，支持 atlas + JSON 帧表。
- 语义 ID：`ui/panel`、`char/hero_01/idle` 之类，逐步替代数字编号。
- 工具：`tools/scale_index.py`（偏移随缩放同步）、`tools/atlas_pack.py`、主题预览器。
- 验收：把 `head` 换成 2x 新图并重设偏移，游戏布局不变。

### M2.2 数据表外露（8–12 人日）

- 统一为 JSON（可再导出 CSV 给策划）：角色、物品、武功、商店、地图、事件、掉落、成长表。
- `tools/data_export.py`：从 C++ 常量/存档导出初版；`tools/data_validate.py`：schema 校验。
- 运行时热重载 + 冲突检测；MOD 目录覆盖顺序：`base → mod1 → mod2`。
- 验收：改一个物品价格/武功伤害，重启即生效。

### M2.3 剧情与事件外露（12–18 人日）

- Cifa 脚本作为唯一剧情源，提供：语法高亮、跳转图、变量表、单步调试。
- 事件编辑器（先做 Web 版，Tk/Qt 可选）：对话树、条件、奖励、战斗、场景跳转。
- 触发点编辑器：在地图上放置入口/经过/交互事件。
- 验收：不写代码完成一段新支线（对话→战斗→奖励→新地点）。

### M2.4 地图与地点编辑器（10–15 人日）

- 瓦片绘制、图层、遮挡、可行走标记、出入口、事件点、批量替换。
- 自有地图格式 + 导入/导出（兼容 `.002` 或提供转换器）。
- 验收：新做一个内景并接入主地图，全程不碰代码。

### M2.5 工具链与工作流（6–8 人日）

- 资源浏览器、主题切换、存档编辑器、脚本日志、错误面板、MOD 打包器。
- 验收：一个非程序作者能独立完成“换皮 + 加剧情 + 加地图”的 MOD。

### M2.6 校验与 CI（4–6 人日）

- schema/引用完整性检查（事件引用不存在的角色/地图/物品）、数据 diff、自动截图回归。

**M2 合计：约 50–73 人日。可与 M1.4 之后并行。**

---

## 5. 里程碑 M3：定制化改造

**总验收**：在不动框架代码的前提下，做出一个“和原版不一样”的完整版本。

| 子阶段 | 内容 | 人日 |
|---|---|---|
| M3.1 规则插件化 | 伤害/成长/命中/AI/掉落以数据+钩子表达；新增“规则包” | 8–12 |
| M3.2 内容管线 | 新角色/武功/门派/任务/结局；本地化（简繁/多语言） | 8–12 |
| M3.3 表现升级 | 高分辨率素材、分辨率无关 UI、着色器/光照、现代动效、无障碍 | 10–20 |
| M3.4 发布 | 打包、手柄、云存档、Steam/移动端（如需）、崩溃上报 | 6–10 |
| M3.5 平衡与测试 | 自动通关、战斗模拟、数值曲线分析 | 8–12 |

**M3 合计：约 40–66 人日。**

---

## 6. 横切工作（贯穿三个阶段）

1. **对照回归**：每个 checkpoint 一张 C++ golden 图；`compare.bat` 一键跑；差异图入库。
2. **符号对照**：`tools/symbol_parity.py` 抽取 C++ 枚举/常量/函数名，与 Python 做集合比对，防漏写。
3. **单测**：纯函数优先（公式、A*、事件条件、Cifa）；CI 跑 pytest + 截图回归。
4. **性能**：F1 HUD 常驻开发版；每阶段结束跑 60 FPS 基准。
5. **文档**：每个模块一页“输入/输出/依赖”，数据格式单独成册。
6. **编码**：UTF-8 无 BOM；禁止 PowerShell 文本往返；提交前跑 `tools/check_encoding.py`。

---

## 7. 风险登记册

| 风险 | 影响 | 对策 |
|---|---|---|
| exe 与源码版本代差 | 表现/UI 细节对不上 | 源码为准；exe 只做行为参照；关键差异写进文档 |
| Cifa 语义复杂 | 剧情跑不通 | 先移植上游单测；ctypes 包 DLL 作为过渡 |
| 场景 640×360 缩放不明 | 地图比例错 | M1.2 第一件事实测并固化配置 |
| MIDI 无法播放 | 无 BGM | 批转 OGG，保留原文件名映射 |
| 存档 schema 漂移 | 无法互通 | 字段级 diff + 双向读档测试 |
| Python 性能 | 战斗/大地图掉帧 | 平台层缓存/批绘制；必要时 numpy 或 C 扩展 |
| 素材版权 | 不能商用 | 代码 BSD-3 + 附加条款；素材仅自用/替换 |
| 单人周期长 | 半途而废 | 按 M1.1→M1.8 小步交付，每步可玩可验收 |

---

## 8. 排期建议（单人 + AI 辅助）

| 阶段 | 人日 | 日历（全职） | 日历（每周 20h） |
|---|---|---|---|
| M1.1 平台补全 | 6–8 | 1.5 周 | 3 周 |
| M1.2 行走 | 8–12 | 2 周 | 4 周 |
| M1.3 UI | 10–14 | 2.5 周 | 5 周 |
| M1.4 数据/存档 | 8–10 | 2 周 | 4 周 |
| M1.5 剧情/Cifa | 12–16 | 3 周 | 6 周 |
| M1.6 战斗 | 18–25 | 4 周 | 8 周 |
| M1.8 收尾 | 8–12 | 2 周 | 4 周 |
| **M1 合计** | **60–97** | **3–4.5 月** | **7–9 月** |
| M2 | 50–73 | 2.5–3.5 月 | 5–7 月 |
| M3 | 40–66 | 2–3 月 | 4–6 月 |

> 建议节奏：每 2 周一个可运行版本 + 一次对照回归；M1.4 完成后即可开始 M2.1/M2.2 的并行准备。

---

## 9. 未来两周任务清单（可直接开工）

- [x] 移植 `ParticleExample`，标题画面 diff 降到 0.30%（= C++ 自身噪声底）
- [x] 瓦片/纹理缓存与批绘制，demo 回到 60 FPS
- [x] 写 `tools/port_status.py`，当前覆盖率 23.6%；符号常量对照并入后续
- [x] 场景缩放已由源码确认：`scene` 640×360 拉伸到 1280×720，文字窗口空间绘制
- [x] 解析 `mmap.zip/smap.zip` 与 `earth.002`，画出第一张主地图
- [x] `MainScene` 走路状态机（按键延迟、连续行走、朝向、碰撞）
- [x] `MainScene` 鼠标 A* 寻路
- [x] 入口与 `smap` 内景切换（出口返回已通；经过事件待做）
- [x] `M1.2.5` NPC 渲染（事件层 `CurrentPic/BeginPic/EndPic/PicDelay`、深度排序、动画）
- [x] `M1.2.5` NPC 交互（Enter 触发 `Event1`、物品 `Event2` API、到达触发 `Event3`；与渲染分离）
- [ ] `M1.2.5` Cifa `npc_*` HostAPI 与子场景 UI 物品回传 `Event2` 入口（本次不注入 Cifa 内容）
- [x] `Save` SQLite 只读（base/bag/role/item/magic/submap/shop），`--slot` 启动
- [ ] `Types.py` 全量字段映射与写档
- [x] pytest 骨架 + 第一批单测（6 项）
- [x] MIDI 走 SDL_mixer 原生后端，并补 voice 通道
- [ ] `theme.json` 增加 `groups` 示例与 `tools/scale_index.py`
- [x] 经典战斗 B0–B4：统一规则/命令/AI/时间线、正式 Event 战斗、经验/升级/修炼/制药结算、随机验收入口与固定种子
- [x] 半即时 ATB（`battle_mode=1`）接入统一战斗引擎、正式 Event 与 `--classic --battle-mode 1` 验收入口
- [x] 正式战斗选人菜单（`TeamSelectMenu`，`AutoTeamMate` 战斗跳过）
- [x] 33 号叠加：护盾/格挡时机/反击/破盾增伤/暗器联动与 E 键时机提示
- [ ] （暂缓）B6 其他战斗模式（Hades / Sekiro / RTS / Paper）

---

## 10. 附录

### A. `theme.json` 契约（v1）

```json
{
  "name": "mytheme",
  "scale": 2,
  "ui": { "width": 1280, "height": 720 },
  "world": { "width": 1280, "height": 720 },
  "resource_root": "{game}/resource",
  "font": { "main": "fonts/main.ttf", "fallback": "fonts/en.ttf" },
  "groups": {
    "head":  { "path": "art/head",  "scale": 2 },
    "title": { "path": "art/title", "scale": 2, "zip": false }
  },
  "aliases": {
    "ui/panel": ["title", 126],
    "char/hero_01/idle": ["head", 0]
  },
  "audio": { "music/16": "audio/bgm_16.ogg", "sound/atk00": "audio/atk00.wav" }
}
```

约定：组内图片仍按“编号 + `index.txt`/`index.ka` 偏移”组织；`scale` 表示素材相对逻辑尺寸的倍率，偏移与绘制尺寸会自动按 `scale` 折算，逻辑坐标不变。

### B. 数据外露目标格式（M2）

```
data/
  roles.json        items.json        magics.json
  shops.json        maps/*.json       events/*.cifa
  growth.json       drops.json        strings/zh_tw.json
  schema/*.schema.json
mods/<mod>/         # 与 data 同构，按顺序覆盖
```

### C. 提交检查单

1. `python -m py_compile` 全绿
2. `tools/check_encoding.py` 无异常
3. 相关 golden 截图 diff 达标
4. 新增纯函数有单测
5. 文件头保留 `Ported from src/... @ dac70cb`

---

## 11. 剧情/Cifa 接入约定（M1.5 实现规则）

1. **语言层与游戏层隔离**：`kys/framework/cifa.py`、`kys/framework/script.py` 永远不 import `kys.game`；只通过传入的 `host` 对象调用宿主能力，测试可使用 mock host。
2. **剧情管理层只做编排**：`kys/game/story.py` 负责触发器、脚本文件读取、flags/once、Event1/2/3/Enter 绑定；不实现 Cifa 语法，不直接渲染或操作场景内部。
3. **唯一宿主桥接层**：所有脚本对存档、角色、队伍、物品、场景、战斗、商店、UI、音频的访问统一放在 `kys/game/script_host.py`；脚本不得直接改 Save/scene 内部字段。
4. **主干只保留窄钩子**：主干（mainmap/subscene/ui/save）只通过明确的事件钩子调用 `StoryManager`（进入、交互、到达、使用物品等）；主干代码不得 import Cifa 解释器内部。
5. **新增脚本 API 的方式**：优先作为 `GameScriptHost` 方法实现，必要时再由场景/存档暴露稳定公共方法；禁止为剧情向核心算法里散落 `if script` 分支。
6. **剧情数据与素材独立（不依赖原版目录）**：`data/triggers.json`、`data/scripts/`、随仓库提交的 `data/script/event-cifa/*.cifa`（994 个原版 Cifa 脚本）与 `data/resource/talkutf8.txt` 都是数据；运行素材统一置于仓库内 `assets/game/`（`resource/`、`font/`、`cc/`、`config/`、`list/`、`music/`、`sound/`、`voice/`、`save/`、`script/` 后的 lua 文件），`main.py`/`run.bat`/`battle.bat` 默认 `game_dir=assets/game`，外部原版目录仅作为可选显式覆盖；禁止在默认运行路径中依赖外部游戏目录。
7. **不暂缓的与暂缓的**：当前只支持回合制 + 半即时；Hades/Sekiro/RTS/Paper 与 Cifa 全量旧指令可后续专项补，但当前剧情实际使用的 Cifa 语法和 HostAPI 必须逐步覆盖并纳入差分测试。
8. **验证方式**：每个阶段先做语法静态扫描 → mock host 脚本执行 → Python 无头流程 trace → 与 C++ probe/原版对比；新增脚本 API 必须有宿主调用/状态 diff 测试。
9. **差异登记**：C++ 逻辑与触发点必须一致；允许的 Python 平台定制（帧循环/渲染/音频后端等）及尚未完成的差异统一记录在仓库根目录 `PY_DIFFERENCES.md`，禁止用“简易实现/占位”冒充完成；新增定制必须同步更新该文件。
