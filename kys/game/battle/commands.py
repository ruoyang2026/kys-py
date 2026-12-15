"""Ported from src/BattleScene.cpp act* functions, src/BattleMenu.cpp @ dac70cb.

Action kinds, command data, menu visibility and command resolution.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from enum import IntEnum

from .content import ContentRepository
from .grid import BattleGrid, Towards, cal_distance, cal_towards, trunc_div
from .inventory import Inventory
from .model import ItemDef, MagicDef, clamp_int
from .rules import BattleRules
from .state import BattleUnit


class ActionKind(IntEnum):
    MOVE = 0
    MAGIC = 1
    USE_POISON = 2
    DETOXIFICATION = 3
    MEDICINE = 4
    HIDDEN_WEAPON = 5
    DRUG = 6
    WAIT = 7
    STATUS = 8
    AUTO = 9
    REST = 10


ACTION_LABELS = {
    ActionKind.MOVE: "移動",
    ActionKind.MAGIC: "武學",
    ActionKind.USE_POISON: "用毒",
    ActionKind.DETOXIFICATION: "解毒",
    ActionKind.MEDICINE: "醫療",
    ActionKind.HIDDEN_WEAPON: "暗器",
    ActionKind.DRUG: "藥品",
    ActionKind.WAIT: "等待",
    ActionKind.STATUS: "狀態",
    ActionKind.AUTO: "自動",
    ActionKind.REST: "結束",
}


@dataclass
class Command:
    kind: ActionKind
    actor: BattleUnit
    move_x: int = 0
    move_y: int = 0
    action_x: int = 0
    action_y: int = 0
    magic_id: int | None = None
    item_id: int | None = None
    timing_success: bool = False
    timing_decided: bool = False


@dataclass
class UnitChange:
    unit: BattleUnit
    hp_delta: int = 0
    mp_delta: int = 0
    poison_delta: int = 0
    text: str = ""
    color: tuple[int, int, int] = (255, 120, 120)
    show_text: bool = True


@dataclass
class ActionHit:
    changes: list[UnitChange] = field(default_factory=list)


@dataclass
class ActionOutcome:
    kind: ActionKind
    actor: BattleUnit
    acted: bool = False
    cancelled: bool = False
    move_path: list[tuple[int, int]] = field(default_factory=list)
    targets: list[BattleUnit] = field(default_factory=list)
    messages: list[str] = field(default_factory=list)
    style: int = 0
    effect_id: int = -1
    sound_id: int = 0
    title: str = ""
    show_status: bool = False
    hits: list[ActionHit] = field(default_factory=list)
    effect_cells: list[tuple[int, int]] = field(default_factory=list)
    timing_success: bool = False
    blocked: bool = False
    counter_magics: list[int] = field(default_factory=list)
    counter_effects: list[int] = field(default_factory=list)
    blocked_roles: list[BattleUnit] = field(default_factory=list)
    timing_roles: list[BattleUnit] = field(default_factory=list)
    attack_area_type: int = -1


class CommandService:
    def __init__(self, content: ContentRepository, rules: BattleRules,
                 grid: BattleGrid, inventory: Inventory,
                 expedition33: bool = False, easy_block: bool = False):
        self.content = content
        self.rules = rules
        self.grid = grid
        self.inventory = inventory
        self.constants = rules.constants
        self.expedition33 = bool(expedition33)
        self.easy_block = bool(easy_block)

    def _timing_success(self, command: Command) -> bool:
        if not self.expedition33:
            return False
        if command.timing_decided:
            return bool(command.timing_success)
        return bool(self.easy_block)

    def _build_counters(self, blockers: list[BattleUnit]):
        counters = []
        for r2 in blockers:
            magics = []
            for slot in range(10):
                magic = self.content.magic(r2.MagicID[slot])
                if magic is not None:
                    magics.append(magic)
            if magics:
                pick = magics[self.rules.rng.rand_int(len(magics))]
                counters.append((r2, pick))
        return counters

    def _face_actor(self, actor: BattleUnit, target_x: int, target_y: int,
                    auto_effect: bool = True) -> None:
        if actor.X != target_x or actor.Y != target_y:
            tw = cal_towards(actor.X, actor.Y, target_x, target_y)
            if tw != Towards.None_:
                actor.FaceTowards = tw
        if auto_effect and (actor.Team != 0 or actor.Auto != 0):
            candidates = [u for u in self.grid.units
                          if u is not actor and u.HP > 0
                          and self.grid.in_effect(actor, u)]
            if candidates:
                nearest = min(candidates, key=lambda u: cal_distance(
                    actor.X, actor.Y, u.X, u.Y))
                tw = cal_towards(actor.X, actor.Y, nearest.X, nearest.Y)
                if tw != Towards.None_:
                    actor.FaceTowards = tw

    def available_actions(self, unit: BattleUnit) -> list[ActionKind]:
        actions: list[ActionKind] = []
        if not unit.Moved and unit.PhysicalPower >= 10:
            actions.append(ActionKind.MOVE)
        if unit.get_learned_magic_count() > 0 and unit.PhysicalPower >= 20:
            actions.append(ActionKind.MAGIC)
        if unit.UsePoison > 0 and unit.PhysicalPower >= 30:
            actions.append(ActionKind.USE_POISON)
        if unit.Detoxification > 0 and unit.PhysicalPower >= 30:
            actions.append(ActionKind.DETOXIFICATION)
        if unit.Medicine > 0 and unit.PhysicalPower >= 10:
            actions.append(ActionKind.MEDICINE)
        if unit.HiddenWeapon > 15 and unit.PhysicalPower >= 10:
            actions.append(ActionKind.HIDDEN_WEAPON)
        actions.append(ActionKind.DRUG)
        actions.append(ActionKind.STATUS)
        actions.append(ActionKind.AUTO)
        actions.append(ActionKind.REST)
        return actions

    def magic_options(self, unit: BattleUnit) -> list[tuple[int, MagicDef]]:
        options: list[tuple[int, MagicDef]] = []
        for slot in range(10):
            magic = self.content.magic(unit.MagicID[slot])
            if magic is not None:
                options.append((slot, magic))
        return options

    def item_detail_type(self, item: ItemDef | None) -> int:
        if item is None:
            return -1
        if item.ItemType == 0:
            return 0
        if item.ItemType == 1:
            return 1 if item.EquipType == 0 else 2
        if item.ItemType == 3:
            return 3
        if item.ItemType == 4:
            return 4
        if item.ItemType == 2:
            magic = self.content.magic(item.MagicID)
            if magic is not None and magic.HurtType == 0:
                return magic.MagicType + 4
            return 9
        return 0

    def available_items(self, unit: BattleUnit, item_type: int) -> list[ItemDef]:
        available: list[ItemDef] = []
        if unit.Team == 0:
            for stack in self.inventory.entries():
                item = self.content.item(stack.item_id)
                if (self.item_detail_type(item) == item_type
                        and self.rules.can_use_item(unit, item)):
                    available.append(item)
        else:
            for i in range(4):
                item = self.content.item(unit.TakingItem[i])
                if self.item_detail_type(item) == item_type:
                    available.append(item)
        return available

    def consume_item(self, unit: BattleUnit, item_id: int) -> None:
        if unit.Team == 0:
            self.inventory.remove(item_id, 1)
            return
        counts: dict[int, int] = {}
        for i in range(4):
            iid = unit.TakingItem[i]
            count = unit.TakingItemCount[i]
            if iid >= 0 and count > 0:
                if iid == item_id:
                    count -= 1
                if count > 0:
                    counts[iid] = counts.get(iid, 0) + count
            unit.TakingItem[i] = -1
            unit.TakingItemCount[i] = 0
        index = 0
        for iid in sorted(counts):
            if index >= 4:
                break
            unit.TakingItem[index] = iid
            unit.TakingItemCount[index] = counts[iid]
            index += 1

    def fill_select_layer(self, unit: BattleUnit, kind: ActionKind,
                          magic: MagicDef | None = None) -> None:
        if kind == ActionKind.MOVE:
            self.grid.cal_select_layer(unit.X, unit.Y, unit.Team, 0,
                                       self.rules.cal_move_step(unit))
        elif kind == ActionKind.MAGIC and magic is not None:
            level_index = unit.get_magic_level_index(magic.ID)
            self.grid.cal_select_layer_by_magic(unit.X, unit.Y, unit.Team,
                                                magic, level_index)
        elif kind == ActionKind.USE_POISON:
            self.grid.cal_select_layer(unit.X, unit.Y, unit.Team, 1,
                                       self.rules.cal_action_step(unit.UsePoison))
        elif kind == ActionKind.DETOXIFICATION:
            self.grid.cal_select_layer(unit.X, unit.Y, unit.Team, 1,
                                       self.rules.cal_action_step(unit.Detoxification))
        elif kind == ActionKind.MEDICINE:
            self.grid.cal_select_layer(unit.X, unit.Y, unit.Team, 1,
                                       self.rules.cal_action_step(unit.Medicine))
        elif kind == ActionKind.HIDDEN_WEAPON:
            self.grid.cal_select_layer(unit.X, unit.Y, unit.Team, 1,
                                       self.rules.cal_action_step(unit.HiddenWeapon))
        elif kind == ActionKind.STATUS:
            self.grid.cal_select_layer(unit.X, unit.Y, unit.Team, 2, 0)
        else:
            self.grid.cal_select_layer(unit.X, unit.Y, unit.Team, 4, 0)

    def effect_layer_for_magic(self, actor: BattleUnit, target_x: int, target_y: int,
                               magic: MagicDef) -> None:
        level_index = actor.get_magic_level_index(magic.ID)
        self.grid.cal_effect_layer(actor.X, actor.Y, target_x, target_y,
                                   magic, level_index)

    def execute(self, command: Command) -> ActionOutcome:
        unit = command.actor
        if unit is None or unit.Dead or unit.HP <= 0:
            return ActionOutcome(command.kind, unit, cancelled=True)
        if command.kind == ActionKind.MOVE:
            return self._act_move(unit, command)
        if command.kind == ActionKind.MAGIC:
            return self._act_magic(unit, command)
        if command.kind == ActionKind.USE_POISON:
            return self._act_single_target(unit, command, ActionKind.USE_POISON)
        if command.kind == ActionKind.DETOXIFICATION:
            return self._act_single_target(unit, command, ActionKind.DETOXIFICATION)
        if command.kind == ActionKind.MEDICINE:
            return self._act_single_target(unit, command, ActionKind.MEDICINE)
        if command.kind == ActionKind.HIDDEN_WEAPON:
            return self._act_hidden_weapon(unit, command)
        if command.kind == ActionKind.DRUG:
            return self._act_drug(unit, command)
        if command.kind == ActionKind.AUTO:
            for u in self.grid.units:
                u.Auto = 1
            return ActionOutcome(command.kind, unit, messages=["自动战斗"])
        if command.kind == ActionKind.STATUS:
            self.fill_select_layer(unit, ActionKind.STATUS)
            return ActionOutcome(command.kind, unit, show_status=True)
        if command.kind == ActionKind.REST:
            self.rules.rest(unit)
            unit.Acted = 1
            return ActionOutcome(command.kind, unit, acted=True,
                                 messages=[f"{unit.Name} 休息"])
        return ActionOutcome(command.kind, unit, cancelled=True)

    def preview_move_path(self, unit: BattleUnit, dest_x: int,
                          dest_y: int) -> list[tuple[int, int]] | None:
        step = self.rules.cal_move_step(unit)
        self.grid.cal_select_layer(unit.X, unit.Y, unit.Team, 0, step)
        if not self.grid.can_select(dest_x, dest_y):
            return None
        dest = (dest_x, dest_y)
        way = [dest]
        start_value = self.grid.select_layer.data(unit.X, unit.Y)
        for i in range(self.grid.select_layer.data(dest[0], dest[1]), start_value):
            x1, y1 = way[-1]
            for nx, ny in ((x1 - 1, y1), (x1 + 1, y1), (x1, y1 - 1), (x1, y1 + 1)):
                if (self.grid.can_select(nx, ny)
                        and self.grid.select_layer.data(nx, ny) == i + 1):
                    way.append((nx, ny))
                    break
        return list(reversed(way[:-1]))

    def _act_move(self, unit: BattleUnit, command: Command) -> ActionOutcome:
        forward = self.preview_move_path(unit, command.move_x, command.move_y)
        if forward is None:
            return ActionOutcome(ActionKind.MOVE, unit, cancelled=True)
        dest = (command.move_x, command.move_y)
        old_x, old_y = unit.X, unit.Y
        face = unit.FaceTowards
        cur_x, cur_y = old_x, old_y
        for nx, ny in forward:
            face = cal_towards(cur_x, cur_y, nx, ny)
            cur_x, cur_y = nx, ny
        unit.X, unit.Y = dest
        unit.FaceTowards = face
        unit.PhysicalPower = clamp_int(unit.PhysicalPower - 2, 0,
                                       self.constants.PhysicalPower)
        unit.ExpGot += 1
        unit.Moved = 1
        self.grid.select_layer.set_all(-1)
        return ActionOutcome(ActionKind.MOVE, unit, acted=False, move_path=forward,
                             messages=[f"{unit.Name} 移动 {len(forward)} 格"])

    def _act_magic(self, unit: BattleUnit, command: Command) -> ActionOutcome:
        magic = self.content.magic(command.magic_id)
        if magic is None or unit.get_magic_of_role_index(magic.ID) < 0:
            return ActionOutcome(ActionKind.MAGIC, unit, cancelled=True)
        unit.ActTeam = 1
        self.fill_select_layer(unit, ActionKind.MAGIC, magic)
        if not self.grid.can_select(command.action_x, command.action_y):
            return ActionOutcome(ActionKind.MAGIC, unit, cancelled=True,
                                 effect_id=magic.EffectID, title=magic.Name)
        self.effect_layer_for_magic(unit, command.action_x, command.action_y, magic)
        self._face_actor(unit, command.action_x, command.action_y)
        outcome = ActionOutcome(ActionKind.MAGIC, unit, style=magic.MagicType,
                                effect_id=magic.EffectID, sound_id=magic.SoundID,
                                title=magic.Name)
        outcome.attack_area_type = magic.AttackAreaType
        outcome.effect_cells = [
            (x, y) for y in range(64) for x in range(64)
            if self.grid.effect_layer.data(x, y) >= 0
        ]
        timing_success = self._timing_success(command)
        outcome.timing_success = timing_success
        attack_count = 1 if self.expedition33 else 1 + _sign(unit.AttackTwice)
        pending_hp: dict[int, int] = {}
        pending_progress: dict[int, int] = {}
        target_map: dict[int, BattleUnit] = {}
        for _ in range(max(0, attack_count)):
            before_mp = {id(u): u.MP for u in self.grid.units}
            level_index = unit.get_magic_level_index(magic.ID)
            unit.PhysicalPower = clamp_int(unit.PhysicalPower - 3, 0,
                                           self.constants.PhysicalPower)
            unit.MP = clamp_int(unit.MP - magic.cal_need_mp(level_index), 0, unit.MaxMP)
            self.rules.cal_magic_hurt_all_enemies(unit, magic, self.grid)
            hit_changes: list[UnitChange] = []
            if unit.MP != before_mp.get(id(unit), unit.MP):
                hit_changes.append(UnitChange(unit, mp_delta=unit.MP - before_mp[id(unit)],
                                              show_text=False))
            if magic.HurtType == 1:
                for r2 in list(self.grid.units):
                    if r2.Show.BattleHurt != 0:
                        hurt = r2.Show.BattleHurt
                        target_map[id(r2)] = r2
                        mp_delta = r2.MP - before_mp.get(id(r2), r2.MP)
                        hit_changes.append(UnitChange(
                            r2, mp_delta=mp_delta, text=f"-{hurt}",
                            color=(160, 32, 240)))
                        outcome.messages.append(f"{unit.Name} 的{magic.Name} 吸取 {r2.Name} 内力 -{hurt}")
                    r2.Show.clear()
                if self.expedition33 and unit.Team == 1 and timing_success:
                    outcome.blocked = True
                    if unit.Sheild > 0:
                        unit.Sheild -= 1
                outcome.hits.append(ActionHit(hit_changes))
            else:
                hurt_map: dict[int, int] = {}
                hurt_units: dict[int, BattleUnit] = {}
                progress_map: dict[int, int] = {}
                for r2 in list(self.grid.units):
                    if r2.Show.BattleHurt != 0:
                        uid = id(r2)
                        hurt_map[uid] = r2.Show.BattleHurt
                        hurt_units[uid] = r2
                        progress_map[uid] = r2.Show.ProgressChange
                    r2.Show.clear()
                if self.expedition33:
                    blockers = [u for u in self.grid.units if id(u) in hurt_map]
                    outcome.timing_roles = list(blockers)
                    counters = self._build_counters(blockers)
                    for _, counter_magic in counters:
                        if counter_magic is not None:
                            outcome.counter_magics.append(counter_magic.ID)
                            outcome.counter_effects.append(counter_magic.EffectID)
                    base_hurts = {id(u): hurt_map.get(id(u), 0) for u in blockers}
                    blocked = unit.Team == 1 and timing_success
                    if blocked:
                        reflect_hurt = sum(hurt_map[id(u)] for u in blockers)
                        for blocker in blockers:
                            blocker.Sheild += 1
                            hurt_map[id(blocker)] = 0
                            progress_map[id(blocker)] = 0
                        if unit.Sheild > 0:
                            unit.Sheild -= 1
                        elif reflect_hurt > 0:
                            counter_hurt = 0
                            for counter_role, counter_magic in counters:
                                if counter_role is not None and counter_magic is not None:
                                    counter_hurt += self.rules.cal_magic_hurt(
                                        counter_role, unit, counter_magic)
                            if counter_hurt > 0:
                                reflect_hurt = counter_hurt
                            if reflect_hurt > 0:
                                uid = id(unit)
                                hurt_map[uid] = hurt_map.get(uid, 0) + reflect_hurt
                                hurt_units[uid] = unit
                                progress_map[uid] = progress_map.get(uid, 0) + trunc_div(-reflect_hurt, 5)
                        outcome.blocked = True
                        outcome.blocked_roles = list(blockers)
                        outcome.messages.append(f"{unit.Name} 的攻击被格挡")
                    else:
                        for blocker in blockers:
                            uid = id(blocker)
                            if blocker.Sheild > 0 and base_hurts[uid] > 0:
                                blocker.Sheild -= 1
                                hurt_map[uid] = 0
                                progress_map[uid] = 0
                        if unit.Team == 0 and timing_success:
                            shield_count = unit.Sheild
                            if shield_count > 0:
                                unit.Sheild = 0
                            shield_blocked: set[int] = set()
                            for blocker in blockers:
                                uid = id(blocker)
                                hurt = base_hurts[uid]
                                if blocker.Team == unit.Team or hurt <= 0 or blocker.Sheild <= 0:
                                    continue
                                shield_used = min(blocker.Sheild, shield_count)
                                blocker.Sheild -= shield_used
                                shield_count -= shield_used
                                if blocker.Sheild > 0:
                                    blocker.Sheild -= 1
                                    shield_blocked.add(uid)
                            damage_multiplier = 1 + shield_count
                            for blocker in blockers:
                                uid = id(blocker)
                                hurt = base_hurts[uid]
                                if (blocker.Team == unit.Team or hurt <= 0
                                        or uid in shield_blocked):
                                    continue
                                if blocker.Sheild > 0:
                                    continue
                                extra_hurt = hurt * damage_multiplier
                                hurt_map[uid] = hurt_map.get(uid, 0) + extra_hurt
                                progress_map[uid] = (progress_map.get(uid, 0)
                                                     + trunc_div(-extra_hurt, 5))
                            outcome.messages.append(f"{unit.Name} 把握时机！")
                for uid, hurt in hurt_map.items():
                    if hurt == 0:
                        continue
                    target = hurt_units[uid]
                    pending_hp[uid] = pending_hp.get(uid, 0) + hurt
                    pending_progress[uid] = pending_progress.get(uid, 0) + progress_map.get(uid, 0)
                    target_map[uid] = target
                    hit_changes.append(UnitChange(
                        target, hp_delta=-hurt, text=f"-{hurt}",
                        color=(255, 20, 20)))
                    outcome.messages.append(f"{unit.Name} 的{magic.Name} 命中 {target.Name} -{hurt}")
                outcome.hits.append(ActionHit(hit_changes))
            index = unit.get_magic_of_role_index(magic.ID)
            if index >= 0:
                unit.MagicLevel[index] = clamp_int(
                    unit.MagicLevel[index] + 1 + self.rules.rng.rand_int(2), 0, 999)
        for key, hurt in pending_hp.items():
            target = target_map[key]
            target.HP -= hurt
            target.Progress += pending_progress.get(key, 0)
        outcome.targets = list(target_map.values())
        if not outcome.messages:
            outcome.messages.append(f"{unit.Name} 施展{magic.Name}")
        unit.Acted = 1
        outcome.acted = True
        return outcome

    def _act_single_target(self, unit: BattleUnit, command: Command,
                           kind: ActionKind) -> ActionOutcome:
        self.fill_select_layer(unit, kind)
        if not self.grid.can_select(command.action_x, command.action_y):
            return ActionOutcome(kind, unit, cancelled=True)
        target = self.grid.role_at(command.action_x, command.action_y)
        unit.ActTeam = 1 if kind == ActionKind.USE_POISON else 0
        self.grid.cal_effect_layer(unit.X, unit.Y, command.action_x,
                                   command.action_y, None)
        self._face_actor(unit, command.action_x, command.action_y)
        outcome = ActionOutcome(kind, unit)
        outcome.effect_cells = [(command.action_x, command.action_y)]
        changes: list[UnitChange] = []
        if kind == ActionKind.USE_POISON:
            unit.ActTeam = 1
            if target is not None:
                before_poison = target.Poison
                value = self.rules.use_poison(unit, target)
                unit.ExpGot += value
                outcome.targets.append(target)
                changes.append(UnitChange(
                    target, poison_delta=target.Poison - before_poison,
                    text=f"{value:+d}", color=(20, 255, 20)))
                outcome.messages.append(f"{unit.Name} 对 {target.Name} 用毒 {value:+d}")
            unit.PhysicalPower = clamp_int(unit.PhysicalPower - 3, 0,
                                           self.constants.PhysicalPower)
            outcome.effect_id = 30
        elif kind == ActionKind.DETOXIFICATION:
            unit.ActTeam = 0
            if target is not None:
                before_poison = target.Poison
                value = self.rules.detoxification(unit, target)
                unit.ExpGot += value
                outcome.targets.append(target)
                changes.append(UnitChange(
                    target, poison_delta=target.Poison - before_poison,
                    text=f"-{-value}", color=(20, 200, 255)))
                outcome.messages.append(f"{unit.Name} 为 {target.Name} 解毒 {-value}")
            unit.PhysicalPower = clamp_int(unit.PhysicalPower - 5, 0,
                                           self.constants.PhysicalPower)
            outcome.effect_id = 36
        else:
            unit.ActTeam = 0
            if target is not None:
                before_hp = target.HP
                value = self.rules.medicine(unit, target)
                unit.ExpGot += value
                outcome.targets.append(target)
                changes.append(UnitChange(
                    target, hp_delta=target.HP - before_hp,
                    text=f"-{abs(value)}", color=(255, 255, 200)))
                outcome.messages.append(f"{unit.Name} 为 {target.Name} 医疗 {value}")
            unit.PhysicalPower = clamp_int(unit.PhysicalPower - 5, 0,
                                           self.constants.PhysicalPower)
            outcome.effect_id = 0
        outcome.hits.append(ActionHit(changes))
        unit.Acted = 1
        outcome.acted = True
        if not outcome.messages:
            outcome.messages.append(f"{unit.Name} 行动")
        return outcome

    def _act_hidden_weapon(self, unit: BattleUnit, command: Command) -> ActionOutcome:
        item = self.content.item(command.item_id) if command.item_id is not None else None
        if item is None or item.ItemType != 4:
            return ActionOutcome(ActionKind.HIDDEN_WEAPON, unit, cancelled=True)
        unit.ActTeam = 1
        self.fill_select_layer(unit, ActionKind.HIDDEN_WEAPON)
        if not self.grid.can_select(command.action_x, command.action_y):
            return ActionOutcome(ActionKind.HIDDEN_WEAPON, unit, cancelled=True)
        target = self.grid.role_at(command.action_x, command.action_y)
        self.grid.cal_effect_layer(unit.X, unit.Y, command.action_x,
                                   command.action_y, None)
        self._face_actor(unit, command.action_x, command.action_y)
        outcome = ActionOutcome(ActionKind.HIDDEN_WEAPON, unit, title=item.Name,
                                effect_id=item.HiddenWeaponEffectID)
        outcome.effect_cells = [(command.action_x, command.action_y)]
        value = 0
        changes: list[UnitChange] = []
        timing_success = self._timing_success(command)
        outcome.timing_success = timing_success
        if target is not None:
            outcome.timing_roles = [target]
            value = self.rules.cal_hidden_weapon_hurt(unit, target, item)
            target.Show.BattleHurt = value
            outcome.targets.append(target)
            if self.expedition33:
                counters = self._build_counters([target])
                for _, counter_magic in counters:
                    if counter_magic is not None:
                        outcome.counter_magics.append(counter_magic.ID)
                        outcome.counter_effects.append(counter_magic.EffectID)
                blocked = unit.Team == 1 and timing_success
                if blocked:
                    reflect_hurt = value
                    target.Sheild += 1
                    value = 0
                    if unit.Sheild > 0:
                        unit.Sheild -= 1
                    elif reflect_hurt > 0:
                        counter_hurt = 0
                        for counter_role, counter_magic in counters:
                            if counter_role is not None and counter_magic is not None:
                                counter_hurt += self.rules.cal_magic_hurt(
                                    counter_role, unit, counter_magic)
                        if counter_hurt > 0:
                            reflect_hurt = counter_hurt
                        if reflect_hurt > 0:
                            unit.HP -= reflect_hurt
                            unit.Progress += trunc_div(-reflect_hurt, 5)
                            outcome.targets.append(unit)
                            changes.append(UnitChange(
                                unit, hp_delta=-reflect_hurt,
                                text=f"-{reflect_hurt}", color=(255, 20, 20)))
                    outcome.blocked = True
                    outcome.blocked_roles = [target]
                    outcome.messages.append(f"{unit.Name} 的暗器被格挡")
                elif target.Sheild > 0 and value > 0:
                    target.Sheild -= 1
                    value = 0
            if value > 0:
                target.HP -= value
                changes.insert(0, UnitChange(
                    target, hp_delta=-value, text=f"-{value}", color=(255, 20, 20)))
                outcome.messages.append(f"{unit.Name} 暗器{item.Name} 命中 {target.Name} -{value}")
            target.Show.clear()
        else:
            if self.expedition33 and unit.Team == 1 and timing_success:
                outcome.blocked = True
                if unit.Sheild > 0:
                    unit.Sheild -= 1
        outcome.hits.append(ActionHit(changes))
        unit.PhysicalPower = clamp_int(unit.PhysicalPower - 5, 0,
                                       self.constants.PhysicalPower)
        self.consume_item(unit, item.ID)
        unit.ExpGot += value
        unit.Acted = 1
        outcome.acted = True
        if not outcome.messages:
            outcome.messages.append(f"{unit.Name} 使用暗器{item.Name}")
        return outcome

    def _act_drug(self, unit: BattleUnit, command: Command) -> ActionOutcome:
        item = self.content.item(command.item_id) if command.item_id is not None else None
        if item is None or item.ItemType != 3:
            return ActionOutcome(ActionKind.DRUG, unit, cancelled=True)
        before_hp, before_mp, before_poison = unit.HP, unit.MP, unit.Poison
        self.rules.use_item(unit, item)
        changes = [UnitChange(unit,
                              hp_delta=unit.HP - before_hp,
                              mp_delta=unit.MP - before_mp,
                              poison_delta=unit.Poison - before_poison,
                              show_text=False)]
        outcome = ActionOutcome(ActionKind.DRUG, unit, acted=True, style=-1,
                                targets=[unit], hits=[ActionHit(changes)],
                                messages=[f"{unit.Name} 服用{item.Name}"])
        self.consume_item(unit, item.ID)
        unit.Acted = 1
        return outcome


def _sign(v: int) -> int:
    if v > 0:
        return 1
    if v < 0:
        return -1
    return 0
