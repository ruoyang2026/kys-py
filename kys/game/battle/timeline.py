"""Presentation timeline consuming ActionOutcome (B3.4).

Ported from BattleScene::actionAnimation / showNumberAnimation / clearDead and
the earlier B0 timeline. Rules are already resolved; this layer only drives
frames, effects, floating text, gradual bars and death fade.
"""
from __future__ import annotations

from dataclasses import dataclass

from .commands import ActionHit, ActionKind, ActionOutcome, UnitChange
from .grid import Towards, cal_towards


@dataclass
class FloatText:
    unit: object
    text: str
    color: tuple[int, int, int]
    age: int = 0
    ttl: int = 15


@dataclass
class ValueAnim:
    unit: object
    attr: str
    start: int
    delta: int
    age: int = 0
    duration: int = 6

    @property
    def value(self) -> int:
        if self.age >= self.duration:
            return self.start + self.delta
        return self.start + int(self.delta * self.age / self.duration)


class ActionTimeline:
    def __init__(self, outcome: ActionOutcome, frame_counts: list[int],
                 effect_frames: int = 0, face_towards: int = 1,
                 start_values: dict[int, tuple[int, int, int]] | None = None,
                 positions: dict[int, tuple[int, int]] | None = None,
                 expedition33: bool = False, rng=None, shake: int = 0):
        self.outcome = outcome
        self.actor = outcome.actor
        self.title = outcome.title
        self.frame_counts = list(frame_counts or [])
        self.expedition33 = bool(expedition33)
        self.rng = rng
        self.shake = max(0, int(shake))
        self.shake_x = 0
        self.shake_y = 0
        requested = outcome.style
        self.no_action = requested is None or requested < 0
        if self.no_action:
            self.style = 0
            self.frame_count = 0
        else:
            style = int(requested)
            valid = (0 <= style < 5 and style < len(self.frame_counts)
                     and self.frame_counts[style] > 0)
            if not valid and self.expedition33:
                style = next((i for i in range(5)
                              if i < len(self.frame_counts) and self.frame_counts[i] > 0), 0)
                valid = (style < len(self.frame_counts)
                         and self.frame_counts[style] > 0)
            if not (0 <= style < 5):
                style = 0
            self.style = style
            self.frame_count = (self.frame_counts[style]
                                if valid and style < len(self.frame_counts) else 0)
        self.base_pic = sum(
            self.frame_counts[i] * 4 for i in range(self.style)
            if i < len(self.frame_counts)
        )
        self.face_towards = face_towards
        self.hit_frame = self.frame_count // 2 if self.frame_count > 0 else 0
        self.effect_id = outcome.effect_id
        self.effect_frames = max(0, int(effect_frames)) if self.effect_id >= 0 else 0
        self.effect_cells = list(outcome.effect_cells)
        self.hits: list[ActionHit] = list(outcome.hits) or [ActionHit()]
        actor_pos = (positions or {}).get(id(outcome.actor))
        if actor_pos is None and outcome.actor is not None:
            actor_pos = (outcome.actor.X, outcome.actor.Y)
        min_dis = 9999
        max_dis = 0
        if actor_pos is not None:
            for cell in self.effect_cells:
                dis = abs(cell[0] - actor_pos[0]) + abs(cell[1] - actor_pos[1])
                min_dis = min(min_dis, dis)
                max_dis = max(max_dis, dis)
        if min_dis == 9999:
            min_dis = 0
            max_dis = 0
        self.cycle_len = max(1, self.hit_frame + self.effect_frames
                             + (max_dis - min_dis) + 1)
        self.cycle_index = 0
        self.t = 0
        self.current_frame = 0
        self.hit_applied = False
        self.effect_frame = -1
        self.action_active = True
        self.fading = False
        self.fade_started = False
        self.fade_alpha = 255
        self.done = False
        self.pending_sounds: list[str] = []
        self.floats: list[FloatText] = []
        self.anims: list[ValueAnim] = []
        self.hit_flash: dict[int, int] = {}
        self.positions = dict(positions or {})
        self.start_values = dict(start_values or {})
        self.shown: dict[int, list[int]] = {
            uid: [int(v[0]), int(v[1]), int(v[2])]
            for uid, v in self.start_values.items()
        }
        if outcome.actor is not None and id(outcome.actor) not in self.positions:
            self.positions[id(outcome.actor)] = (outcome.actor.X, outcome.actor.Y)
        self.dead_units = self._compute_dead_units()
        self.dead_ids = {id(u) for u in self.dead_units}

    def _compute_dead_units(self):
        totals: dict[int, int] = {}
        units: dict[int, object] = {}
        for hit in self.hits:
            for change in hit.changes:
                if change.hp_delta:
                    uid = id(change.unit)
                    totals[uid] = totals.get(uid, 0) + change.hp_delta
                    units[uid] = change.unit
        dead = []
        for uid, delta in totals.items():
            start = self.start_values.get(uid)
            if start is None:
                continue
            if start[0] > 0 and start[0] + delta <= 0:
                dead.append(units[uid])
        return dead

    @staticmethod
    def _attr_index(attr: str) -> int:
        if attr == "hp":
            return 0
        if attr == "mp":
            return 1
        return 2

    def display_value(self, unit, attr: str) -> int:
        values = self.shown.get(id(unit))
        if values is None:
            return max(0, int(getattr(unit, {"hp": "HP", "mp": "MP", "poison": "Poison"}[attr])))
        return max(0, values[self._attr_index(attr)])

    def position(self, unit) -> tuple[int, int]:
        pos = self.positions.get(id(unit))
        if pos is not None:
            return pos
        return unit.X, unit.Y

    def alpha_for(self, unit) -> int:
        if id(unit) in self.dead_ids and self.fading:
            return self.fade_alpha
        return 255

    def is_hit(self, unit) -> bool:
        return self.hit_flash.get(id(unit), 0) > 0

    def actor_pic(self) -> int | None:
        if not self.action_active or self.frame_count <= 0:
            return None
        frame = min(max(0, self.current_frame), self.frame_count - 1)
        return self.base_pic + self.frame_count * self.face_towards + frame

    def take_sounds(self) -> list[str]:
        sounds = self.pending_sounds
        self.pending_sounds = []
        return sounds

    def _start_anim(self, unit, attr: str, delta: int) -> None:
        if delta == 0:
            return
        uid = id(unit)
        if uid not in self.shown:
            self.shown[uid] = [int(unit.HP), int(unit.MP), int(unit.Poison)]
        idx = self._attr_index(attr)
        kept = []
        for anim in self.anims:
            if id(anim.unit) == uid and anim.attr == attr:
                self.shown[uid][idx] = anim.start + anim.delta
            else:
                kept.append(anim)
        self.anims = kept
        start = self.shown[uid][idx]
        self.anims.append(ValueAnim(unit, attr, start, delta))

    def _apply_hit(self, hit: ActionHit) -> None:
        for change in hit.changes:
            if change.hp_delta:
                self._start_anim(change.unit, "hp", change.hp_delta)
            if change.mp_delta:
                self._start_anim(change.unit, "mp", change.mp_delta)
            if change.poison_delta:
                self._start_anim(change.unit, "poison", change.poison_delta)
            if change.show_text and change.text:
                self.floats.append(FloatText(change.unit, change.text,
                                             change.color, age=0, ttl=15))
            if change.hp_delta < 0 or change.mp_delta < 0:
                self.hit_flash[id(change.unit)] = 3

    def _advance_animations(self) -> None:
        for anim in self.anims:
            anim.age += 1
            values = self.shown.setdefault(id(anim.unit),
                                           [int(anim.unit.HP), int(anim.unit.MP), int(anim.unit.Poison)])
            idx = self._attr_index(anim.attr)
            values[idx] = anim.value
        self.anims = [a for a in self.anims if a.age < a.duration]

    def _advance_floats(self) -> None:
        for f in self.floats:
            f.age += 1
        self.floats = [f for f in self.floats if f.age < f.ttl]

    def tick(self) -> bool:
        if self.done:
            return True
        self.current_frame = self.t
        self._advance_animations()
        self._advance_floats()
        for uid in list(self.hit_flash):
            self.hit_flash[uid] -= 1
            if self.hit_flash[uid] <= 0:
                del self.hit_flash[uid]
        if self.fading:
            self.shake_x = 0
            self.shake_y = 0
            self.fade_alpha -= 25
            if self.fade_alpha <= 0:
                self.fade_alpha = 0
                self.done = True
            return self.done
        if self.cycle_index < len(self.hits):
            t = self.t
            if t >= self.hit_frame and self.shake > 0 and self.rng is not None:
                self.shake_x = self.rng.rand_int(self.shake) - self.rng.rand_int(self.shake)
                self.shake_y = self.rng.rand_int(self.shake) - self.rng.rand_int(self.shake)
            else:
                self.shake_x = 0
                self.shake_y = 0
            if (self.cycle_index == 0 and t == 0
                    and self.outcome.kind == ActionKind.MAGIC
                    and self.outcome.sound_id is not None
                    and self.outcome.sound_id >= 0):
                self.pending_sounds.append(f"atk{int(self.outcome.sound_id):02d}")
            if t == 1 and self.frame_count > 0:
                self.pending_sounds.append(f"atk{int(self.style):02d}")
            if not self.hit_applied and t >= self.hit_frame:
                self.hit_applied = True
                self._apply_hit(self.hits[self.cycle_index])
                if self.effect_id >= 0:
                    self.pending_sounds.append(f"e{int(self.effect_id):02d}")
            if self.hit_applied and self.effect_id >= 0 and self.effect_frames > 0:
                self.effect_frame = t - self.hit_frame
            else:
                self.effect_frame = -1
            self.t += 1
            if self.t >= self.cycle_len:
                self.cycle_index += 1
                self.t = 0
                self.hit_applied = False
                self.effect_frame = -1
                if self.cycle_index >= len(self.hits):
                    self.action_active = False
                    self.shake_x = 0
                    self.shake_y = 0
                    if self.dead_ids:
                        self.fading = True
                        self.fade_started = True
                        self.fade_alpha = 255
                    elif not self.floats and not self.anims:
                        self.done = True
            return self.done
        if self.dead_ids and not self.fade_started:
            self.fading = True
            self.fade_started = True
            self.fade_alpha = 255
        elif not self.floats and not self.anims:
            self.done = True
        return self.done


