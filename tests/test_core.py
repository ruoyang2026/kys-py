import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from kys.core import events
from kys.core.config import clamp, sign
from kys.core.theme import Theme
from kys.framework.particles import Color4F, ParticleExample, ParticleSystem


def test_clamp_and_sign():
    assert clamp(5, 0, 3) == 3
    assert clamp(-1, 0, 3) == 0
    assert sign(10) == 1
    assert sign(-10) == -1
    assert sign(0) == 0


def test_map_key():
    assert events.map_key(__import__("pygame").K_LEFT) == events.K_LEFT
    assert events.map_key(__import__("pygame").K_a) == ord("a")


def test_theme_resolution(tmp_path):
    game = tmp_path / "game"
    game.mkdir()
    theme_file = tmp_path / "theme.json"
    theme_file.write_text(
        '{"scale": 2, "resource_root": "{game}/resource",'
        ' "groups": {"head": {"path": "art/head", "scale": 4}},'
        ' "aliases": {"ui/panel": ["title", 126]}}',
        encoding="utf-8",
    )
    theme = Theme(str(theme_file), str(game))
    path, scale, allow_zip = theme.group_location("head")
    assert path.endswith(os.path.join("art", "head"))
    assert scale == 4
    path, scale, _ = theme.group_location("item")
    assert path.endswith(os.path.join("resource", "item"))
    assert scale == 2
    assert theme.alias("ui/panel") == ("title", 126)
    assert theme.alias("missing") is None


def test_particle_emission_and_compaction():
    ps = ParticleSystem()
    ps.init_with_total_particles(100)
    ps.life = 1.0
    ps.life_var = 0.0
    ps.emission_rate = 0.0
    ps.add_particles(10)
    assert ps.particle_count == 10
    assert all(ps.ttl[i] > 0 for i in range(10))
    ps.ttl[:5] = 0.0
    ps.update(0.001)
    assert ps.particle_count == 5


def test_particle_styles():
    rain = ParticleExample(ParticleExample.RAIN)
    assert rain.total_particles == 1000
    assert rain.start_size == 4.0
    assert rain.emission_rate == 20
    fire = ParticleExample(ParticleExample.FIRE)
    assert fire.total_particles == 250
    assert fire.gravity == (0, 0)


def test_particle_color_mix():
    ps = ParticleSystem()
    ps.init_with_total_particles(8)
    ps.life = 1.0
    ps.life_var = 0.0
    ps.start_color = Color4F(1.0, 0.0, 0.0, 1.0)
    ps.end_color = Color4F(0.0, 0.0, 1.0, 0.0)
    ps.emission_rate = 0.0
    ps.add_particles(4)
    assert abs(float(ps.colorR[0]) - 1.0) < 0.001
    ps.update(0.5)
    assert float(ps.colorR[0]) < 0.6
    assert float(ps.colorB[0]) > 0.4


def test_config_roundtrip(tmp_path):
    from kys.core.config import Config

    path = tmp_path / "kysmod.ini"
    path.write_text("[game]\nbattle_mode = 1\n", encoding="utf-8")
    cfg = Config(str(path))
    assert cfg.get_int("game", "battle_mode", 0) == 1
    cfg.set("game", "battle_mode", 3)
    cfg.set("music", "volume", 20)
    assert cfg.save()
    again = Config(str(path))
    assert again.get_int("game", "battle_mode", 0) == 3
    assert again.get_int("music", "volume", 0) == 20


def test_rules_defaults():
    from kys.game.rules import Rules

    rules = Rules.get()
    assert rules.max_values["Level"] == 30
    assert rules.money_item_id == 174
    assert rules.compass_item_id == 182
