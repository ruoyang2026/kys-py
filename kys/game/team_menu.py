"""Ported from src/TeamMenu.cpp (mode 1: multi-select team before battle)."""
from __future__ import annotations

from ..core import events
from ..core.engine import Engine
from ..core.font import Font
from ..core.textures import RenderInfo, TextureManager
from ..framework.node import RunNode


class TeamSelectMenu(RunNode):
    def __init__(self, save):
        super().__init__()
        self.save = save
        self.dark_ = 1
        self.roles: list[tuple[int, dict]] = []
        rows = getattr(save, "role_by_id", {})
        team = getattr(getattr(save, "base", None), "Team", [])
        for rid in team:
            rid = int(rid)
            if rid < 0:
                continue
            row = rows.get(rid)
            if row is not None:
                self.roles.append((rid, row))
        self.selected: set[int] = set()
        self.cursor = 0
        self.result_ids: list[int] | None = None
        self.message = ""

    @property
    def item_count(self) -> int:
        return len(self.roles) + 2

    def toggle(self, index: int) -> None:
        if 0 <= index < len(self.roles):
            rid = self.roles[index][0]
            if rid in self.selected:
                self.selected.remove(rid)
            else:
                self.selected.add(rid)

    def toggle_all(self) -> None:
        all_selected = len(self.selected) == len(self.roles) and len(self.roles) > 0
        if all_selected:
            self.selected.clear()
        else:
            self.selected = {rid for rid, _ in self.roles}

    def confirm(self) -> bool:
        if not self.selected:
            self.message = "请至少选择一名出战角色"
            return False
        self.result_ids = [rid for rid, _ in self.roles if rid in self.selected]
        self.exit_with_result(0)
        return True

    def cancel(self) -> None:
        self.result_ids = None
        self.exit_with_result(-1)

    def deal_event(self, e):
        if e.type != events.EVENT_KEY_DOWN:
            return
        count = self.item_count
        if e.key in (events.K_UP, events.K_LEFT):
            self.cursor = (self.cursor - 1) % count
            self.message = ""
        elif e.key in (events.K_DOWN, events.K_RIGHT):
            self.cursor = (self.cursor + 1) % count
            self.message = ""
        elif e.key in (events.K_RETURN, events.K_SPACE):
            if self.cursor < len(self.roles):
                self.toggle(self.cursor)
            elif self.cursor == len(self.roles):
                self.toggle_all()
            else:
                self.confirm()
        elif e.key == ord("a"):
            self.toggle_all()
        elif e.key == ord("o"):
            self.confirm()

    def draw(self):
        eng = Engine.get_instance()
        eng.fill_color((0, 0, 0, 160), 0, 0, eng.ui_w, eng.ui_h)
        font = Font.get_instance()
        tm = TextureManager.get_instance()
        x0 = eng.ui_w // 2 - 250
        y0 = 110
        eng.fill_color((0, 0, 0, 190), x0 - 20, y0 - 55, 560, 440)
        font.draw("选择出战角色", 28, x0, y0 - 40, (255, 230, 170, 255))
        for i, (rid, row) in enumerate(self.roles):
            col, line = i % 2, i // 2
            x = x0 + col * 250
            y = y0 + line * 100
            if i == self.cursor:
                eng.fill_color((90, 70, 20, 180), x - 10, y - 8, 230, 84)
            head_id = int(row.get("HeadID", 0) or 0)
            try:
                tm.render_texture("head", head_id, x, y, RenderInfo(), 64, 64)
            except Exception:
                pass
            name = str(row.get("Name", f"角色{rid}"))
            font.draw(name, 20, x + 72, y + 4,
                      (255, 240, 160, 255) if i == self.cursor else (230, 230, 230, 255))
            if rid in self.selected:
                font.draw("已选择", 18, x + 72, y + 34, (120, 255, 150, 255))
        bx = x0
        by = y0 + ((len(self.roles) + 1) // 2) * 100 + 10
        for j, label in enumerate(("全选", "确定")):
            idx = len(self.roles) + j
            x = bx + j * 140
            if idx == self.cursor:
                eng.fill_color((90, 70, 20, 180), x - 10, by - 6, 110, 40)
            font.draw(label, 24, x, by,
                      (255, 240, 160, 255) if idx == self.cursor else (230, 230, 230, 255))
        font.draw("方向键选择  Enter 切换/确认  A 全选  O 确定", 16,
                  x0 - 10, y0 + 380, (180, 220, 255, 255))
        if self.message:
            font.draw(self.message, 18, x0, y0 + 350, (255, 150, 120, 255))