class BlockAnimation:
    """Ported from BattleScene::blockAnimation and attackTimingSuccessAnimation."""

    TILE_W = 18
    TILE_H = 9

    def __init__(self, outcome: ActionOutcome, frame_counts_fn, effect_count_fn,
                 positions: dict[int, tuple[int, int]], mode: str | None = None):
        self.outcome = outcome
        self.actor = outcome.actor
        self.mode = mode or ("block" if outcome.blocked else "perfect")
        self.frame_counts_fn = frame_counts_fn
        self.effect_count_fn = effect_count_fn
        self.positions = dict(positions or {})
        if self.actor is not None and id(self.actor) not in self.positions:
            self.positions[id(self.actor)] = (self.actor.X, self.actor.Y)
        if self.mode == "block":
            self.roles = [u for u in outcome.blocked_roles]
            if not self.roles and not outcome.blocked_roles:
                self.roles = list(outcome.timing_roles)
            self.counter_effects = list(outcome.counter_effects)
            self.attack_frames = max(
                [8] + [max(1, int(effect_count_fn(eid)))
                       for eid in self.counter_effects
                       if int(effect_count_fn(eid)) > 0]
            )
            self.phase = "light"
            self.light_frames = 16
            self.dodge_frames = 8
            self.rush_frames = 8
            self.effect_frames = 0
        else:
            self.roles = [u for u in outcome.timing_roles]
            self.counter_effects = []
            self.phase = "back"
            self.light_frames = 0
            self.back_frames = 6
            self.rush_frames = 6
            count = (max(1, int(effect_count_fn(outcome.effect_id)))
                     if outcome.effect_id is not None and outcome.effect_id >= 0 else 0)
            self.skill_effect_count = count
            self.effect_frames = max(8, count) if count > 0 else 0
            self.attack_frames = 0
        self.frame = 0
        self.display_phase = self.phase
        self.display_frame = 0
        self.done = False
        self.offsets: dict[int, tuple[int, int]] = {}
        self.back_offsets: dict[int, tuple[int, int]] = {}
        self.role_states: dict[int, tuple[int, int, int]] = {}
        self.role_style: dict[int, int] = {}
        self.actor_state: tuple[int, int, int] | None = None
        self.pending_sounds = ["atk10"]
        self._init_roles()

    @staticmethod
    def _unit_cell(positions, unit):
        return positions.get(id(unit), (unit.X, unit.Y))

    def _px(self, cell):
        x, y = cell
        return ((x - y) * self.TILE_W, (x + y) * self.TILE_H)

    def _init_roles(self):
        actor_cell = self._unit_cell(self.positions, self.actor) if self.actor else (0, 0)
        for unit in self.roles:
            counts = self.frame_counts_fn(unit)
            style = -1
            for i in range(5):
                if i < len(counts) and counts[i] > 0:
                    style = i
                    break
            self.role_style[id(unit)] = style
            uc = self._unit_cell(self.positions, unit)
            tw = cal_towards(uc[0], uc[1], actor_cell[0], actor_cell[1])
            if tw == Towards.None_:
                tw = int(getattr(unit, "FaceTowards", 0))
            self.role_states[id(unit)] = (style, 0, tw)
            self.offsets[id(unit)] = (0, 0)
        if self.mode == "perfect" and self.actor is not None:
            counts = self.frame_counts_fn(self.actor)
            requested = self.outcome.style
            style = -1
            if 0 <= requested < 5 and requested < len(counts) and counts[requested] > 0:
                style = requested
            else:
                for i in range(5):
                    if i < len(counts) and counts[i] > 0:
                        style = i
                        break
            target_cell = None
            if self.roles:
                target_cell = self._unit_cell(self.positions, self.roles[0])
            elif self.outcome.effect_cells:
                target_cell = self.outcome.effect_cells[0]
            else:
                target_cell = actor_cell
            uc = self._unit_cell(self.positions, self.actor)
            tw = cal_towards(uc[0], uc[1], target_cell[0], target_cell[1])
            if tw == Towards.None_:
                tw = int(getattr(self.actor, "FaceTowards", 0))
            self.actor_state = (style, 0, tw)
            self.offsets[id(self.actor)] = (0, 0)

    def _perfect_target_px(self):
        valid = [u for u in self.roles if id(u) in self.positions or True]
        if valid:
            sums = [0, 0]
            for unit in valid:
                p = self._px(self._unit_cell(self.positions, unit))
                sums[0] += p[0]
                sums[1] += p[1]
            return sums[0] // len(valid), sums[1] // len(valid)
        cells = list(self.outcome.effect_cells)
        if cells:
            sums = [0, 0]
            for cell in cells:
                p = self._px(cell)
                sums[0] += p[0]
                sums[1] += p[1]
            return sums[0] // len(cells), sums[1] // len(cells)
        return self._px(self._unit_cell(self.positions, self.actor))

    def take_sounds(self):
        sounds = self.pending_sounds
        self.pending_sounds = []
        return sounds

    def position(self, unit):
        return self._unit_cell(self.positions, unit)

    def offset(self, unit):
        return self.offsets.get(id(unit), (0, 0))

    def role_pic(self, unit):
        counts = self.frame_counts_fn(unit)
        if self.mode == "perfect" and unit is self.actor:
            state = self.actor_state
        else:
            state = self.role_states.get(id(unit))
        if state is None:
            return None
        style, frame, face = state
        if style < 0 or style >= 5 or style >= len(counts) or counts[style] <= 0:
            return None
        base = sum(counts[i] * 4 for i in range(style) if i < len(counts))
        return base + counts[style] * face + int(frame)

    def _role_frame_count(self, unit):
        counts = self.frame_counts_fn(unit)
        style = self.role_style.get(id(unit), -1)
        if 0 <= style < len(counts) and counts[style] > 0:
            return max(1, counts[style])
        return 1

    def _set_role_state(self, unit, frame_index):
        style = self.role_style.get(id(unit), -1)
        state = self.role_states.get(id(unit), (style, 0, 0))
        self.role_states[id(unit)] = (style, frame_index, state[2])

    def _set_global_offsets(self):
        self.offsets = {id(u): (0, 0) for u in self.roles}
        if self.actor is not None:
            self.offsets[id(self.actor)] = (0, 0)

    def light_overlay(self):
        if self.mode == "block" and self.display_phase == "light":
            return self.display_frame, self.light_frames, self.roles
        return None

    def point_effects(self):
        if self.mode != "block" or self.display_phase != "effect":
            return []
        result = []
        for eid in self.counter_effects:
            count = int(self.effect_count_fn(eid))
            if count <= 0:
                continue
            result.append((eid, self.display_frame * count // self.attack_frames))
        return result

    def layer_effects(self):
        if self.mode != "perfect" or self.display_phase != "effect":
            return []
        eid = self.outcome.effect_id
        count = int(self.effect_count_fn(eid)) if eid is not None and eid >= 0 else 0
        if count <= 0:
            return []
        frame = self.display_frame * count // self.effect_frames
        return [(eid, frame, list(self.outcome.effect_cells))]

    def tick(self):
        if self.done:
            return True
        if self.mode == "block":
            return self._tick_block()
        return self._tick_perfect()

    def _tick_block(self):
        if self.phase == "light":
            self.display_phase = "light"
            self.display_frame = self.frame
            for unit in self.roles:
                fc = self._role_frame_count(unit)
                self._set_role_state(unit, self.frame % fc)
            self.frame += 1
            if self.frame >= self.light_frames:
                self.phase = "dodge"
                self.frame = 0
            return False
        if self.phase == "dodge":
            self.display_phase = "dodge"
            self.display_frame = self.frame
            progress = (self.frame + 1) / self.dodge_frames
            ac = self._px(self._unit_cell(self.positions, self.actor))
            for unit in self.roles:
                p1 = self._px(self._unit_cell(self.positions, unit))
                dx, dy = p1[0] - ac[0], p1[1] - ac[1]
                length = (dx * dx + dy * dy) ** 0.5
                if length < 1:
                    length = 1
                    dx, dy = 0, 1
                self.offsets[id(unit)] = (
                    int(dx / length * 48 * progress),
                    int(dy / length * 48 * progress),
                )
                fc = self._role_frame_count(unit)
                self._set_role_state(unit, self.frame % fc)
            self.frame += 1
            if self.frame >= self.dodge_frames:
                self.phase = "rush"
                self.frame = 0
                self.back_offsets = {uid: off for uid, off in self.offsets.items()}
            return False
        if self.phase == "rush":
            self.display_phase = "rush"
            self.display_frame = self.frame
            progress = (self.frame + 1) / self.rush_frames
            ac = self._px(self._unit_cell(self.positions, self.actor))
            for unit in self.roles:
                p1 = self._px(self._unit_cell(self.positions, unit))
                dx, dy = ac[0] - p1[0], ac[1] - p1[1]
                length = (dx * dx + dy * dy) ** 0.5
                if length < 1:
                    length = 1
                    dx, dy = 0, -1
                back_x, back_y = self.back_offsets.get(id(unit), (0, 0))
                tx = int(dx / length * 64)
                ty = int(dy / length * 64)
                self.offsets[id(unit)] = (
                    int(back_x + (tx - back_x) * progress),
                    int(back_y + (ty - back_y) * progress),
                )
                fc = self._role_frame_count(unit)
                self._set_role_state(unit, self.frame % fc)
            self.frame += 1
            if self.frame >= self.rush_frames:
                if self.attack_frames > 0:
                    self.phase = "effect"
                    self.frame = 0
                else:
                    self.done = True
            return False
        self.display_phase = "effect"
        self.display_frame = self.frame
        for unit in self.roles:
            fc = self._role_frame_count(unit)
            self._set_role_state(unit, self.frame * fc // self.attack_frames)
        self.frame += 1
        if self.frame >= self.attack_frames:
            self.done = True
        return False

    def _tick_perfect(self):
        if self.phase == "back":
            self.display_phase = "back"
            self.display_frame = self.frame
            progress = (self.frame + 1) / self.back_frames
            ac = self._px(self._unit_cell(self.positions, self.actor))
            tp = self._perfect_target_px()
            dx, dy = ac[0] - tp[0], ac[1] - tp[1]
            length = (dx * dx + dy * dy) ** 0.5
            if length < 1:
                length = 1
                dx, dy = 0, 1
            self.offsets[id(self.actor)] = (
                int(dx / length * 36 * progress),
                int(dy / length * 36 * progress),
            )
            style, _, face = self.actor_state
            counts = self.frame_counts_fn(self.actor)
            fc = max(1, counts[style]) if 0 <= style < len(counts) and counts[style] > 0 else 1
            self.actor_state = (style, self.frame % fc, face)
            self.frame += 1
            if self.frame >= self.back_frames:
                self.phase = "rush"
                self.frame = 0
                self.back_offsets = {id(self.actor): self.offsets[id(self.actor)]}
            return False
        if self.phase == "rush":
            self.display_phase = "rush"
            self.display_frame = self.frame
            progress = (self.frame + 1) / self.rush_frames
            ac = self._px(self._unit_cell(self.positions, self.actor))
            tp = self._perfect_target_px()
            dx, dy = tp[0] - ac[0], tp[1] - ac[1]
            length = (dx * dx + dy * dy) ** 0.5
            if length < 1:
                length = 1
                dx, dy = 0, -1
            back_x, back_y = self.back_offsets.get(id(self.actor), (0, 0))
            tx = int(dx / length * 72)
            ty = int(dy / length * 72)
            self.offsets[id(self.actor)] = (
                int(back_x + (tx - back_x) * progress),
                int(back_y + (ty - back_y) * progress),
            )
            style, _, face = self.actor_state
            counts = self.frame_counts_fn(self.actor)
            fc = max(1, counts[style]) if 0 <= style < len(counts) and counts[style] > 0 else 1
            self.actor_state = (style, self.frame % fc, face)
            self.frame += 1
            if self.frame >= self.rush_frames:
                if self.effect_frames > 0:
                    self.phase = "effect"
                    self.frame = 0
                else:
                    self.done = True
            return False
        self.display_phase = "effect"
        self.display_frame = self.frame
        style, _, face = self.actor_state
        counts = self.frame_counts_fn(self.actor)
        fc = max(1, counts[style]) if 0 <= style < len(counts) and counts[style] > 0 else 1
        self.actor_state = (style, self.frame * fc // self.effect_frames, face)
        self.frame += 1
        if self.frame >= self.effect_frames:
            self.done = True
        return False
