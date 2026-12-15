import argparse
import os
import sys

import pygame

ROOT = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ROOT)

from kys.core.audio import Audio
from kys.core.config import GameUtil
from kys.core.engine import Engine
from kys.core.font import Font
from kys.core.textures import TextureManager
from kys.core.theme import Theme
from kys.game.title import TitleScene


def parse_size(text: str):
    try:
        w, h = text.lower().split("x")
        return int(w), int(h)
    except Exception:
        return 1280, 720


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="kys-py framework")
    local_game = os.path.join(ROOT, "assets", "game")
    parser.add_argument("game_dir", nargs="?",
                        default=os.environ.get("KYS_GAME_DIR", local_game))
    parser.add_argument("--theme", default="")
    parser.add_argument("--demo", action="store_true")
    parser.add_argument("--map", action="store_true")
    parser.add_argument("--tile-scale", type=int, default=0)
    parser.add_argument("--pos", default="")
    parser.add_argument("--slot", type=int, default=-1)
    parser.add_argument("--submap", type=int, default=-1)
    parser.add_argument("--ui", action="store_true")
    parser.add_argument("--no-debug", action="store_true")
    parser.add_argument("--battle", action="store_true")
    parser.add_argument("--classic", action="store_true")
    parser.add_argument("--battle-mode", type=int, default=-1)
    parser.add_argument("--battle-map", type=int, default=5)
    parser.add_argument("--battle-speed", type=float, default=1.0)
    parser.add_argument("--battle-seed", type=int, default=-1)
    parser.add_argument("--battle-auto", action="store_true")
    parser.add_argument("--battle-debug", action="store_true")
    parser.add_argument("--battle-scenario", default="")
    parser.add_argument("--expedition33", action="store_true")
    parser.add_argument("--easy-block", action="store_true")
    parser.add_argument("--shot", default="")
    parser.add_argument("--frames", type=int, default=0)
    parser.add_argument("--size", default="")
    parser.add_argument("--pointer", default="")
    args = parser.parse_args(argv)

    game = GameUtil.init(os.path.abspath(args.game_dir))
    from kys.game.rules import Rules

    Rules.load(game)
    from kys.game.save import Save

    Save.MONEY_ITEM_ID = Rules.get().money_item_id
    game_dir = os.path.abspath(args.game_dir)
    theme_path = args.theme or os.path.join(ROOT, "assets", "default", "theme.json")
    theme = Theme(theme_path if os.path.exists(theme_path) else None, game_dir)

    if args.size:
        ui_w, ui_h = parse_size(args.size)
    else:
        ui_w = int(theme.ui.get("width", 1280))
        ui_h = int(theme.ui.get("height", 720))

    title = game.get_str("game", "title", "All Heroes in Kam Yung Stories")
    eng = Engine.get_instance()
    if eng.init(ui_w, ui_h, title, game.get_int("game", "fullscreen", 0)) != 0:
        return 1

    tm = TextureManager.get_instance()
    tm.set_load_from_path(game.get_int("game", "png_from_path", 0))
    tm.set_load_all(game.get_int("game", "load_all_png", 0))
    tm.set_theme(theme)

    font = Font.get_instance()
    font.set_fonts(theme.font_main, theme.font_fallback)
    font.set_simplified(game.get_int("game", "simplified_chinese", 1))

    audio = Audio.get_instance()
    audio.init(theme, os.path.abspath(args.game_dir))
    audio.set_volume(game.get_int("music", "volume", 50))
    audio.set_volume_wav(game.get_int("music", "volumewav", 50))

    if args.shot:
        eng.shot_path = args.shot
        eng.shot_after = args.frames or 30

    if args.pointer:
        px, py = (int(v) for v in args.pointer.split(","))
        pygame.event.post(pygame.event.Event(pygame.MOUSEMOTION, pos=(px, py), rel=(0, 0), buttons=(0, 0, 0)))

    if args.ui:
        pygame.event.post(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_ESCAPE,
                                             mod=0, unicode="\x1b", scancode=0))

    if args.classic:
        from kys.game.classic import ClassicBattle

        mode = args.battle_mode if args.battle_mode >= 0 else game.get_int("game", "battle_mode", 0)
        scene = ClassicBattle(
            args.battle_map,
            seed=args.battle_seed,
            speed=args.battle_speed,
            auto=args.battle_auto,
            debug=args.battle_debug,
            scenario=args.battle_scenario or None,
            semi_real=(mode == 1),
            expedition33=(args.expedition33 or game.get_int("game", "expedition33", 0) != 0),
            easy_block=(args.easy_block or game.get_int("game", "easy_block", 0) != 0),
        )
    elif args.battle:
        from kys.game.battle import BattleScene

        mode = args.battle_mode if args.battle_mode >= 0 else game.get_int("game", "battle_mode", 0)
        if args.battle_seed >= 0:
            import random as _random

            _random.seed(args.battle_seed)
        scene = BattleScene(mode, args.battle_map)
        scene.speed_mult = max(0.25, args.battle_speed)
    elif args.submap >= 0:
        from kys.game.save import Save
        from kys.game.subscene import SubScene

        save = Save(args.game_dir)
        slot = args.slot if args.slot >= 0 else 0
        if not save.load(slot):
            print(f"cannot load save slot {slot}")
            return 1
        index = args.submap
        for i in range(len(save.submaps)):
            if int(save.submap_info(i).get("ID", -1)) == args.submap:
                index = i
                break
        from kys.game.story import StoryManager

        StoryManager.instance().init(save, None)
        scene = SubScene(save, index)
        if args.pos:
            x, y = (int(v) for v in args.pos.split(","))
            scene.man_x, scene.man_y = x, y
    elif args.map:
        from kys.game.mainmap import MainMapScene

        scene = MainMapScene()
        if args.tile_scale:
            scene.force_tile_scale = args.tile_scale
        if args.slot >= 0:
            scene.slot = args.slot
        if args.pos:
            x, y = (int(v) for v in args.pos.split(","))
            scene.man_x, scene.man_y = x, y
    elif args.demo:
        from kys.game.demo import DemoScene

        scene = DemoScene()
    else:
        scene = TitleScene()
    if args.no_debug and hasattr(scene, "debug"):
        scene.debug = False
    scene.run()
    return 0


if __name__ == "__main__":
    sys.exit(main())
