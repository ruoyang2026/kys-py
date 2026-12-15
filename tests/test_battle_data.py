import os
import sys

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from kys.game.battle import (
    BattleConstants,
    BattleFieldDef,
    BattleInfoDef,
    DictContentRepository,
    ItemDef,
    ItemStack,
    MagicDef,
    MemoryInventory,
    RoleDef,
    SaveContentRepository,
    SaveInventory,
    ScriptedRandom,
    StdRandom,
    item_from_row,
)
from kys.game.rules import DEFAULTS
from kys.game.save import Save

GAME = os.environ.get("KYS_GAME", os.path.join(ROOT, "assets", "game"))


def test_magic_derived_rules():
    magic = MagicDef(ID=5, Name="测试", NeedMP=100, HurtType=1,
                     Attack=(1, 2, 3, 4, 5, 6, 7, 8, 9, 10),
                     HurtMP=(10, 20, 30, 40, 50, 60, 70, 80, 90, 100))
    assert [magic.cal_need_mp(i) for i in range(4)] == [100, 100, 200, 200]
    assert magic.cal_need_mp(9) == 500
    assert MagicDef(NeedMP=0).cal_need_mp(5) == 0
    assert magic.cal_max_level_index_by_mp(0, 9) == 0
    assert magic.cal_max_level_index_by_mp(199, 9) == 0
    assert magic.cal_max_level_index_by_mp(200, 9) == 1
    assert magic.cal_max_level_index_by_mp(399, 9) == 1
    assert magic.cal_max_level_index_by_mp(400, 9) == 3
    assert magic.cal_max_level_index_by_mp(99999, 2) == 2
    assert magic.cal_max_level_index_by_mp(99999, 20) == 9
    assert MagicDef(NeedMP=0).cal_max_level_index_by_mp(123, 5) == 5
    assert MagicDef(NeedMP=0).cal_max_level_index_by_mp(123, -3) == 0


def test_role_magic_helpers():
    role = RoleDef(
        MagicID=(1, 2, -1, 0, 7, -1, -1, -1, -1, -1),
        MagicLevel=(0, 250, 0, 100, 1000, 0, 0, 0, 0, 0),
    )
    assert role.get_learned_magic_count() == 3
    assert role.get_magic_of_role_index(2) == 1
    assert role.get_magic_of_role_index(99) == -1
    assert role.get_magic_level_index(1) == 0
    assert role.get_magic_level_index(2) == 2
    assert role.get_magic_level_index(7) == 9
    assert role.get_magic_level_index(99) == -1
    assert role.get_learned_magic_slots() == [0, 1, 4]


def test_battle_constants_defaults_and_mapping():
    c = BattleConstants.from_mapping({})
    for name, value in DEFAULTS.items():
        assert getattr(c, name) == value
    c2 = BattleConstants.from_mapping({"PhysicalPower": 80, "Poison": 60, "Level": 50})
    assert c2.max_physical_power == 80
    assert c2.max_poison == 60
    assert c2.Level == 50


def test_std_random_deterministic_and_range():
    a = StdRandom(12345)
    b = StdRandom(12345)
    seq_a = [a.rand() for _ in range(5)]
    seq_b = [b.rand() for _ in range(5)]
    assert seq_a == seq_b
    assert all(0.0 <= v < 1.0 for v in seq_a)
    a.set_seed(12345)
    assert [a.rand() for _ in range(5)] == seq_a
    assert all(0 <= a.rand_int(7) < 7 for _ in range(50))
    assert all(3 <= a.rand_int_range(3, 9) < 9 for _ in range(50))
    a.set_seed(1)
    b.set_seed(1)
    assert [a.rand_int(1000) for _ in range(20)] == [b.rand_int(1000) for _ in range(20)]


def test_scripted_random_matches_cpp_conversion():
    rng = ScriptedRandom([0.99, 0.0, 0.5])
    assert rng.rand_int(10) == 9
    assert rng.rand_int(10) == 0
    assert rng.rand_int_range(5, 8) == 6
    with pytest.raises(RuntimeError):
        rng.rand()
    rng.set_seed(0)
    assert rng.rand() == 0.99
    rng.set_seed(0)
    assert [rng.rand(), rng.rand()] == [0.99, 0.0]


def test_item_from_row_legacy_and_modern_schema():
    legacy_keys = (["编号", "物品名"] + [f"物品名无用{i}" for i in range(1, 11)]
                   + ["物品说明"])
    legacy_keys += [f"f{i}" for i in range(59)]
    legacy_values = [7, "药", *(["x"] * 10), "恢复生命"] + [0] * 59
    legacy_values[13 + 9] = 30
    legacy_values[13 + 32] = 99
    legacy_values[13 + 49] = 11
    legacy_values[13 + 54] = 3
    legacy = dict(zip(legacy_keys, legacy_values))
    item = item_from_row(legacy)
    assert item.ID == 7
    assert item.Name == "药"
    assert item.Introduction == "恢复生命"
    assert item.AddHP == 30
    assert item.OnlySuitableRole == 99
    assert item.MakeItem[0] == 11
    assert item.MakeItemCount[0] == 3

    modern_keys = ["编号", "物品名", "物品说明"] + [f"g{i}" for i in range(59)]
    modern_values = [8, "剑", "兵器"] + [0] * 59
    modern_values[3 + 9] = 15
    modern_values[3 + 49:3 + 54] = [-1, -1, -1, -1, -1]
    modern = dict(zip(modern_keys, modern_values))
    item2 = item_from_row(modern)
    assert item2.ID == 8
    assert item2.Name == "剑"
    assert item2.Introduction == "兵器"
    assert item2.AddHP == 15
    assert item2.MakeItem == (-1, -1, -1, -1, -1)


