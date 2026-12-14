import random
import sys

sys.path.insert(0, r"E:\ai-ad\gamer\kys-py")
from kys.core.config import GameUtil
from kys.core.engine import Engine
from kys.core.font import Font
from kys.core.textures import TextureManager
from kys.core.theme import Theme
from kys.core import events
from kys.game.battle import BattleScene

game_dir = r"E:\ai-ad\gamer\kys-cpp-4in1\game"
game = GameUtil.init(game_dir)
theme = Theme(r"E:\ai-ad\gamer\kys-py\assets\default\theme.json", game.PATH())
eng = Engine.get_instance()
eng.init(1280, 720, "probe")
TextureManager.get_instance().set_theme(theme)
Font.get_instance().set_fonts(theme.font_main, theme.font_fallback)

random.seed(5)
sc = BattleScene(0, 5)
sc.on_entrance()
for u in sc.units:
    if not u.ally:
        u.hp = 1

state = None
for i in range(3000):
    if sc.phase == "command":
        state = ("command", sc.pending.name, sc.pending.ally)
        break
    sc._step_frame(0.0)
print("state:", state)

if state:
    sc.deal_event(events.Event(events.EVENT_KEY_DOWN, key=ord("1")))
    print("after 1:", sc.phase, "targets", len(sc.targets))
    sc.deal_event(events.Event(events.EVENT_KEY_DOWN, key=events.K_RETURN))
    act = sc.action
    print("action started:", act is not None, "style", act["style"], "frames", act["frames"],
          "hit", act["hit"], "eft", act["eft"], "eft_frames", act["eft_frames"], "cycle", act["cycle"])
    target = act["target"]
    hp0 = target.hp
    hit_damage = False
    effect_drawn = False
    for i in range(80):
        sc._step_frame(0.0)
        if target.hp != hp0:
            hit_damage = True
        if sc.action is not None and sc.action["t"] >= sc.action["hit"]:
            effect_drawn = True
        if sc.action is None:
            break
    print("hit_damage:", hit_damage, "effect_window:", effect_drawn,
          "fading:", sc.fading, "fade_alpha:", sc.fade_alpha)
    for i in range(60):
        sc._step_frame(0.0)
    print("after fade: dead removed:", all(u.removed for u in sc.units if u.hp <= 0),
          "fading:", sc.fading)
