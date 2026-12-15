"""Classic battle session state machine.

Ported from BattleScene::onEntrance/updateFrame/clearDead/checkResult/poisonEffect.
B3.3 keeps execution immediate; B3.4 will stage presentation over ActionOutcome.
"""
from __future__ import annotations

from .ai import AIPlanner
from .commands import ActionKind, Command, CommandService, ActionOutcome
from .content import ContentRepository
from .grid import BattleGrid, Towards, cal_distance, cal_towards, trunc_div
from .inventory import Inventory
from .model import clamp_int
from .rng import RandomSource, StdRandom
from .rules import BattleRules
from .state import BattleUnit


class BattleSession:
    def __init__(self, content: ContentRepository, grid: BattleGrid | None = None,
                 inventory: Inventory | None = None, rng: RandomSource | None = None,
                 field=None, units=None, semi_real: bool = False,
                 expedition33: bool = False, easy_block: bool = False):
        self.content = content
        self.semi_real = bool(semi_real)
        self.expedition33 = bool(expedition33)
        self.easy_block = bool(easy_block)
        self.rng = rng or StdRandom()
        if grid is None:
            grid = BattleGrid(field, units or [])
        self.grid = grid
        self.order = self.grid.units
        self.inventory = inventory or content.inventory()
        self.constants = content.rules()
        self.rules = BattleRules(content, self.rng, self.constants)
        self.commands = CommandService(content, self.rules, self.grid, self.inventory,
                                       expedition33=self.expedition33,
                                       easy_block=self.easy_block)
        self.ai = AIPlanner(self.commands, self.rules, self.grid, self.rng)
        self.acting: BattleUnit | None = None
        self.result = -1
        self.started = False
        self.round_no = 1
        self.friends: list[BattleUnit] = []

    def start(self) -> BattleUnit | None:
        if self.started:
            return self.acting
        for unit in self.order:
            self.set_role_init_state(unit)
            unit.Progress = 0
        for unit in self.order:
            self.face_towards_nearest(unit)
        self.friends = [u for u in self.order if u.Team == 0]
        self.sort_roles()
        self.result = -1
        self.round_no = 1
        self.started = True
        if self.semi_real:
            self.acting = None
        else:
            self.acting = self.order[0] if self.order else None
            self._refresh_actor()
        return self.acting

    def face_towards_nearest(self, unit: BattleUnit) -> None:
        nearest = None
        min_distance = 4096
        for other in self.order:
            if other is unit or other.Team == unit.Team or other.HP <= 0:
                continue
            dis = cal_distance(unit.X, unit.Y, other.X, other.Y)
            if dis < min_distance:
                nearest = other
                min_distance = dis
        if nearest is not None:
            tw = cal_towards(unit.X, unit.Y, nearest.X, nearest.Y)
            if tw != Towards.None_:
                unit.FaceTowards = tw

    @staticmethod
    def set_role_init_state(unit: BattleUnit) -> None:
        unit.Acted = 0
        unit.ExpGot = 0
        unit.Show.ShowStrings.clear()
        unit.Show.BattleHurt = 0
        unit.Show.ProgressChange = 0
        unit.Show.Effect = -1
        unit.FightingFrame = 0
        unit.Moved = 0
        unit.AI_Action = -1
        unit.Progress = 0
        unit.HP = clamp_int(unit.HP, trunc_div(unit.MaxHP, 10), unit.MaxHP)
        unit.MP = clamp_int(unit.MP, trunc_div(unit.MaxMP, 10), unit.MaxMP)
        unit.Sheild = 0
        if unit.Team == 1:
            unit.Sheild = trunc_div(unit.Level, 10) + 1
        unit.Auto = unit.Team
        if unit.Team == 1:
            unit.PhysicalPower = max(unit.PhysicalPower, 90)
            unit.HP = unit.MaxHP
            unit.MP = unit.MaxMP
            unit.Poison = 0
            unit.Hurt = 0

    def sort_roles(self) -> None:
        if self.semi_real:
            self.order.sort(key=lambda u: (u.Progress, u.ID, u.X, u.Y), reverse=True)
        else:
            self.order.sort(key=lambda u: (u.Speed, u.ID, u.X, u.Y), reverse=True)

    def reset_roles_act(self, increment_round: bool = True) -> None:
        for unit in self.order:
            unit.Acted = 0
            unit.Moved = 0
        if increment_round:
            self.round_no += 1

    def advance_atb(self) -> BattleUnit | None:
        if not self.semi_real or self.result >= 0 or not self.order:
            return None
        for unit in self.order:
            if unit.Progress > 1000:
                self.acting = unit
                return unit
        for unit in self.order:
            unit.Progress += trunc_div(unit.Speed, 4)
        return None

    def _refresh_actor(self) -> BattleUnit | None:
        if self.result >= 0 or not self.order:
            self.acting = None
            return None
        if self.semi_real:
            self.acting = None
            return None
        if self.order[0].Acted:
            self.reset_roles_act()
            self.sort_roles()
        self.acting = self.order[0] if self.order else None
        return self.acting

    def clear_dead(self) -> None:
        dead = [u for u in self.order if u.HP <= 0 or u.Dead]
        if not dead:
            return
        for unit in dead:
            unit.Dead = 1
            unit.Show.clear()
        for unit in dead:
            unit.X = -1
            unit.Y = -1
            unit.HP = 0
            unit.Dead = 1
        self.order[:] = [u for u in self.order
                         if u.HP > 0 and not u.Dead and u.X >= 0 and u.Y >= 0]

    def get_team_mate_count(self, team: int) -> int:
        return sum(1 for u in self.order if u.Team == team and not u.Dead)

    def check_result(self) -> int:
        team0 = self.get_team_mate_count(0)
        if team0 > 0 and team0 == len(self.order):
            return 0
        if team0 == 0 and len(self.order) > 0:
            return 1
        return -1

    @property
    def finished(self) -> bool:
        return self.result >= 0

    @property
    def winner(self) -> str:
        if self.result == 0:
            return "我方胜利"
        if self.result == 1:
            return "敌方胜利"
        return ""

    def execute(self, command: Command) -> ActionOutcome:
        outcome = self.commands.execute(command)
        actor = command.actor
        if actor.Acted:
            if self.semi_real:
                actor.Progress -= 1000
                self.reset_roles_act(increment_round=False)
            else:
                if self.order and self.order[0] is actor:
                    self.order.pop(0)
                    self.order.append(actor)
                elif actor in self.order:
                    self.order.remove(actor)
                    self.order.append(actor)
            if actor.HP > 0 and not actor.Dead:
                self.poison_effect(actor)
        self.clear_dead()
        self.result = self.check_result()
        if self.result < 0 and not self.order:
            self.result = 0
        self._refresh_actor()
        return outcome

    def poison_effect(self, unit: BattleUnit | None) -> None:
        if unit is None:
            return
        unit.Poison -= unit.AntiPoison
        unit.Poison = clamp_int(unit.Poison, 0, self.constants.Poison)
        unit.HP -= trunc_div(unit.Poison, 3)
        if unit.HP < 1:
            unit.HP = 1

    def ai_command(self, unit: BattleUnit | None = None) -> Command | None:
        unit = unit or self.acting
        if unit is None:
            return None
        if not unit.Moved:
            unit.AI_Action = -1
        kind = self.ai.auto_select(unit)
        if kind == ActionKind.MOVE:
            return Command(kind, unit, move_x=unit.AI_MoveX, move_y=unit.AI_MoveY)
        if kind == ActionKind.MAGIC:
            return Command(kind, unit, magic_id=unit.AI_Magic,
                           action_x=unit.AI_ActionX, action_y=unit.AI_ActionY)
        if kind in (ActionKind.USE_POISON, ActionKind.DETOXIFICATION,
                    ActionKind.MEDICINE, ActionKind.STATUS):
            return Command(kind, unit, action_x=unit.AI_ActionX, action_y=unit.AI_ActionY)
        if kind in (ActionKind.HIDDEN_WEAPON,):
            return Command(kind, unit, item_id=unit.AI_Item,
                           action_x=unit.AI_ActionX, action_y=unit.AI_ActionY)
        if kind == ActionKind.DRUG:
            return Command(kind, unit, item_id=unit.AI_Item)
        return Command(kind, unit)

    def end_turn(self, unit: BattleUnit) -> None:
        self.execute(Command(ActionKind.REST, unit))
