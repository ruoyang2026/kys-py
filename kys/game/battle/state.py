"""Runtime battle unit state, separated from static RoleDef content."""
from __future__ import annotations

from dataclasses import dataclass, field

from .model import MAX_MAGIC_LEVEL, MAX_MAGIC_LEVEL_INDEX, ROLE_MAGIC_COUNT, RoleDef, clamp_int


@dataclass
class ActionShowInfo:
    ShowStrings: list = field(default_factory=list)
    BattleHurt: int = 0
    ProgressChange: int = 0
    Effect: int = -1

    def clear(self) -> None:
        self.ShowStrings.clear()
        self.BattleHurt = 0
        self.ProgressChange = 0
        self.Effect = -1


@dataclass
class BattleUnit:
    ID: int = 0
    HeadID: int = 0
    IncLife: int = 0
    Name: str = ""
    Nick: str = ""
    Sexual: int = 0
    Team: int = 0
    Level: int = 1
    Exp: int = 0
    HP: int = 0
    MaxHP: int = 0
    Hurt: int = 0
    Poison: int = 0
    PhysicalPower: int = 0
    ExpForMakeItem: int = 0
    ExpForItem: int = 0
    Equip0: int = -1
    Equip1: int = -1
    EquipMagic: list[int] = field(default_factory=lambda: [-1, -1, -1, -1])
    EquipMagic2: list[int] = field(default_factory=lambda: [-1, -1, -1, -1])
    EquipItem: int = -1
    MPType: int = 0
    MP: int = 0
    MaxMP: int = 0
    Attack: int = 0
    Speed: int = 0
    Defence: int = 0
    Medicine: int = 0
    UsePoison: int = 0
    Detoxification: int = 0
    AntiPoison: int = 0
    Fist: int = 0
    Sword: int = 0
    Knife: int = 0
    Unusual: int = 0
    HiddenWeapon: int = 0
    Knowledge: int = 0
    Morality: int = 0
    AttackWithPoison: int = 0
    AttackTwice: int = 0
    Fame: int = 0
    IQ: int = 0
    PracticeItem: int = -1
    MagicID: list[int] = field(default_factory=lambda: [-1] * ROLE_MAGIC_COUNT)
    MagicLevel: list[int] = field(default_factory=lambda: [0] * ROLE_MAGIC_COUNT)
    TakingItem: list[int] = field(default_factory=lambda: [-1] * 4)
    TakingItemCount: list[int] = field(default_factory=lambda: [0] * 4)
    X: int = 0
    Y: int = 0
    FaceTowards: int = 0
    Dead: int = 0
    Moved: int = 0
    Acted: int = 0
    ActTeam: int = 0
    Progress: int = 0
    ExpGot: int = 0
    Auto: int = 0
    Sheild: int = 0
    SelectedMagic: int = -1
    AI_Action: int = -1
    AI_MoveX: int = 0
    AI_MoveY: int = 0
    AI_ActionX: int = 0
    AI_ActionY: int = 0
    AI_Magic: int = -1
    AI_Item: int = -1
    FightFrame: list[int] = field(default_factory=lambda: [-1, -1, -1, -1, -1])
    FightingFrame: int = 0
    Show: ActionShowInfo = field(default_factory=ActionShowInfo)

    @classmethod
    def from_role(cls, role: RoleDef, team: int = 0, x: int = 0, y: int = 0) -> "BattleUnit":
        return cls(
            ID=role.ID,
            HeadID=role.HeadID,
            IncLife=role.IncLife,
            Name=role.Name,
            Nick=role.Nick,
            Sexual=role.Sexual,
            Team=team,
            Level=role.Level,
            Exp=role.Exp,
            HP=role.HP,
            MaxHP=role.MaxHP,
            Hurt=role.Hurt,
            Poison=role.Poison,
            PhysicalPower=role.PhysicalPower,
            ExpForMakeItem=role.ExpForMakeItem,
            ExpForItem=role.ExpForItem,
            Equip0=role.Equip0,
            Equip1=role.Equip1,
            EquipMagic=list(role.EquipMagic),
            EquipMagic2=list(role.EquipMagic2),
            EquipItem=role.EquipItem,
            MPType=role.MPType,
            MP=role.MP,
            MaxMP=role.MaxMP,
            Attack=role.Attack,
            Speed=role.Speed,
            Defence=role.Defence,
            Medicine=role.Medicine,
            UsePoison=role.UsePoison,
            Detoxification=role.Detoxification,
            AntiPoison=role.AntiPoison,
            Fist=role.Fist,
            Sword=role.Sword,
            Knife=role.Knife,
            Unusual=role.Unusual,
            HiddenWeapon=role.HiddenWeapon,
            Knowledge=role.Knowledge,
            Morality=role.Morality,
            AttackWithPoison=role.AttackWithPoison,
            AttackTwice=role.AttackTwice,
            Fame=role.Fame,
            IQ=role.IQ,
            PracticeItem=role.PracticeItem,
            MagicID=list(role.MagicID),
            MagicLevel=list(role.MagicLevel),
            TakingItem=list(role.TakingItem),
            TakingItemCount=list(role.TakingItemCount),
            X=x,
            Y=y,
        )

    def get_role_magic_level_index(self, slot: int) -> int:
        level = int(int(self.MagicLevel[slot]) / 100)
        return clamp_int(level, 0, MAX_MAGIC_LEVEL_INDEX)

    def get_magic_level_index(self, magic_id: int) -> int:
        for i in range(ROLE_MAGIC_COUNT):
            if self.MagicID[i] == magic_id:
                return self.get_role_magic_level_index(i)
        return -1

    def get_magic_of_role_index(self, magic_id: int) -> int:
        for i in range(ROLE_MAGIC_COUNT):
            if self.MagicID[i] == magic_id:
                return i
        return -1

    def get_learned_magic_count(self) -> int:
        return sum(1 for magic_id in self.MagicID if magic_id > 0)

    def grow_magic_level(self, slot: int, amount: int) -> None:
        if 0 <= slot < ROLE_MAGIC_COUNT:
            self.MagicLevel[slot] = clamp_int(self.MagicLevel[slot] + amount, 0, MAX_MAGIC_LEVEL)
