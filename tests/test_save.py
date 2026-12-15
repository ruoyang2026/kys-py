import os
import sys

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from kys.game.save import Save

GAME = os.environ.get("KYS_GAME", os.path.join(ROOT, "assets", "game"))


@pytest.mark.skipif(not os.path.exists(os.path.join(GAME, "save", "0.zip")),
                    reason="no save data")
def test_save_base_and_submaps():
    save = Save(GAME)
    assert save.load(0)
    assert 0 <= save.base.MainMapX < 480
    assert 0 <= save.base.MainMapY < 480
    assert len(save.submaps) >= 80
    assert len(save.submap_layers) == len(save.submaps)
    assert len(save.submap_layers[0]) == 6
    assert len(save.submap_layers[0][0]) == 64 * 64
    info = save.submap_info(0)
    assert "ID" in info and "MainEntranceX1" in info
    ev = save.submap_event(0, 1)
    assert ev is None or len(ev) == 11
    assert save.role_by_id
    role = next(iter(save.role_by_id.values()))
    assert isinstance(role.get("Name"), str)
    assert isinstance(save.item_name(0), str)
    assert isinstance(save.item_intro(0), str)


@pytest.mark.skipif(not os.path.exists(os.path.join(GAME, "save", "0.zip")),
                    reason="no save data")
def test_save_write_roundtrip(tmp_path):
    import shutil
    from kys.game.save import Save

    game = tmp_path / "game"
    (game / "save").mkdir(parents=True)
    shutil.copy(os.path.join(GAME, "save", "0.zip"), game / "save" / "0.zip")
    save = Save(str(game))
    assert save.load(0)
    save.base.MainMapX = 123
    save.base.MainMapY = 45
    save.bag[0] = (77, 9)
    assert save.write(1, base=save.base, bag=save.bag)
    again = Save(str(game))
    assert again.load(1)
    assert again.base.MainMapX == 123
    assert again.base.MainMapY == 45
    assert tuple(again.bag[0]) == (77, 9)


@pytest.mark.skipif(not os.path.exists(os.path.join(GAME, "save", "0.zip")),
                    reason="no save data")
def test_save_write_roles(tmp_path):
    import shutil
    from kys.game.save import Save

    game = tmp_path / "game"
    (game / "save").mkdir(parents=True)
    shutil.copy(os.path.join(GAME, "save", "0.zip"), game / "save" / "0.zip")
    save = Save(str(game))
    assert save.load(0)
    rid = next(iter(save.role_by_id))
    save.role_by_id[rid]["HP"] = 7
    save.role_by_id[rid]["MaxHP"] = 99
    assert save.write(2, roles=save.role_list)
    again = Save(str(game))
    assert again.load(2)
    assert int(again.role_by_id[rid]["HP"]) == 7
    assert int(again.role_by_id[rid]["MaxHP"]) == 99


@pytest.mark.skipif(not os.path.exists(os.path.join(GAME, "save", "0.zip")),
                    reason="no save data")
def test_money_and_bag_write(tmp_path):
    import shutil
    from kys.game.save import Save

    game = tmp_path / "game"
    (game / "save").mkdir(parents=True)
    shutil.copy(os.path.join(GAME, "save", "0.zip"), game / "save" / "0.zip")
    save = Save(str(game))
    assert save.load(0)
    save.bag[0] = (174, 1000)
    save.add_item(5, 2)
    assert save.bag_count(174) == 1000
    assert save.spend_money(100)
    assert save.bag_count(174) == 900
    assert save.bag_count(5) >= 2
    assert save.write(4, bag=save.bag)
    again = Save(str(game))
    assert again.load(4)
    assert again.bag_count(174) == 900


@pytest.mark.skipif(not os.path.exists(os.path.join(GAME, "save", "0.zip")),
                    reason="no save data")
def test_save_write_magic_submap_layers(tmp_path):
    import shutil
    from kys.game.save import Save

    game = tmp_path / "game"
    (game / "save").mkdir(parents=True)
    shutil.copy(os.path.join(GAME, "save", "0.zip"), game / "save" / "0.zip")
    save = Save(str(game))
    assert save.load(0)
    mag = save.magics[0]
    key = list(mag.keys())[2]
    old = int(mag.get(key) or 0)
    mag[key] = old + 1
    save.submap_layers[0][0][0] = 1234
    assert save.write(6, magics=save.magics, submap_layers=save.submap_layers,
                      submap_events=save.submap_events)
    again = Save(str(game))
    assert again.load(6)
    assert int(again.magics[0][key]) == old + 1
    assert int(again.submap_layers[0][0][0]) == 1234


@pytest.mark.skipif(not os.path.exists(os.path.join(GAME, "save", "0.zip")),
                    reason="no save data")
def test_story_persist_roundtrip(tmp_path):
    import shutil
    from kys.game.save import Save

    game = tmp_path / "game"
    (game / "save").mkdir(parents=True)
    shutil.copy(os.path.join(GAME, "save", "0.zip"), game / "save" / "0.zip")
    save = Save(str(game))
    assert save.load(0)
    story = {"flags": {"intro": 1}, "done": ["base/intro_house"]}
    assert save.write(0, story=story)
    again = Save(str(game))
    assert again.load(0)
    assert again.story["flags"]["intro"] == 1
    assert again.story["done"] == ["base/intro_house"]
