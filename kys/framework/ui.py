"""Ported from src/Menu.h, src/Menu.cpp, src/Button.h, src/Button.cpp, src/TextBox.*."""
from __future__ import annotations

from ..core import events
from ..core.engine import Engine
from ..core.font import Font
from .node import RunNode
from ..core.textures import RenderInfo, TextureManager


class TextBox(RunNode):
    def __init__(self):
        super().__init__()
        self.texture_path_ = ""
        self.texture_normal_id_ = 0
        self.texture_pass_id_ = -1
        self.texture_press_id_ = -1
        self.text_ = ""
        self.font_size_ = 20
        self.text_x_ = 0
        self.text_y_ = 0
        self.color_normal_ = (255, 255, 255, 255)
        self.color_pass_ = (255, 255, 0, 255)
        self.color_press_ = (255, 128, 0, 255)
        self.have_box_ = False
        self.resize_with_text_ = False

    def set_texture(self, path: str, normal_id: int, pass_id: int = -1, press_id: int = -1):
        self.texture_path_ = path
        self.texture_normal_id_ = normal_id
        self.texture_pass_id_ = pass_id
        self.texture_press_id_ = press_id

    def set_text(self, text: str):
        self.text_ = text


class Button(TextBox):
    def __init__(self, path: str = "", normal_id: int = 0, pass_id: int = -1, press_id: int = -1):
        super().__init__()
        self.alpha_ = 255
        self.move_on_state_ = True
        self.resize_with_text_ = True
        self.button_id_ = -1
        if path:
            self.set_texture(path, normal_id, pass_id, press_id)

    def deal_event(self, e):
        self.result_ = -1
        if e.type == events.EVENT_MOUSE_BUTTON_UP:
            if self.in_side(e.x, e.y):
                self.result_ = 0

    def draw(self):
        tm = TextureManager.get_instance()
        if self.w_ * self.h_ == 0:
            tex = tm.get_texture(self.texture_path_, self.texture_normal_id_)
            if tex is not None:
                tex.load()
                self.w_ = tex.logical_w
                self.h_ = tex.logical_h
        x, y = self.x_, self.y_
        tex_id = self.texture_normal_id_
        color = (255, 255, 255, 255)
        alpha = 255
        if self.state_ == RunNode.NodeNormal:
            if self.texture_normal_id_ == self.texture_pass_id_:
                color = (224, 224, 224, 255)
        if self.state_ == RunNode.NodePass:
            tex_id = self.texture_pass_id_
            alpha = 240
            if self.move_on_state_:
                x += 2
        elif self.state_ == RunNode.NodePress:
            tex_id = self.texture_press_id_
            alpha = 255
            if self.move_on_state_:
                x += 2
                y += 2
        if self.alpha_ != 255:
            alpha = self.alpha_
        tm.render_texture(self.texture_path_, tex_id, x, y, RenderInfo(c=color, alpha=alpha))
        if self.text_:
            color_text = self.color_normal_
            if self.state_ == RunNode.NodePass:
                color_text = self.color_pass_
            elif self.state_ == RunNode.NodePress:
                color_text = self.color_press_
            if self.have_box_:
                Font.get_instance().draw_with_box(self.text_, self.font_size_,
                                                  x + self.text_x_, y + self.text_y_,
                                                  color_text, 255, alpha)
            else:
                Font.get_instance().draw(self.text_, self.font_size_,
                                         x + self.text_x_, y + self.text_y_,
                                         color_text, alpha)


