"""Formal Event battle helpers: BattleInfo setup + headless resolution."""
from __future__ import annotations

from .engine import BattleSession
from .grid import BattleGrid
from .rng import StdRandom
from .settlement import BattleSettlement, settle_battle, sync_units_to_save
from .setup import BattleSetup, formal_battle_setup


def run_formal_battle_headless(content, save, battle_info,
                               get_exp: bool = False, seed: int | None = None,
                               max_steps: int = 2000, ally_ids=None
                               ) -> tuple[BattleSession, BattleSetup, BattleSettlement]:
    setup = formal_battle_setup(content, battle_info, save=save,
                                inventory=content.inventory(), ally_ids=ally_ids)
    grid = BattleGrid(setup.field, setup.units)
    session = BattleSession(content, grid, inventory=setup.inventory,
                            rng=StdRandom(setup.seed if seed is None else seed))
    session.start()
    if setup.auto_allies:
        for unit in session.order:
            if unit.Team == 0:
                unit.Auto = 1
    steps = 0
    while not session.finished and steps < max_steps:
        actor = session.acting
        if actor is None:
            break
        command = session.ai_command(actor)
        if command is None:
            break
        session.execute(command)
        steps += 1
    if session.finished:
        settlement = settle_battle(session, int(battle_info.Exp),
                                   fail_exp=bool(get_exp))
    else:
        settlement = BattleSettlement(result=session.result,
                                      exp_pool=int(battle_info.Exp))
    sync_units_to_save(save, session.friends)
    refresh = getattr(content, "refresh", None)
    if callable(refresh):
        refresh()
    return session, setup, settlement