def test_memory_inventory_matches_save_semantics():
    inv = MemoryInventory([(5, 2), (9, 4)], slots=4)
    assert inv.count(5) == 2
    assert inv.add(5, 3) == 0
    assert inv.count(5) == 5
    assert inv.add(7, 1) == 0
    assert inv.entries() == [ItemStack(5, 5), ItemStack(9, 4), ItemStack(7, 1)]
    assert inv.remove(5, 6) is False
    assert inv.count(5) == 0
    assert inv.remove(9, 2) is True
    assert inv.count(9) == 2


def test_dict_content_repository_contract():
    role = RoleDef(ID=10, Name="侠客", MaxHP=100, MagicID=(3, -1, -1, -1, -1, -1, -1, -1, -1, -1),
                   MagicLevel=(250,) + (0,) * 9)
    magic = MagicDef(ID=3, Name="掌法", AttackAreaType=0, NeedMP=10,
                     Attack=(20,) * 10, SelectDistance=(1,) * 10)
    item = ItemDef(ID=20, Name="金创药", ItemType=3, AddHP=50)
    info = BattleInfoDef(ID=4, Name="战斗", BattleFieldID=6, Exp=100)
    field = BattleFieldDef(ID=6, earth=(1,) * 4096, building=(0,) * 4096)
    inv = MemoryInventory([(20, 2)])
    repo = DictContentRepository([role], [magic], [item], [info], [field],
                                 constants=BattleConstants(PhysicalPower=88),
                                 inventory=inv)
    assert repo.role(10) == role
    assert repo.magic(3) == magic
    assert repo.item(20) == item
    assert repo.battle_info(4) == info
    assert repo.battle_field(6) == field
    assert repo.rules().PhysicalPower == 88
    assert repo.all_roles() == [role]
    assert repo.inventory().count(20) == 2
    assert repo.role(999) is None
    assert repo.magic(999) is None
    assert repo.item(999) is None
    assert repo.battle_info(999) is None
    assert repo.battle_field(999) is None


@pytest.mark.skipif(not os.path.exists(os.path.join(GAME, "save", "0.zip")),
                    reason="no save data")
def test_save_content_repository_real_data():
    save = Save(GAME)
    assert save.load(0)
    repo = SaveContentRepository(save, game_dir=GAME)
    assert len(repo.all_roles()) == len(save.role_list)
    raw_role = save.role_by_id[0]
    role = repo.role(0)
    assert isinstance(role, RoleDef)
    assert role.ID == 0
    assert role.Name == str(raw_role["Name"])
    assert role.Attack == int(raw_role["Attack"])
    assert role.MagicID[0] == int(raw_role["MagicID0"])
    assert role.TakingItem == tuple(int(raw_role[f"TakingItem{i}"]) for i in range(4))
    assert len(role.MagicID) == 10 and len(role.MagicLevel) == 10
    assert role.get_magic_level_index(int(raw_role["MagicID0"])) == 0

    magic_id = next(int(list(row.values())[0]) for row in save.magics
                    if int(list(row.values())[0]) > 0)
    magic = repo.magic(magic_id)
    assert isinstance(magic, MagicDef)
    assert repo.magic(0) is None
    assert len(magic.Attack) == 10
    assert len(magic.SelectDistance) == 10
    assert len(magic.AttackDistance) == 10
    assert len(magic.AddMP) == 10
    assert len(magic.HurtMP) == 10

    item = repo.item(174)
    assert isinstance(item, ItemDef)
    assert item.Name == save.item_name(174)
    assert item.Introduction == save.item_intro(174)
    assert all(len(getattr(item, f)) == 5 for f in ("MakeItem", "MakeItemCount"))

    info = repo.battle_info(0)
    assert isinstance(info, BattleInfoDef)
    assert info.ID == 0 and info.Exp == 150 and info.Music == 5
    assert info.BattleFieldID == 0
    assert info.TeamMate[0] == 0 and info.Enemy[0] == 1

    field = repo.battle_field(0)
    assert isinstance(field, BattleFieldDef)
    assert len(field.earth) == 4096 and len(field.building) == 4096
    assert any(field.earth)

    rules = repo.rules()
    assert rules.Level == 30
    inv = repo.inventory()
    assert isinstance(inv, SaveInventory)
    assert sum(1 for iid, cnt in save.bag if int(iid) >= 0 and int(cnt) > 0) == len(inv.entries())
