"""Classic turn-based battle scene using the shared battle rules/commands/AI."""
from __future__ import annotations

import os
import random
import re

import pygame

from ..core import events
from ..core.config import GameUtil
from ..core.engine import Engine
from ..core.font import Font
from ..core.textures import RenderInfo, TextureManager
from ..framework.scene import Scene
from .battle import (
    ACTION_LABELS,
    ActionKind,
    BattleConstants,
    BattleGrid,
    BattleSession,
    BattleUnit,
    Command,
    DictContentRepository,
    ItemDef,
    MagicDef,
    MemoryInventory,
    RoleDef,
    SaveContentRepository,
    StdRandom,
    random_battle_setup,
    read_battle_field,
)
from .battle.timeline import ActionTimeline, BlockAnimation

WORLD_W, WORLD_H = 640, 360
TW, TH = 18, 9
COORD = 64
MAP_W, MAP_H = COORD * 2 * TW, COORD * 2 * TH
FRAME_MS = 45.0


class ClassicBattle(Scene):
    def __init__(self, map_id: int = 5, seed: int = -1, speed: float = 1.0,
                 auto: bool = False, debug: bool = False, scenario: str | None = None,
                 save=None, content=None, setup=None, battle_info=None,
                 formal: bool = False, fail_exp: bool = False,
                 auto_exit_frames: int = 0, semi_real: bool = False,
                 expedition33: bool = False, easy_block: bool = False):
        super().__init__()
        self.map_id = map_id
        self.semi_real = bool(semi_real)
        self.expedition33 = bool(expedition33)
        self.easy_block = bool(easy_block)
        self.pending_action_command = None
        self.timing_actor = None
        self.timing_frame_count = 0
        self.timing_window = 7
        self.timing_frame = 0
        self.timing_success = False
        self.timing_after_phase = "idle"
        self.block_held = False
        self.initial_seed = int(seed)
        self.seed = int(seed)
        self.speed_mult = max(0.25, float(speed or 1.0))
        self.initial_auto = bool(auto)
        self.debug = bool(debug)
        self.scenario = scenario or ""
        self.external_save = save
        self.external_content = content
        self.forced_setup = setup
        self.battle_info = battle_info
        self.formal = bool(formal)
        self.fail_exp = bool(fail_exp)
        self.auto_exit_frames = int(auto_exit_frames)
        self.settlement = None
        self.settled = False
        self.done_frames = 0
        self.ally_count = 3
        self.enemy_count = 3
        self.save = None
        self.content = None
        self.role_pool: list[RoleDef] = []
        self.field = None
        self.earth = [0] * 4096
        self.building = [0] * 4096
        self.map_surf = None
        self.session: BattleSession | None = None
        self.units: list[BattleUnit] = []
        self.log: list[str] = []
        self.frame_timer = 0.0
        self.last_ticks = 0.0
        self.phase = "idle"
        self.menu_items: list[str] = []
        self.menu_actions: list[ActionKind] = []
        self.menu_index = 0
        self.magic_options = []
        self.magic_index = 0
        self.item_options = []
        self.item_index = 0
        self.pending_kind: ActionKind | None = None
        self.pending_magic = None
        self.pending_item = None
        self.cells: list[tuple[int, int]] = []
        self.cursor = 0
        self.show_status: BattleUnit | None = None
        self.winner = ""
        self.auto_all = False
        self.move_unit: BattleUnit | None = None
        self.move_path: list[tuple[int, int]] = []
        self.move_display_cell: tuple[int, int] | None = None
        self.move_dest = (0, 0)
        self.move_progress = 0.0
        self._move_ai = False
        self.frame_cache: dict[int, list[int]] = {}
        self.eft_cache: dict[int, int] = {}
        self.timeline: ActionTimeline | None = None
        self.block_anim: BlockAnimation | None = None
        self.pending_timeline: ActionTimeline | None = None
        self.after_timeline_phase = "idle"

    def on_entrance(self):
        self.setup_world(WORLD_W, WORLD_H)
        self._load_data()
        if self.formal and self.battle_info is not None:
            try:
                from ..core.audio import Audio

                audio = Audio.get_instance()
                self.prev_music_id = audio.get_current_music()
                audio.play_music(int(self.battle_info.Music))
            except Exception:
                pass
        self._bake_map()
        self._reset()
        self.last_ticks = Engine.get_ticks()
        print(f"[classic] B3.4 动作/特效/飘字/死亡淡出 map={self.map_id}", flush=True)

    def on_exit(self):
        if self.formal and self.prev_music_id >= 0:
            try:
                from ..core.audio import Audio

                Audio.get_instance().play_music(int(self.prev_music_id))
            except Exception:
                pass

    def _load_data(self):
        self.save = self.external_save
        self.content = self.external_content
        self.role_pool = []
        if self.content is None and self.save is not None:
            try:
                self.content = SaveContentRepository(self.save)
            except Exception:
                self.content = None
        if self.content is None:
            try:
                from .save import Save

                save = Save(GameUtil.PATH())
                if save.load(0):
                    self.save = save
                    self.content = SaveContentRepository(save, game_dir=GameUtil.PATH())
            except Exception:
                self.save = None
        try:
            if self.content is not None:
                self.role_pool = [r for r in self.content.all_roles() if r.MaxHP > 0]
        except Exception:
            self.role_pool = []
        if self.content is None:
            constants = BattleConstants.from_game_dir(GameUtil.PATH())
            magic = MagicDef(ID=1, Name="普通攻击", MagicType=1, EffectID=9,
                             SoundID=0, HurtType=0, AttackAreaType=0, NeedMP=10,
                             Attack=(30,) * 10, SelectDistance=(1,) * 10,
                             AttackDistance=(0,) * 10)
            roles = [
                RoleDef(
                    ID=100 + i, Name=f"侠客{i}", HeadID=i % 8,
                    HP=100, MaxHP=100, MP=50, MaxMP=50,
                    Attack=35, Defence=20, Speed=25 + (i * 5) % 35,
                    PhysicalPower=constants.PhysicalPower,
                    Medicine=30, UsePoison=30, Detoxification=30,
                    HiddenWeapon=30,
                    MagicID=(1,) + (-1,) * 9,
                )
                for i in range(16)
            ]
            items = [
                ItemDef(ID=901, Name="金创药", ItemType=3, AddHP=50, AddMP=20),
                ItemDef(ID=902, Name="飞刀", ItemType=4,
                        HiddenWeaponEffectID=15),
            ]
            self.content = DictContentRepository(
                roles=roles, magics=[magic], items=items, constants=constants,
                inventory=MemoryInventory())
        if self.forced_setup is not None and self.forced_setup.field is not None:
            self.field = self.forced_setup.field
        else:
            self.field = self.content.battle_field(self.map_id)
            if self.field is None:
                self.field = read_battle_field(GameUtil.PATH(), self.map_id)
        if self.field is not None:
            self.earth = list(self.field.earth)
            self.building = list(self.field.building)
        else:
            self.earth = [0] * 4096
            self.building = [0] * 4096

    @staticmethod
    def cell_pos(cell):
        x, y = cell
        return ((x - y + COORD) * TW, (x + y) * TH)

    def _bake_map(self):
        surf = pygame.Surface((MAP_W, MAP_H)).convert()
        surf.fill((0, 0, 0))
        eng = Engine.get_instance()
        eng.ensure_assist_texture("cbg", MAP_W, MAP_H)
        eng.set_render_target("cbg")
        eng.fill_color((0, 0, 0, 255), 0, 0, MAP_W, MAP_H)
        tm = TextureManager.get_instance()
        for layer in (self.earth, self.building):
            for y in range(COORD):
                for x in range(COORD):
                    v = int(layer[x + y * COORD]) // 2
                    if v > 0:
                        px, py = self.cell_pos((x, y))
                        tm.render_texture("smap", v, px, py)
        eng.set_render_main_texture()
        self.map_surf = eng.tex_map["cbg"].surf

    def _reset(self):
        if self.forced_setup is not None:
            setup = self.forced_setup
            if self.seed is None or self.seed < 0:
                self.seed = setup.seed
        else:
            if self.seed is None or self.seed < 0:
                self.seed = random.SystemRandom().randrange(1, 0x7FFFFFFF)
            setup = random_battle_setup(
                self.content,
                self.seed,
                scenario=self.scenario or None,
                field_id=self.map_id,
                field=self.field,
            )
        if setup.field is not None:
            self.field = setup.field
        grid = BattleGrid(setup.field, setup.units)
        self.session = BattleSession(self.content, grid,
                                     inventory=setup.inventory,
                                     rng=StdRandom(self.seed),
                                     semi_real=self.semi_real,
                                     expedition33=self.expedition33,
                                     easy_block=self.easy_block)
        self.session.start()
        if setup.auto_allies:
            for unit in self.session.order:
                if unit.Team == 0:
                    unit.Auto = 1
        self.units = self.session.order
        self.ally_count = setup.ally_count
        self.enemy_count = setup.enemy_count
        if self.formal:
            battle_name = self.battle_info.Name if self.battle_info is not None else ""
            self.log = [
                f"战斗 {setup.battle_id} {battle_name} · "
                f"{self.ally_count}v{self.enemy_count} · 经验 {setup.battle_exp}"
            ]
        else:
            self.log = [
                f"随机验收战斗 · 种子 {self.seed} · "
                f"{self.ally_count}v{self.enemy_count} · 地图 {self.map_id}"
            ]
        self.phase = "idle"
        self.menu_items = []
        self.menu_actions = []
        self.menu_index = 0
        self.magic_options = []
        self.item_options = []
        self.pending_kind = None
        self.pending_magic = None
        self.pending_item = None
        self.cells = []
        self.cursor = 0
        self.show_status = None
        self.winner = ""
        self.auto_all = self.initial_auto
        self.move_unit = None
        self.move_path = []
        self.move_display_cell = None
        self.move_progress = 0.0
        self._move_ai = False
        self.timeline = None
        self.block_anim = None
        self.pending_timeline = None
        self.after_timeline_phase = "idle"
        self.settlement = None
        self.settled = False
        self.done_frames = 0
        self.prev_music_id = -1
        self.pending_action_command = None
        self.timing_actor = None
        self.timing_frame_count = 0
        self.timing_window = 7
        self.timing_frame = 0
        self.timing_success = False
        self.timing_after_phase = "idle"
        self.block_held = False

    def _restart(self):
        if self.formal:
            return
        self.seed = (self.seed + 1) & 0x7FFFFFFF
        if self.seed <= 0:
            self.seed = 1
        self._reset()

    def _toggle_auto(self):
        self.auto_all = not self.auto_all
        for unit in self.units:
            if unit.Team == 0:
                unit.Auto = 1 if self.auto_all else 0
        if self.auto_all and self.phase == "menu":
            self.menu_actions = []
            self.menu_items = []
            self.phase = "idle"

    def _append_log(self, messages):
        if not messages:
            return
        self.log.extend(messages)
        self.log = self.log[-8:]

    def _execute_command(self, command: Command, after_phase: str = "idle"):
        if (self.expedition33 and not command.timing_decided
                and command.kind in (ActionKind.MAGIC, ActionKind.HIDDEN_WEAPON)
                and (command.kind == ActionKind.MAGIC or command.actor.Team == 1)):
            self._begin_timing(command, after_phase)
            return None
        return self._run_command(command, after_phase)

    def _run_command(self, command: Command, after_phase: str = "idle"):
        before_units = list(self.units)
        start_values = {id(u): (u.HP, u.MP, u.Poison) for u in before_units}
        positions = {id(u): (u.X, u.Y) for u in before_units}
        actor = command.actor
        outcome = self.session.execute(command)
        self._append_log(outcome.messages)
        if outcome.cancelled:
            return outcome
        needs_timeline = command.kind in (
            ActionKind.MAGIC, ActionKind.USE_POISON, ActionKind.DETOXIFICATION,
            ActionKind.MEDICINE, ActionKind.HIDDEN_WEAPON, ActionKind.DRUG)
        if needs_timeline:
            if id(actor) not in start_values:
                start_values[id(actor)] = (actor.HP, actor.MP, actor.Poison)
                positions[id(actor)] = (actor.X, actor.Y)
            timeline = ActionTimeline(
                outcome,
                self._frame_counts(actor.HeadID),
                self._eft_count(outcome.effect_id),
                int(actor.FaceTowards),
                start_values,
                positions,
                expedition33=self.expedition33,
                rng=self.session.rules.rng,
                shake=(actor.Attack // 20 if command.kind == ActionKind.MAGIC else 0),
            )
            block_mode = None
            if self.expedition33:
                if outcome.blocked and outcome.blocked_roles:
                    block_mode = "block"
                elif (outcome.timing_success and actor.Team == 0
                      and command.kind == ActionKind.MAGIC
                      and outcome.kind == ActionKind.MAGIC):
                    magic = self.content.magic(command.magic_id)
                    if magic is not None and magic.HurtType == 0:
                        block_mode = "perfect"
            if block_mode is not None:
                self.pending_timeline = timeline
                self.timeline = None
                self.block_anim = BlockAnimation(
                    outcome,
                    lambda unit: self._frame_counts(unit.HeadID),
                    self._eft_count, positions, mode=block_mode)
                self._play_sounds(self.block_anim.take_sounds())
                self.after_timeline_phase = after_phase
                self.phase = "block_anim"
            else:
                self.timeline = timeline
                self.after_timeline_phase = after_phase
                self.phase = "timeline"
        else:
            if self.session.finished:
                self._finish_battle()
            else:
                self.phase = after_phase
        return outcome

    def _begin_timing(self, command: Command, after_phase: str):
        actor = command.actor
        counts = self._frame_counts(actor.HeadID)
        requested = 0
        magic = None
        if command.kind == ActionKind.MAGIC:
            magic = self.content.magic(command.magic_id)
            if magic is not None:
                requested = magic.MagicType
        if 0 <= requested < 5 and counts[requested] > 0:
            style = requested
        else:
            style = next((i for i in range(5) if counts[i] > 0), 0)
        frame_count = counts[style] if counts[style] > 0 else 1
        wider = False
        if actor.Team == 0:
            if command.kind == ActionKind.MAGIC and actor.AttackTwice > 0:
                wider = True
        else:
            targets = []
            if command.kind == ActionKind.MAGIC and magic is not None:
                self.session.commands.effect_layer_for_magic(
                    actor, command.action_x, command.action_y, magic)
                targets = [u for u in self.session.grid.units
                           if u.Team != actor.Team and u.HP > 0
                           and self.session.grid.have_effect(u.X, u.Y)]
            elif command.kind == ActionKind.HIDDEN_WEAPON:
                target = self.session.grid.role_at(command.action_x, command.action_y)
                if target is not None and target.Team != actor.Team:
                    targets = [target]
            wider = any(u.AttackTwice > 0 for u in targets)
        self.pending_action_command = command
        self.timing_actor = actor
        self.timing_frame_count = frame_count
        self.timing_window = 12 if wider else 7
        self.timing_frame = 0
        self.timing_success = False
        self.timing_after_phase = after_phase
        self.block_held = False
        self.phase = "timing"

    def _finish_timing(self, success: bool):
        command = self.pending_action_command
        after = self.timing_after_phase
        self.pending_action_command = None
        self.timing_actor = None
        if command is None:
            self.phase = after
            return
        command.timing_success = bool(success)
        command.timing_decided = True
        if success:
            self._play_sounds(["atk10"])
        self._run_command(command, after)

    def _step_timing(self):
        if self.pending_action_command is None:
            self.phase = self.timing_after_phase
            return
        frame_count = max(1, self.timing_frame_count)
        low = max(0, frame_count - self.timing_window)
        high = frame_count + self.timing_window
        frame = self.timing_frame
        if not self.timing_success and self.easy_block and low <= frame <= high:
            self.timing_success = True
        if self.timing_success:
            self._finish_timing(True)
            return
        if frame >= high:
            self._finish_timing(False)
            return
        self.timing_frame += 1

    def _finish_battle(self):
        if self.phase == "done":
            return
        self.winner = self.session.winner or "战斗结束"
        if self.formal and not self.settled:
            self._settle_formal()
        messages = [self.winner]
        if self.settlement is not None:
            messages.extend(self.settlement.messages)
        self._append_log(messages)
        self.phase = "done"
        self.timeline = None
        self.block_anim = None
        self.pending_timeline = None
        self.move_unit = None
        self.move_path = []
        self.move_display_cell = None
        if self.formal:
            self.result_ = self.session.result
        self.done_frames = 0

    def _settle_formal(self):
        from .battle import settle_battle, sync_units_to_save

        battle_exp = self.battle_info.Exp if self.battle_info is not None else 0
        self.settlement = settle_battle(self.session, int(battle_exp), self.fail_exp)
        sync_units_to_save(self.external_save, self.session.friends)
        refresh = getattr(self.content, "refresh", None)
        if callable(refresh):
            refresh()
        self.settled = True

    def _play_sounds(self, sounds):
        if not sounds:
            return
        try:
            from ..core.audio import Audio

            audio = Audio.get_instance()
            for name in sounds:
                audio.play_sound(name)
        except Exception:
            pass

    def _step_timeline(self):
        if self.timeline is None:
            self.phase = self.after_timeline_phase
            return
        done = self.timeline.tick()
        self._play_sounds(self.timeline.take_sounds())
        if done:
            self.timeline = None
            if self.session.finished:
                self._finish_battle()
            else:
                self.phase = self.after_timeline_phase

    def _step_block_anim(self):
        if self.block_anim is None:
            self.phase = "timeline" if self.timeline is not None else self.after_timeline_phase
            return
        done = self.block_anim.tick()
        self._play_sounds(self.block_anim.take_sounds())
        if done:
            self.block_anim = None
            self.timeline = self.pending_timeline
            self.pending_timeline = None
            if self.timeline is not None:
                self.phase = "timeline"
            elif self.session.finished:
                self._finish_battle()
            else:
                self.phase = self.after_timeline_phase

    def _open_menu(self, unit: BattleUnit):
        self.menu_actions = self.session.commands.available_actions(unit)
        self.menu_items = [ACTION_LABELS[k] for k in self.menu_actions]
        self.menu_index = 0
        self.phase = "menu"

    def _begin_turn(self):
        if self.session.finished:
            self._finish_battle()
            return
        if self.session.semi_real:
            unit = self.session.advance_atb()
            if unit is None:
                return
        else:
            unit = self.session.acting
            if unit is None:
                self._finish_battle()
                return
        is_auto = unit.Team == 1 or unit.Auto != 0 or self.auto_all
        if is_auto:
            command = self.session.ai_command(unit)
            if command is None:
                self.phase = "idle"
                return
            if command.kind == ActionKind.MOVE:
                if not self._start_move(unit, command.move_x, command.move_y, True):
                    self._execute_command(Command(ActionKind.REST, unit), "idle")
            else:
                self._execute_command(command, "idle")
        else:
            self._open_menu(unit)

    def _select_cells(self, unit: BattleUnit, kind: ActionKind):
        grid = self.session.grid
        if kind == ActionKind.MOVE:
            cells = [(x, y) for y in range(64) for x in range(64)
                     if grid.can_select(x, y) and (x, y) != (unit.X, unit.Y)]
        else:
            cells = [(x, y) for y in range(64) for x in range(64)
                     if grid.can_select(x, y)]
        cells.sort(key=lambda c: (-grid.select_layer.data(c[0], c[1]), c[1], c[0]))
        return cells

    def _choose_menu(self):
        unit = self.session.acting
        if unit is None or not self.menu_actions:
            self.phase = "idle"
            return
        kind = self.menu_actions[self.menu_index]
        cmds = self.session.commands
        if kind == ActionKind.MOVE:
            cmds.fill_select_layer(unit, kind)
            self.cells = self._select_cells(unit, kind)
            if not self.cells:
                self._append_log(["无可移动位置"])
                self.phase = "menu"
                return
            self.cursor = 0
            self.phase = "move"
        elif kind == ActionKind.MAGIC:
            self.magic_options = cmds.magic_options(unit)
            if not self.magic_options:
                self._append_log(["没有可用武学"])
                self.phase = "menu"
                return
            self.magic_index = 0
            self.phase = "magic_menu"
        elif kind in (ActionKind.USE_POISON, ActionKind.DETOXIFICATION,
                      ActionKind.MEDICINE):
            cmds.fill_select_layer(unit, kind)
            self.cells = self._select_cells(unit, kind)
            if not self.cells:
                self._append_log(["没有可选目标"])
                self.phase = "menu"
                return
            self.pending_kind = kind
            self.pending_magic = None
            self.pending_item = None
            self.cursor = 0
            self.phase = "target"
        elif kind == ActionKind.HIDDEN_WEAPON:
            self.item_options = cmds.available_items(unit, 4)
            if not self.item_options:
                self._append_log(["没有可用暗器"])
                self.phase = "menu"
                return
            self.pending_kind = kind
            self.pending_magic = None
            self.pending_item = None
            self.item_index = 0
            self.phase = "item_menu"
        elif kind == ActionKind.DRUG:
            self.item_options = cmds.available_items(unit, 3)
            if not self.item_options:
                self._append_log(["没有可用药品"])
                self.phase = "menu"
                return
            self.pending_kind = kind
            self.pending_magic = None
            self.pending_item = None
            self.item_index = 0
            self.phase = "item_menu"
        elif kind == ActionKind.STATUS:
            self.show_status = unit
        elif kind == ActionKind.AUTO:
            self.auto_all = True
            self._execute_command(Command(ActionKind.AUTO, unit), "idle")
        elif kind == ActionKind.REST:
            self._execute_command(Command(ActionKind.REST, unit), "idle")

    def _choose_magic(self):
        unit = self.session.acting
        if unit is None or not self.magic_options:
            self.phase = "menu"
            return
        _, magic = self.magic_options[self.magic_index]
        self.pending_kind = ActionKind.MAGIC
        self.pending_magic = magic
        self.pending_item = None
        self.session.commands.fill_select_layer(unit, ActionKind.MAGIC, magic)
        self.cells = self._select_cells(unit, ActionKind.MAGIC)
        if not self.cells:
            self._append_log(["没有可选目标"])
            self.phase = "magic_menu"
            return
        self.cursor = 0
        self.phase = "target"

    def _choose_item(self):
        unit = self.session.acting
        if unit is None or not self.item_options:
            self.phase = "menu"
            return
        item = self.item_options[self.item_index]
        if self.pending_kind == ActionKind.DRUG:
            self.pending_kind = None
            self._execute_command(Command(ActionKind.DRUG, unit, item_id=item.ID), "idle")
            return
        self.pending_item = item
        self.session.commands.fill_select_layer(unit, ActionKind.HIDDEN_WEAPON)
        self.cells = self._select_cells(unit, ActionKind.HIDDEN_WEAPON)
        if not self.cells:
            self._append_log(["没有可选目标"])
            self.phase = "menu"
            return
        self.cursor = 0
        self.phase = "target"

    def _confirm_target(self):
        unit = self.session.acting
        if unit is None or not self.cells:
            self.phase = "menu"
            return
        x, y = self.cells[self.cursor]
        kind = self.pending_kind
        if kind == ActionKind.MAGIC:
            command = Command(kind, unit, magic_id=self.pending_magic.ID,
                              action_x=x, action_y=y)
        elif kind == ActionKind.HIDDEN_WEAPON:
            command = Command(kind, unit, item_id=self.pending_item.ID,
                              action_x=x, action_y=y)
        else:
            command = Command(kind, unit, action_x=x, action_y=y)
        self.pending_kind = None
        self.pending_magic = None
        self.pending_item = None
        self.cells = []
        self._execute_command(command, "idle")

    def _confirm_move(self):
        unit = self.session.acting
        if unit is None or not self.cells:
            self.phase = "menu"
            return
        x, y = self.cells[self.cursor]
        if not self._start_move(unit, x, y, False):
            self.phase = "menu"

    def _start_move(self, unit: BattleUnit, x: int, y: int, ai_continue: bool) -> bool:
        path = self.session.commands.preview_move_path(unit, x, y)
        if path is None:
            self._append_log(["无法移动到该位置"])
            return False
        self.move_unit = unit
        self.move_path = list(path)
        self.move_display_cell = (unit.X, unit.Y)
        self.move_dest = (x, y)
        self.move_progress = 0.0
        self._move_ai = ai_continue
        if not self.move_path:
            self._finish_move()
        else:
            self.phase = "move_anim"
        return True

    def _finish_move(self):
        unit = self.move_unit
        dest = self.move_dest
        ai_continue = self._move_ai
        self.move_unit = None
        self.move_path = []
        self.move_display_cell = None
        self.move_progress = 0.0
        outcome = self._execute_command(
            Command(ActionKind.MOVE, unit, move_x=dest[0], move_y=dest[1]), "idle")
        if self.session.finished or self.phase == "timeline":
            return
        if outcome.cancelled:
            self.phase = "menu" if not ai_continue else "idle"
            return
        if ai_continue or self.session.semi_real:
            self.phase = "idle"
        else:
            self._open_menu(unit)

    def _step_move(self):
        if self.move_unit is None or not self.move_path:
            self._finish_move()
            return
        self.move_progress += 1.0
        if self.move_progress >= 3.0:
            self.move_progress = 0.0
            nxt = self.move_path.pop(0)
            self.move_display_cell = nxt
            if not self.move_path:
                self._finish_move()

    # ---------------- timeline ----------------
    def update_frame(self):
        eng = Engine.get_instance()
        now = eng.get_ticks()
        dt = min(100.0, now - self.last_ticks)
        self.last_ticks = now
        self.frame_timer += dt * self.speed_mult
        steps = 0
        while self.frame_timer >= FRAME_MS and steps < 8:
            self.frame_timer -= FRAME_MS
            self._step_frame(now)
            steps += 1

    def _step_frame(self, now: float):
        if self.winner:
            if (self.formal and self.auto_exit_frames > 0
                    and self.phase == "done"):
                self.done_frames += 1
                if self.done_frames >= self.auto_exit_frames:
                    self.exit_with_result(self.session.result if self.session else -1)
            return
        if self.session is None:
            return
        if self.phase == "timing":
            self._step_timing()
            return
        if self.phase == "block_anim":
            self._step_block_anim()
            return
        if self.phase == "timeline":
            self._step_timeline()
            return
        if self.session.finished:
            self._finish_battle()
            return
        if self.phase == "move_anim":
            self._step_move()
            return
        if self.phase == "idle":
            self._begin_turn()

    # ---------------- input ----------------
    @staticmethod
    def _action_keys():
        from .keyconfig import load_keys, to_event_key

        cfg = load_keys()
        return {
            "Light": to_event_key(cfg.Light),
            "Heavy": to_event_key(cfg.Heavy),
            "Long": to_event_key(cfg.Long),
            "Slash": to_event_key(cfg.Slash),
            "Item": to_event_key(cfg.Item),
        }

    def deal_event(self, e):
        keys = self._action_keys()
        block_keys = (ord("e"), keys["Light"], keys["Slash"])
        confirm_keys = (events.K_RETURN, events.K_SPACE, keys["Light"], keys["Slash"])
        cancel_keys = (events.K_ESCAPE, keys["Heavy"])
        if e.type == events.EVENT_KEY_UP:
            if e.key in block_keys:
                self.block_held = False
            return
        if e.type != events.EVENT_KEY_DOWN:
            return
        if self.show_status is not None:
            self.show_status = None
            return
        if self.phase == "timing":
            if e.key in block_keys:
                if not self.block_held:
                    self.block_held = True
                    frame_count = max(1, self.timing_frame_count)
                    low = max(0, frame_count - self.timing_window)
                    high = frame_count + self.timing_window
                    if low <= self.timing_frame <= high:
                        self.timing_success = True
                return
            if e.key == events.K_ESCAPE:
                self.pending_action_command = None
                self.timing_actor = None
                if self.formal:
                    self.set_exit(True)
                else:
                    self.set_exit(True)
                    Engine.get_instance().stop = True
            return
        if self.phase in ("timeline", "block_anim"):
            return
        if self.winner:
            if self.formal:
                if e.key in cancel_keys or e.key in confirm_keys:
                    self.set_exit(True)
                return
            if e.key == ord("r"):
                self._restart()
            elif e.key == events.K_ESCAPE:
                self.set_exit(True)
                Engine.get_instance().stop = True
            return
        if e.key == ord("r"):
            if not self.formal:
                self._restart()
            return
        if e.key == ord("t"):
            self._toggle_auto()
            return
        if e.key in (ord("1"), ord("2"), ord("3")):
            self.speed_mult = {ord("1"): 1.0, ord("2"): 2.0, ord("3"): 4.0}[e.key]
            return
        if e.key in cancel_keys:
            if self.phase in ("menu", "move", "magic_menu", "item_menu", "target"):
                if self.phase == "menu":
                    self.set_exit(True)
                    if not self.formal:
                        Engine.get_instance().stop = True
                elif self.phase == "magic_menu":
                    self.phase = "menu"
                elif self.phase == "target" and self.pending_kind == ActionKind.MAGIC:
                    self.pending_kind = None
                    self.pending_magic = None
                    self.phase = "magic_menu"
                else:
                    self.pending_kind = None
                    self.pending_magic = None
                    self.pending_item = None
                    self.cells = []
                    self.phase = "menu"
            return
        if self.phase == "menu":
            if e.key == events.K_UP or e.key == keys["Long"]:
                self.menu_index = (self.menu_index - 1) % len(self.menu_items)
            elif e.key == events.K_DOWN or e.key == keys["Heavy"]:
                self.menu_index = (self.menu_index + 1) % len(self.menu_items)
            elif e.key in confirm_keys:
                self._choose_menu()
            elif e.key == keys["Item"]:
                for i, kind in enumerate(self.menu_actions):
                    if kind in (ActionKind.DRUG, ActionKind.HIDDEN_WEAPON):
                        self.menu_index = i
                        self._choose_menu()
                        break
        elif self.phase == "magic_menu":
            if e.key == events.K_UP or e.key == keys["Long"]:
                self.magic_index = (self.magic_index - 1) % len(self.magic_options)
            elif e.key == events.K_DOWN or e.key == keys["Heavy"]:
                self.magic_index = (self.magic_index + 1) % len(self.magic_options)
            elif e.key in confirm_keys:
                self._choose_magic()
        elif self.phase == "item_menu":
            if e.key == events.K_UP or e.key == keys["Long"]:
                self.item_index = (self.item_index - 1) % len(self.item_options)
            elif e.key == events.K_DOWN or e.key == keys["Heavy"]:
                self.item_index = (self.item_index + 1) % len(self.item_options)
            elif e.key in confirm_keys:
                self._choose_item()
        elif self.phase == "move":
            if e.key in (events.K_LEFT, events.K_UP):
                self.cursor = (self.cursor - 1) % len(self.cells)
            elif e.key in (events.K_RIGHT, events.K_DOWN):
                self.cursor = (self.cursor + 1) % len(self.cells)
            elif e.key in confirm_keys:
                self._confirm_move()
        elif self.phase == "target":
            if e.key in (events.K_LEFT, events.K_UP):
                self.cursor = (self.cursor - 1) % len(self.cells)
            elif e.key in (events.K_RIGHT, events.K_DOWN):
                self.cursor = (self.cursor + 1) % len(self.cells)
            elif e.key in confirm_keys:
                self._confirm_target()

    # ---------------- drawing ----------------
    def _frame_counts(self, head: int) -> list[int]:
        if head in self.frame_cache:
            return self.frame_cache[head]
        counts = [0, 0, 0, 0, 0]
        try:
            text = TextureManager.get_instance().get_texture_group(
                f"fight/fight{head:03d}").get_file_content("fightframe.txt")
            nums = [int(x) for x in re.findall(r"\d+", text)]
            for i in range(len(nums) // 2):
                if 0 <= nums[2 * i] < 5:
                    counts[nums[2 * i]] = nums[2 * i + 1]
        except Exception:
            pass
        if not any(counts):
            counts[0] = 10
        self.frame_cache[head] = counts
        return counts

    def _eft_count(self, eid: int) -> int:
        if eid is None or eid < 0:
            return 0
        if eid in self.eft_cache:
            return self.eft_cache[eid]
        try:
            count = len(TextureManager.get_instance().get_texture_group(
                f"eft/eft{eid:03d}").group)
        except Exception:
            count = 0
        self.eft_cache[eid] = count
        return count

    def _focus_cell(self):
        if self.block_anim is not None and self.block_anim.actor is not None:
            return self.block_anim.position(self.block_anim.actor)
        if self.timeline is not None and self.timeline.actor is not None:
            return self.timeline.position(self.timeline.actor)
        if self.move_unit is not None and self.move_display_cell is not None:
            return self.move_display_cell
        unit = self.session.acting if self.session else None
        if unit is None:
            unit = self.units[0] if self.units else None
        if unit is None:
            return 32, 32
        return unit.X, unit.Y

    def _camera(self):
        px, py = self.cell_pos(self._focus_cell())
        return max(0, min(MAP_W - WORLD_W, px - WORLD_W // 2)), \
               max(0, min(MAP_H - WORLD_H, py - WORLD_H // 2))

    def draw(self):
        eng = Engine.get_instance()
        camx, camy = self._camera()
        if self.timeline is not None:
            camx -= self.timeline.shake_x
            camy -= self.timeline.shake_y
        self.begin_world()
        target = eng.target if eng.target is not None else eng.window
        target.blit(self.map_surf, (-camx, -camy))
        tm = TextureManager.get_instance()
        acting_unit = self.session.acting if self.session else None
        selecting = (
            self.phase in ("move", "target") and acting_unit is not None
            and acting_unit.Team == 0 and acting_unit.Auto == 0
            and not self.auto_all
        )
        if selecting:
            self._alpha_rect(target, (0, 0, 0, 128), 0, 0, WORLD_W, WORLD_H)
        if self.phase in ("move", "target") and self.cells:
            for i, c in enumerate(self.cells):
                px, py = self.cell_pos(c)
                sx, sy = px - camx, py - camy
                color = (255, 240, 90) if i == self.cursor else (120, 200, 255)
                pygame.draw.polygon(target, color, [(sx, sy - TH // 2), (sx + TW // 2, sy),
                                                    (sx, sy + TH // 2), (sx - TW // 2, sy)], 1)
        if (self.phase == "target" and self.pending_magic is not None
                and self.cells and self.session.acting is not None):
            unit = self.session.acting
            cx, cy = self.cells[self.cursor]
            level_index = unit.get_magic_level_index(self.pending_magic.ID)
            self.session.grid.cal_effect_layer(unit.X, unit.Y, cx, cy,
                                               self.pending_magic, level_index)
            for y in range(64):
                for x in range(64):
                    if self.session.grid.have_effect(x, y):
                        px, py = self.cell_pos((x, y))
                        sx, sy = px - camx, py - camy
                        pygame.draw.polygon(target, (255, 90, 70),
                                            [(sx, sy - TH // 2), (sx + TW // 2, sy),
                                             (sx, sy + TH // 2), (sx - TW // 2, sy)], 1)
        units_to_draw = list(self.units)
        if self.timeline is not None:
            for u in self.timeline.dead_units:
                if u not in units_to_draw:
                    units_to_draw.append(u)
        if self.block_anim is not None:
            for u in self.block_anim.roles:
                if u not in units_to_draw:
                    units_to_draw.append(u)
            if self.block_anim.actor is not None and self.block_anim.actor not in units_to_draw:
                units_to_draw.append(self.block_anim.actor)

        def draw_sort_key(u):
            cell = self._unit_cell(u)
            return cell[0] + cell[1], cell[1], cell[0]

        for u in sorted(units_to_draw, key=draw_sort_key):
            if u.HP <= 0 and self.timeline is None and self.block_anim is None:
                continue
            cell = self._unit_cell(u)
            counts = self._frame_counts(u.HeadID)
            pic = None
            if self.block_anim is not None:
                pic = self.block_anim.role_pic(u)
            if pic is None and self.timeline is not None and u is self.timeline.actor:
                pic = self.timeline.actor_pic()
            if pic is None and u is self.timing_actor:
                pic = self._timing_actor_pic()
            if pic is None:
                style = next((i for i, c in enumerate(counts) if c > 0), 0)
                facing = int(getattr(u, "FaceTowards", 0)) % 4
                pic = counts[style] * facing
            px, py = self.cell_pos(cell)
            sx, sy = px - camx, py - camy
            if self.block_anim is not None:
                off = self.block_anim.offset(u)
                sx += off[0]
                sy += off[1]
            color = (255, 255, 255, 255)
            alpha = 255
            if self.timeline is not None:
                alpha = self.timeline.alpha_for(u)
                if self.timeline.is_hit(u):
                    color = (255, 120, 120, 255)
            if selecting:
                highlight = False
                if (self.phase == "target" and self.pending_magic is not None
                        and acting_unit is not None):
                    highlight = self.session.grid.in_effect(acting_unit, u)
                if not highlight:
                    color = (128, 128, 128, 255)
            tm.render_texture(f"fight/fight{u.HeadID:03d}", pic, sx, sy,
                              RenderInfo(c=color, alpha=alpha))
            self._draw_unit_status(target, tm, u, sx, sy, alpha)

        if (self.timeline is not None and self.timeline.effect_id >= 0
                and self.timeline.effect_frame >= 0
                and self.timeline.effect_frames > 0):
            actor_pos = self.timeline.position(self.timeline.actor)
            for cell in self.timeline.effect_cells:
                dis = abs(cell[0] - actor_pos[0]) + abs(cell[1] - actor_pos[1])
                frame = self.timeline.effect_frame - dis
                if self.timeline.outcome.attack_area_type == 3:
                    jitter = ((self.timeline.effect_frame * 7 + cell[0] * 13
                               + cell[1] * 17) % 5) - 2
                    frame += jitter
                if 0 <= frame < self.timeline.effect_frames:
                    px, py = self.cell_pos(cell)
                    sx, sy = px - camx, py - camy
                    tm.render_texture(f"eft/eft{self.timeline.effect_id:03d}",
                                      frame, sx, sy, RenderInfo(alpha=224))
        if self.block_anim is not None:
            self._draw_block_overlays(tm, target, camx, camy)
        self.end_world()

        font = Font.get_instance()
        if self.timeline is not None:
            for f in self.timeline.floats:
                px, py = self.cell_pos(self.timeline.position(f.unit))
                sx, sy = px - camx + TW // 2, py - camy - 18 - f.age * 2
                ux = int(sx * eng.ui_w / WORLD_W)
                uy = int(sy * eng.ui_h / WORLD_H)
                alpha = max(0, 255 - int(255 * f.age / max(1, f.ttl)))
                font.draw(f.text, 28, ux, uy, (*f.color, 255), alpha)
        round_no = self.session.round_no if self.session else 1
        mode_text = "自动" if self.auto_all else "手动"
        timing_text = "半即时 ATB" if self.semi_real else f"第 {max(1, round_no)} 回合"
        if self.formal:
            info = self.battle_info
            bid = self.battle_info.ID if info is not None else 0
            bname = info.Name if info is not None else ""
            header = (f"剧情战斗 {bid} {bname} · {timing_text} · "
                      f"{self.ally_count}v{self.enemy_count} · {mode_text} · "
                      f"x{self.speed_mult:g}")
            hint = "T 自动/手动   1/2/3 速度   Esc 退出战斗"
        else:
            header = (f"经典回合制 B3.4 · 种子 {self.seed} · {timing_text} · "
                      f"地图 {self.map_id} · {self.ally_count}v{self.enemy_count} · "
                      f"{mode_text} · x{self.speed_mult:g}")
            hint = "T 自动/手动   R 随机重开   1/2/3 速度   Esc 退出"
        font.draw(header, 15, 20, 12, (255, 230, 170, 255))
        font.draw(hint, 14, 20, 34, (170, 210, 255, 255))
        if self.debug and self.session is not None:
            eng.fill_color((0, 0, 0, 170), 20, eng.ui_h - 270, 470, 140)
            unit_name = self.session.acting.Name if self.session.acting else "-"
            tl = self.timeline
            tl_text = "-"
            if tl is not None:
                tl_text = (f"style={tl.style} frame={tl.current_frame}/{tl.frame_count} "
                           f"hit={tl.hit_applied} eft={tl.effect_id}:{tl.effect_frame} "
                           f"fade={tl.fade_alpha if tl.fading else 0}")
            dbg = [
                f"seed={self.seed} map={self.map_id} phase={self.phase} round={round_no}",
                f"acting={unit_name} team={self.session.acting.Team if self.session.acting else '-'} units={len(self.units)}",
                f"timeline: {tl_text}",
                f"result={self.session.result} auto={self.auto_all} speed={self.speed_mult:g}",
            ]
            for i, line in enumerate(dbg):
                font.draw(line, 14, 30, eng.ui_h - 260 + i * 26,
                          (180, 255, 200, 255))
        banner_tl = self.timeline or self.pending_timeline
        if banner_tl is not None and banner_tl.title:
            title = banner_tl.title
            font.draw(title, 20, eng.ui_w // 2 - len(title) * 10, 150,
                      (255, 255, 255, 255))
        for i, line in enumerate(self.log[-4:]):
            font.draw(line, 16, 24, eng.ui_h - 120 + i * 22, (220, 220, 200, 255))
        self._draw_panels(font, eng)
        if self.session is not None and self.session.semi_real:
            self._draw_atb_bar(tm, eng)
        unit = self.session.acting if self.session else None
        if self.phase == "menu" and unit is not None:
            x, y = 40, 150
            eng.fill_color((0, 0, 0, 185), x - 16, y - 16, 220,
                           30 * len(self.menu_items) + 24)
            for i, item in enumerate(self.menu_items):
                color = (255, 240, 160, 255) if i == self.menu_index else (220, 220, 220, 255)
                font.draw(item, 22, x, y + i * 30, color)
            font.draw("↑↓ 选择  Enter 确认  Esc 退出", 16, x,
                      y + len(self.menu_items) * 30 + 12, (180, 220, 255, 255))
        elif self.phase == "magic_menu" and unit is not None:
            x, y = 40, 150
            eng.fill_color((0, 0, 0, 190), x - 16, y - 16, 320,
                           30 * len(self.magic_options) + 24)
            for i, (slot, magic) in enumerate(self.magic_options):
                color = (255, 240, 160, 255) if i == self.magic_index else (220, 220, 220, 255)
                level = unit.get_role_magic_level_index(slot) + 1
                font.draw(f"{magic.Name}  Lv{level}  MP{magic.cal_need_mp(level - 1)}",
                          20, x, y + i * 30, color)
            font.draw("↑↓ 选武学  Enter 确认  Esc 返回", 16, x,
                      y + len(self.magic_options) * 30 + 12, (180, 220, 255, 255))
        elif self.phase == "item_menu":
            x, y = 40, 150
            eng.fill_color((0, 0, 0, 190), x - 16, y - 16, 300,
                           30 * len(self.item_options) + 24)
            for i, item in enumerate(self.item_options):
                color = (255, 240, 160, 255) if i == self.item_index else (220, 220, 220, 255)
                font.draw(item.Name, 20, x, y + i * 30, color)
            font.draw("↑↓ 选物品  Enter 确认  Esc 返回", 16, x,
                      y + len(self.item_options) * 30 + 12, (180, 220, 255, 255))
        elif self.phase == "move" and unit is not None:
            dest = self.cells[self.cursor]
            font.draw(f"{unit.Name} 移动：{dest[0]},{dest[1]}（步数 {self._move_step(unit)}，费体力2）",
                      22, 24, eng.ui_h - 52, (180, 240, 200, 255))
            font.draw("方向键 选格   Enter 移动   Esc 返回", 18, 360,
                      eng.ui_h - 28, (180, 220, 255, 255))
        elif self.phase == "target" and unit is not None and self.cells:
            dest = self.cells[self.cursor]
            label = ACTION_LABELS.get(self.pending_kind, "")
            extra = f" · {self.pending_magic.Name}" if self.pending_magic else ""
            if self.pending_item is not None:
                extra = f" · {self.pending_item.Name}"
            font.draw(f"{unit.Name} {label}{extra} 目标：{dest[0]},{dest[1]}",
                      22, 24, eng.ui_h - 52, (180, 240, 200, 255))
            font.draw("方向键 选格   Enter 确认   Esc 返回", 18, 360,
                      eng.ui_h - 28, (180, 220, 255, 255))
        if self.show_status is not None:
            u = self.show_status
            eng.fill_color((0, 0, 0, 200), 360, 180, 560, 300)
            max_pp = self.session.constants.PhysicalPower
            move_step = self.session.rules.cal_move_step(u)
            lines = [f"{u.Name}  HP {u.HP}/{u.MaxHP}  MP {u.MP}/{u.MaxMP}",
                     f"攻 {u.Attack}  防 {u.Defence}  轻功 {u.Speed}  体力 {u.PhysicalPower}/{max_pp}",
                     f"医疗 {u.Medicine}  用毒 {u.UsePoison}  解毒 {u.Detoxification}  暗器 {u.HiddenWeapon}",
                     f"中毒 {u.Poison}/{self.session.constants.Poison}  可移动步数 = 轻功/15+1 = {move_step}",
                     "任意键关闭"]
            for i, line in enumerate(lines):
                font.draw(line, 22, 380, 200 + i * 46, (230, 230, 220, 255))
        if self.phase == "timing" and self.pending_action_command is not None:
            frame_count = max(1, self.timing_frame_count)
            low = max(0, frame_count - self.timing_window)
            high = frame_count + self.timing_window
            in_window = low <= self.timing_frame <= high
            progress = max(0, frame_count - self.timing_frame) / frame_count
            min_size = 6
            max_size = int((eng.ui_w ** 2 + eng.ui_h ** 2) ** 0.5) + 64
            size = int(min_size + (max_size - min_size) * progress)
            try:
                tm.render_texture("title", 204, eng.ui_w // 2 - size // 2,
                                  eng.ui_h // 2 - size // 2,
                                  RenderInfo(alpha=192), size, size)
            except Exception:
                pass
            if self.timing_success:
                prompt, color = "成功", (255, 150, 40, 255)
            elif in_window:
                prompt, color = "按E键", (255, 40, 40, 255)
            else:
                prompt, color = "准备", (255, 255, 255, 255)
            font.draw(prompt, 26, eng.ui_w // 2 - 40, eng.ui_h // 2 + 60, color)
            if in_window and not self.timing_success:
                try:
                    tm.render_texture("title", 300, eng.ui_w // 2 - 18,
                                      eng.ui_h // 2 - 18, RenderInfo(alpha=160), 36, 36)
                except Exception:
                    pass
        if self.winner:
            eng.fill_color((0, 0, 0, 128), 0, 0, eng.ui_w, eng.ui_h)
            font.draw(self.winner, 40, eng.ui_w // 2 - 80, 300, (255, 230, 120, 255))
            if self.formal:
                if self.settlement is not None:
                    for i, line in enumerate(self.settlement.messages[:4]):
                        font.draw(line, 18, eng.ui_w // 2 - 200, 360 + i * 24,
                                  (220, 240, 200, 255))
                font.draw("Enter / Esc 返回剧情", 20, eng.ui_w // 2 - 110, 470,
                          (200, 220, 255, 255))
            else:
                font.draw("R 下一随机种子重开   Esc 退出", 20, eng.ui_w // 2 - 150, 372,
                          (200, 220, 255, 255))

    def _draw_atb_bar(self, tm, eng):
        h = eng.ui_h
        try:
            tm.render_texture("title", 202, 200, h - 100)
        except Exception:
            pass
        for u in self.units:
            if u.HP <= 0 or u.Dead:
                continue
            x = 300 + int(u.Progress / 2)
            tm.render_texture("head", u.HeadID, x, h - 100, RenderInfo(), 40, 40)

    def _unit_cell(self, u: BattleUnit):
        if self.block_anim is not None:
            cell = self.block_anim.position(u)
        elif self.timeline is not None:
            cell = self.timeline.position(u)
        else:
            cell = (u.X, u.Y)
        if u is self.move_unit and self.move_display_cell is not None:
            cell = self.move_display_cell
        return cell

    def _timing_actor_pic(self):
        if self.phase != "timing" or self.timing_actor is None:
            return None
        counts = self._frame_counts(self.timing_actor.HeadID)
        requested = 0
        if self.pending_action_command is not None and self.pending_action_command.kind == ActionKind.MAGIC:
            magic = self.content.magic(self.pending_action_command.magic_id)
            if magic is not None:
                requested = magic.MagicType
        if 0 <= requested < 5 and counts[requested] > 0:
            style = requested
        else:
            style = next((i for i in range(5) if counts[i] > 0), -1)
        if style < 0:
            return None
        base = sum(counts[i] * 4 for i in range(style))
        frame = min(max(0, self.timing_frame), max(0, counts[style] - 1))
        face = int(getattr(self.timing_actor, "FaceTowards", 0)) % 4
        return base + counts[style] * face + frame

    @staticmethod
    def _alpha_rect(surface, color, x, y, w, h):
        w = int(w)
        h = int(h)
        if w <= 0 or h <= 0:
            return
        tmp = pygame.Surface((w, h), pygame.SRCALPHA)
        tmp.fill(color)
        surface.blit(tmp, (int(x), int(y)))

    def _draw_unit_status(self, target, tm, unit, sx, sy, alpha):
        hp = self._display_stat(unit, "hp")
        hp_max_w = 24
        hp_h = 3
        hp_x = int(sx - hp_max_w // 2)
        hp_y = int(sy - 60)
        ratio = max(0.0, hp / max(1, unit.MaxHP))
        a = max(0, min(255, int(alpha)))
        self._alpha_rect(target, (0, 0, 0, int(128 * a / 255)),
                         hp_x, hp_y, hp_max_w, hp_h)
        bar_color = (255, 0, 0) if unit.Team == 1 else (0, 255, 0)
        self._alpha_rect(target, (*bar_color, int(192 * a / 255)),
                         hp_x, hp_y, int(hp_max_w * ratio), hp_h)
        if self.expedition33 and unit.Sheild > 0:
            for i in range(min(unit.Sheild, 12)):
                try:
                    tm.render_texture("title", 201, hp_x + i * 6, hp_y + 5,
                                      RenderInfo(alpha=int(224 * a / 255)), 5, 5)
                except Exception:
                    break

    def _draw_block_overlays(self, tm, target, camx, camy):
        ba = self.block_anim
        if ba is None:
            return
        light = ba.light_overlay()
        if light is not None:
            frame, total, roles = light
            tex = tm.get_texture("title", 203)
            if tex is not None:
                tex.load()
                tw = max(1, int(tex.logical_w))
                th = max(1, int(tex.logical_h))
                light_val = total - frame
                zoom_max = WORLD_W / tw
                zoom = zoom_max * light_val / total
                w = max(1, int(tw * zoom))
                h = max(1, int(th * zoom))
                a = int(192 + 63 * light_val / total)
                for r in roles:
                    px, py = self.cell_pos(ba.position(r))
                    sx, sy = px - camx, py - camy
                    tm.render_texture("title", 203, sx - w // 2, sy - 32 - h // 2,
                                      RenderInfo(alpha=min(255, a)), w, h)
        for eid, frame in ba.point_effects():
            px, py = self.cell_pos(ba.position(ba.actor))
            sx, sy = px - camx, py - camy
            tm.render_texture(f"eft/eft{eid:03d}", frame, sx, sy,
                              RenderInfo(alpha=224))
        for eid, frame, cells in ba.layer_effects():
            for cell in cells:
                px, py = self.cell_pos(cell)
                sx, sy = px - camx, py - camy
                tm.render_texture(f"eft/eft{eid:03d}", frame, sx, sy,
                                  RenderInfo(alpha=224))

    def _display_stat(self, u: BattleUnit, attr: str) -> int:
        if self.timeline is not None:
            return self.timeline.display_value(u, attr)
        return int(getattr(u, {"hp": "HP", "mp": "MP", "poison": "Poison"}[attr]))

    def _move_step(self, unit: BattleUnit) -> int:
        if self.session is None:
            return unit.Speed // 15 + 1
        return self.session.rules.cal_move_step(unit)

    def _draw_panels(self, font, eng):
        tm = TextureManager.get_instance()
        allies = [u for u in self.units if u.Team == 0]
        enemies = [u for u in self.units if u.Team == 1]
        for side, team in ((0, allies), (1, enemies)):
            for i, u in enumerate(team):
                x = 16 if side == 0 else eng.ui_w - 96
                y = 60 + i * 92
                hp = self._display_stat(u, "hp")
                mp = self._display_stat(u, "mp")
                alpha = 255 if hp > 0 else 70
                tm.render_texture("head", u.HeadID, x, y, RenderInfo(alpha=alpha), 72, 72)
                tx = x + 78 if side == 0 else x - 168
                font.draw(f"{u.Name}", 17, tx, y + 2, (230, 230, 230, alpha))
                ratio = max(0.0, hp / max(1, u.MaxHP))
                eng.fill_color((50, 50, 50, 255), tx, y + 24, 140, 8)
                eng.fill_color((90, 210, 90, 255) if side == 0 else (220, 90, 90, 255),
                               tx, y + 24, int(140 * ratio), 8)
                mratio = max(0.0, mp / max(1, u.MaxMP))
                eng.fill_color((50, 50, 50, 255), tx, y + 36, 140, 5)
                eng.fill_color((90, 140, 240, 255), tx, y + 36, int(140 * mratio), 5)
                font.draw(f"{hp}/{u.MaxHP} MP{mp}/{u.MaxMP} PP{u.PhysicalPower}",
                          12, tx, y + 45, (210, 210, 210, alpha))
                if self.expedition33 and u.Sheild > 0:
                    for si in range(min(u.Sheild, 8)):
                        try:
                            tm.render_texture("title", 201, tx + si * 12, y + 60,
                                              RenderInfo(), 12, 12)
                        except Exception:
                            break