class Menu(TextBox):
    def __init__(self):
        super().__init__()
        self.active_child_ = 0
        self.start_ = 0
        self.lr_style_ = 0
        self.ud_style_ = 0

    def deal_event(self, e):
        if self.deal_event_ == 0:
            return
        direct = RunNode.DIrectNone
        if self.ud_style_ == 0:
            if e.type == events.EVENT_KEY_DOWN:
                if e.key == events.K_LEFT:
                    direct = RunNode.DirectLeft
                elif e.key == events.K_UP:
                    direct = RunNode.DirectUp
                elif e.key == events.K_RIGHT:
                    direct = RunNode.DirectRight
                elif e.key == events.K_DOWN:
                    direct = RunNode.DirectDown
        elif self.ud_style_ == 1:
            if e.type == events.EVENT_KEY_DOWN:
                if e.key == events.K_PAGEUP:
                    direct = RunNode.DirectUp
                elif e.key == events.K_PAGEDOWN:
                    direct = RunNode.DirectDown

        if direct != RunNode.DIrectNone:
            all_normal = self.check_all_normal()
            self.set_all_child_state(RunNode.NodeNormal)
            if all_normal:
                if self.active_child_ < len(self.children) and not self.children[self.active_child_].get_visible():
                    self.active_child_ = self.find_first_visible_child()
            else:
                self.active_child_ = self.find_next_visible_child(self.active_child_, direct)
            self.force_active_child()

        if e.type == events.EVENT_MOUSE_MOTION or (
                e.type in (events.EVENT_MOUSE_BUTTON_DOWN, events.EVENT_MOUSE_BUTTON_UP)
                and e.button == events.BUTTON_LEFT):
            active = self.active_child_
            if 0 <= active < len(self.children) and self.children[active].get_state() != RunNode.NodeNormal:
                for i, c in enumerate(self.children):
                    if i != active and c.get_state() != RunNode.NodeNormal:
                        c.set_state(RunNode.NodeNormal)

    def arrange(self, x: int, y: int, inc_x: int, inc_y: int):
        for c in self.children:
            if c.get_visible():
                c.set_position(self.x_ + x, self.y_ + y)
                x += inc_x
                y += inc_y

    def on_pressed_ok(self):
        if self.check_all_normal():
            self.result_ = -1
            return
        self.check_active_to_result()
        if self.result_ >= 0:
            self.set_exit(True)

    def on_pressed_cancel(self):
        self.exit_with_result(-1)

    def on_entrance(self):
        if not self.check_all_normal():
            self.active_child_ = self.start_
        self.force_active_child()

    def on_exit(self):
        self.start_ = self.active_child_

    def check_all_normal(self) -> bool:
        for c in self.children:
            if c.get_visible() and c.get_state() != RunNode.NodeNormal:
                return False
        return True

    def check_all_mouse_not_in(self) -> bool:
        for c in self.children:
            if c.get_visible() and c.mouse_in():
                return False
        return True


class MenuText(Menu):
    def __init__(self, items=None):
        super().__init__()
        self.strings_ = []
        if items:
            self.set_strings(items)

    def set_strings(self, strings):
        self.strings_ = list(strings)
        self.clear_childs()
        length = 0
        for i, s in enumerate(strings):
            length = max(length, len(s))
            b = Button()
            self.add_child_at(b, 0, i * 25)
            b.set_text(s)
        self.w_ = 10 * length
        self.h_ = 25 * len(strings)

    def get_string_from_result(self, i: int) -> str:
        if 0 <= i < len(self.strings_):
            return self.strings_[i]
        return ""

    def get_result_string(self) -> str:
        return self.get_string_from_result(self.result_)

    def get_result_from_string(self, s: str) -> int:
        try:
            return self.strings_.index(s)
        except ValueError:
            return -1



import pygame


class NinePatch:
    def __init__(self, texture, margin: int = 16):
        self.texture = texture
        self.margin = margin
        self._cache = {}

    def _compose(self, w: int, h: int, alpha: int):
        self.texture.load()
        src = self.texture.tex[0]
        if src is None:
            return None
        if hasattr(src, "surf"):
            src = src.surf
        key = (id(src), w, h, alpha)
        surf = self._cache.get(key)
        if surf is not None:
            return surf
        out = pygame.Surface((w, h), pygame.SRCALPHA)
        scale = self.texture.scale or 1.0
        m = max(1, int(self.margin * scale))
        sw, sh = src.get_size()
        if m * 2 >= sw or m * 2 >= sh:
            m = max(1, min(sw, sh) // 3)
        dm = max(1, int(self.margin))
        if w <= dm * 2 or h <= dm * 2:
            part = pygame.transform.smoothscale(src, (max(1, w), max(1, h)))
            out.blit(part, (0, 0))
        else:
            xs = [0, m, sw - m, sw]
            ys = [0, m, sh - m, sh]
            xd = [0, dm, w - dm, w]
            yd = [0, dm, h - dm, h]
            for j in range(3):
                for i in range(3):
                    part = src.subsurface(pygame.Rect(xs[i], ys[j],
                                                      xs[i + 1] - xs[i], ys[j + 1] - ys[j])).copy()
                    dw = xd[i + 1] - xd[i]
                    dh = yd[j + 1] - yd[j]
                    if dw <= 0 or dh <= 0:
                        continue
                    if part.get_size() != (dw, dh):
                        part = pygame.transform.smoothscale(part, (dw, dh))
                    out.blit(part, (xd[i], yd[j]))
        if alpha < 255:
            out.set_alpha(alpha)
        if len(self._cache) > 64:
            self._cache.clear()
        self._cache[key] = out
        return out

    def draw(self, rect, alpha: int = 255):
        if self.texture is None:
            return
        rx, ry, rw, rh = rect
        if rw <= 0 or rh <= 0:
            return
        surf = self._compose(int(rw), int(rh), alpha)
        if surf is None:
            return
        eng = Engine.get_instance()
        from ..core import uirenderer

        if eng.get_render_target() is eng.get_main_texture() \
                and not uirenderer.UIRenderer.get_instance().is_executing():
            uirenderer.UIRenderer.get_instance().draw_raw(surf, rx, ry, rw, rh)
            return
        target = eng.target if eng.target is not None else eng.window
        target.blit(surf, (rx, ry))



class Panel(RunNode):
    def __init__(self, texture=None, margin: int = 24, title: str = ""):
        super().__init__()
        self.nine = NinePatch(texture, margin) if texture is not None else None
        self.title = title
        self.title_size = 24
        self.padding = 20

    def draw(self):
        if self.nine is not None:
            self.nine.draw((self.x_, self.y_, self.w_, self.h_))
        if self.title:
            Font.get_instance().draw(self.title, self.title_size,
                                     self.x_ + self.padding, self.y_ + self.padding // 2)


class Label(RunNode):
    def __init__(self, text: str = "", size: int = 20, color=(255, 255, 255, 255), align: int = 0):
        super().__init__()
        self.text = text
        self.size = size
        self.color = color
        self.align = align

    def draw(self):
        x = self.x_
        if self.align == 1:
            x = self.x_ - Font.get_text_draw_size(self.text) * self.size // 4
        elif self.align == 2:
            x = self.x_ - Font.get_text_draw_size(self.text) * self.size // 2
        Font.get_instance().draw(self.text, self.size, x, self.y_, self.color)


class ListBox(RunNode):
    def __init__(self, items=None, row_h: int = 30, font_size: int = 20, texture=None):
        super().__init__()
        self.items = list(items or [])
        self.row_h = row_h
        self.font_size = font_size
        self.index = 0
        self.nine = NinePatch(texture, 16) if texture is not None else None
        self.padding = 16
        self.w_ = 240
        self.h_ = row_h * len(self.items) + self.padding * 2

    def set_items(self, items):
        self.items = list(items)
        self.index = 0
        self.h_ = self.row_h * len(self.items) + self.padding * 2

    def draw(self):
        if self.nine is not None:
            self.nine.draw((self.x_, self.y_, self.w_, self.h_))
        for i, item in enumerate(self.items):
            y = self.y_ + self.padding + i * self.row_h
            if i == self.index:
                Engine.get_instance().fill_color((80, 60, 20, 160),
                                                 self.x_ + self.padding - 6, y - 2,
                                                 self.w_ - self.padding * 2 + 12, self.row_h)
            color = (255, 220, 120, 255) if i == self.index else (235, 235, 235, 255)
            Font.get_instance().draw(str(item), self.font_size, self.x_ + self.padding, y, color)

    def deal_event(self, e):
        if e.type == events.EVENT_KEY_DOWN:
            if e.key == events.K_UP:
                self.index = (self.index - 1) % max(1, len(self.items))
            elif e.key == events.K_DOWN:
                self.index = (self.index + 1) % max(1, len(self.items))

    def on_pressed_ok(self):
        if self.items:
            self.exit_with_result(self.index)


class Dialog(RunNode):
    def __init__(self, text: str, size: int = 24, texture=None, width: int = 1080, height: int = 150):
        super().__init__()
        self.text = text
        self.size = size
        self.nine = NinePatch(texture, 20) if texture is not None else None
        self.dark_ = 1
        self.set_size(width, height)
        self.pages = []
        self.page = 0
        self.shown = 0.0
        self.speed = 40.0
        self.wrap(width - 60)

    def wrap(self, width: int):
        per_line = max(1, width // (self.size // 2 + 2))
        lines = []
        for raw in self.text.split("\n"):
            line = ""
            for ch in raw:
                if len(line) >= per_line:
                    lines.append(line)
                    line = ""
                line += ch
            lines.append(line)
        lines_per_page = max(1, (self.h_ - 60) // self.size)
        self.pages = ["\n".join(lines[i:i + lines_per_page]) for i in range(0, len(lines), lines_per_page)] or [""]
        self.page = 0
        self.shown = 0.0

    def update_frame(self):
        if self.shown < len(self.pages[self.page]):
            self.shown = min(len(self.pages[self.page]), self.shown + self.speed / 60.0)

    def draw(self):
        if self.nine is not None:
            self.nine.draw((self.x_, self.y_, self.w_, self.h_))
        text = self.pages[self.page][:int(self.shown)]
        Font.get_instance().draw(text, self.size, self.x_ + 30, self.y_ + 30)

    def deal_event(self, e):
        if RunNode.is_press_ok(e):
            page = self.pages[self.page]
            if self.shown < len(page):
                self.shown = len(page)
            elif self.page + 1 < len(self.pages):
                self.page += 1
                self.shown = 0.0
            else:
                self.exit_with_result(0)


class InputBox(RunNode):
    def __init__(self, title: str = "请输入：", max_len: int = 12, initial: str = ""):
        super().__init__()
        self.title = title
        self.max_len = max_len
        self.text = initial
        self.dark_ = 1
        self.result = -1
        self.set_size(560, 190)

    def on_entrance(self):
        import pygame

        pygame.key.start_text_input()

    def on_exit(self):
        import pygame

        pygame.key.stop_text_input()

    def draw(self):
        eng = Engine.get_instance()
        w, h = eng.ui_w, eng.ui_h
        self.set_position((w - self.w_) // 2, (h - self.h_) // 2)
        nine = NinePatch(TextureManager.get_instance().image("ui/panel"), 20)
        nine.draw((self.x_, self.y_, self.w_, self.h_))
        Font.get_instance().draw(self.title, 26, self.x_ + 30, self.y_ + 30)
        Font.get_instance().draw(self.text + "|", 28, self.x_ + 40, self.y_ + 90,
                                 (255, 235, 170, 255))
        Font.get_instance().draw("Enter 确认   Esc 取消", 20, self.x_ + 30,
                                 self.y_ + self.h_ - 40, (180, 220, 255, 255))

    def deal_event(self, e):
        if e.type == events.EVENT_TEXT_INPUT:
            if len(self.text) < self.max_len:
                self.text += e.text
        elif e.type == events.EVENT_KEY_DOWN:
            if e.key == events.K_BACKSPACE:
                self.text = self.text[:-1]
            elif e.key in (events.K_RETURN, events.K_SPACE):
                self.result = 0
                self.exit_with_result(0)
            elif e.key == events.K_ESCAPE:
                self.result = -1
                self.exit_with_result(-1)


class ConfirmBox(RunNode):
    def __init__(self, text: str, yes: str = "是", no: str = "否"):
        super().__init__()
        self.text = text
        self.options = [yes, no]
        self.index = 0
        self.dark_ = 1
        self.result = -1
        self.set_size(520, 200)

    def draw(self):
        eng = Engine.get_instance()
        w, h = eng.ui_w, eng.ui_h
        self.set_position((w - self.w_) // 2, (h - self.h_) // 2)
        nine = NinePatch(TextureManager.get_instance().image("ui/panel"), 20)
        nine.draw((self.x_, self.y_, self.w_, self.h_))
        Font.get_instance().draw(self.text, 26, self.x_ + 40, self.y_ + 40)
        for i, option in enumerate(self.options):
            x = self.x_ + 120 + i * 180
            y = self.y_ + 120
            if i == self.index:
                Engine.get_instance().fill_color((90, 70, 20, 180), x - 10, y - 6, 130, 44)
            Font.get_instance().draw(option, 26, x, y,
                                     (255, 225, 150, 255) if i == self.index else (230, 230, 230, 255))

    def deal_event(self, e):
        if e.type == events.EVENT_KEY_DOWN:
            if e.key in (events.K_LEFT, events.K_UP, events.K_RIGHT, events.K_DOWN):
                self.index = 1 - self.index
            elif e.key in (events.K_RETURN, events.K_SPACE):
                self.result = self.index
                self.exit_with_result(self.index)
            elif e.key == events.K_ESCAPE:
                self.result = 1
                self.exit_with_result(1)
