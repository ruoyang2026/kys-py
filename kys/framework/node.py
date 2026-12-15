"""Ported from src/RunNode.h, src/RunNode.cpp."""
from __future__ import annotations

import math

from ..core import events
from ..core.engine import Engine


class RunNode:
    root_: list["RunNode"] = []
    global_prev_present_ticks_ = 0.0
    refresh_interval_ = 16.666666
    render_message_ = 0
    use_virtual_stick_ = 0

    NodeNormal = 0
    NodePass = 1
    NodePress = 2

    DIrectNone = 0
    DirectLeft = 1
    DirectUp = 2
    DirectRight = 3
    DirectDown = 4

    def __init__(self):
        self.children: list["RunNode"] = []
        self.visible_ = True
        self.result_ = -1
        self.full_window_ = 0
        self.exit_ = False
        self.running_ = False
        self.stay_frame_ = -1
        self.current_frame_ = 0
        self.dark_ = 0
        self.x_ = 0
        self.y_ = 0
        self.w_ = 0
        self.h_ = 0
        self.active_child_ = -1
        self.tag_ = 0
        self.deal_event_ = 1
        self.state_ = RunNode.NodeNormal

    @staticmethod
    def get_show_times() -> int:
        return int(RunNode.global_prev_present_ticks_ / RunNode.refresh_interval_)

    @staticmethod
    def add_into_draw_top(node: "RunNode"):
        RunNode.root_.append(node)

    @staticmethod
    def remove_from_draw(node: "RunNode | None"):
        if node is None:
            if RunNode.root_:
                return RunNode.root_.pop()
            return None
        for i, n in enumerate(RunNode.root_):
            if n is node:
                RunNode.root_.pop(i)
                return node
        return None

    def add_child(self, node: "RunNode"):
        node.tag_ = len(self.children)
        self.children.append(node)
        return node

    def add_child_at(self, node: "RunNode", x: int, y: int):
        self.add_child(node)
        node.set_position(self.x_ + x, self.y_ + y)
        return node

    def remove_child(self, node: "RunNode"):
        for i, c in enumerate(self.children):
            if c is node:
                self.children.pop(i)
                return

    def clear_childs(self):
        self.children.clear()

    def set_position(self, x: int, y: int):
        for c in self.children:
            c.set_position(c.x_ + x - self.x_, c.y_ + y - self.y_)
        self.x_ = x
        self.y_ = y

    def set_size(self, w: int, h: int):
        self.w_ = w
        self.h_ = h

    def get_position(self):
        return self.x_, self.y_

    def get_size(self):
        return self.w_, self.h_

    def in_side(self, x: int, y: int) -> bool:
        if not self.visible_:
            return False
        eng = Engine.get_instance()
        inside, ux, uy = eng.window_to_ui_space(x, y, False)
        if not inside:
            return False
        return self.x_ < ux < self.x_ + self.w_ and self.y_ < uy < self.y_ + self.h_

    def in_side_in_start_window(self, x: int, y: int) -> bool:
        if not self.visible_:
            return False
        return self.x_ < x < self.x_ + self.w_ and self.y_ < y < self.y_ + self.h_

    def mouse_in(self) -> bool:
        x, y = Engine.get_instance().get_mouse_state()
        return self.in_side(x, y)

    def get_result(self) -> int:
        return self.result_

    def set_result(self, r: int):
        self.result_ = r

    def get_visible(self) -> bool:
        return self.visible_

    def set_visible(self, v: bool):
        self.visible_ = v

    def set_deal_event(self, d: int):
        self.deal_event_ = d

    @staticmethod
    def set_use_virtual_stick(value):
        RunNode.use_virtual_stick_ = 1 if int(value) else 0

    def set_is_dark(self, d: int):
        self.dark_ = d

    def get_state(self) -> int:
        return self.state_

    def set_state(self, s: int):
        self.state_ = s

    def get_tag(self) -> int:
        return self.tag_

    def set_tag(self, t: int):
        self.tag_ = t

    def set_all_child_state(self, s: int):
        for c in self.children:
            c.state_ = s

    def set_all_child_visible(self, v: bool):
        for c in self.children:
            c.visible_ = v

    def find_next_visible_child(self, i0: int, direct: int) -> int:
        if direct == RunNode.DIrectNone or not self.children:
            return i0
        current = self.children[i0]
        min1, min2 = 9999.0, 99990.0
        i1 = i0
        wrap_index = i0
        wrap_distance = -1
        wrap_offset = 999999
        for i, c in enumerate(self.children):
            if i == i0 or not c.visible_:
                continue
            if direct == RunNode.DirectLeft:
                dis1 = current.x_ - c.x_
                dis2 = abs(c.y_ - current.y_)
            elif direct == RunNode.DirectUp:
                dis1 = current.y_ - c.y_
                dis2 = abs(c.x_ - current.x_)
            elif direct == RunNode.DirectRight:
                dis1 = c.x_ - current.x_
                dis2 = abs(c.y_ - current.y_)
            else:
                dis1 = c.y_ - current.y_
                dis2 = abs(c.x_ - current.x_)
            if dis1 == 0:
                continue
            if dis1 < 0:
                opposite = -dis1
                if opposite > wrap_distance or (opposite == wrap_distance and dis2 < wrap_offset):
                    wrap_distance = opposite
                    wrap_offset = dis2
                    wrap_index = i
                continue
            deg = math.atan2(dis2, dis1) * 180 / math.pi
            if dis1 < min1 and deg < 15:
                min1 = dis1
                i1 = i
            if dis1 + deg * 20 < min2:
                min2 = dis1 + deg * 20
                i1 = i
        return i1 if i1 != i0 else wrap_index

    def find_first_visible_child(self) -> int:
        for i, c in enumerate(self.children):
            if c.visible_:
                return i
        return -1

    def force_active_child(self):
        for i, c in enumerate(self.children):
            c.set_state(RunNode.NodeNormal)
            if i == self.active_child_:
                c.set_state(RunNode.NodePass)

    def check_active_to_result(self):
        self.result_ = -1
        r = self.check_child_state()
        if r == self.active_child_:
            self.result_ = self.active_child_

    def check_child_state(self) -> int:
        r = -1
        for i, c in enumerate(self.children):
            if c.get_state() != RunNode.NodeNormal:
                r = i
        return r

    def set_exit(self, e: bool):
        self.exit_ = e

    def exit_with_result(self, r: int):
        self.set_exit(True)
        self.result_ = r

    def is_running(self) -> bool:
        return self.running_

    def check_frame(self):
        if self.stay_frame_ > 0 and self.current_frame_ >= self.stay_frame_:
            self.exit_ = True

    @staticmethod
    def is_press_ok(e) -> bool:
        return (e.type == events.EVENT_KEY_UP and e.key in (events.K_RETURN, events.K_SPACE)) \
            or (e.type == events.EVENT_MOUSE_BUTTON_UP and e.button == events.BUTTON_LEFT)

    @staticmethod
    def is_press_cancel(e) -> bool:
        return (e.type == events.EVENT_KEY_UP and e.key == events.K_ESCAPE) \
            or (e.type == events.EVENT_MOUSE_BUTTON_UP and e.button == events.BUTTON_RIGHT)

    def draw_self_childs(self):
        if self.visible_:
            if self.dark_:
                Engine.get_instance().fill_color((0, 0, 0, 128), 0, 0, -1, -1)
            self.draw()
            for c in self.children:
                if c.visible_:
                    c.draw_self_childs()

    def check_state_self_childs(self, e, check_event: bool):
        if self.visible_ or self.full_window_:
            for i in range(len(self.children) - 1, -1, -1):
                self.children[i].check_state_self_childs(e, check_event)
            if check_event:
                self.check_self_state(e)
                r = self.check_child_state()
                if r >= 0:
                    self.active_child_ = r
                if self.deal_event_:
                    self.deal_event(e)
                    if RunNode.is_press_ok(e):
                        self.on_pressed_ok()
                    if RunNode.is_press_cancel(e):
                        self.on_pressed_cancel()
            self.deal_event2(e)
        else:
            self.state_ = RunNode.NodeNormal

    def check_self_state(self, e):
        if e.type == events.EVENT_MOUSE_MOTION:
            self.state_ = RunNode.NodePass if self.in_side(e.x, e.y) else RunNode.NodeNormal
        if e.type in (events.EVENT_MOUSE_BUTTON_DOWN, events.EVENT_MOUSE_BUTTON_UP) \
                and e.button == events.BUTTON_LEFT:
            self.state_ = RunNode.NodePress if self.in_side(e.x, e.y) else RunNode.NodeNormal
        if e.type in (events.EVENT_KEY_DOWN, events.EVENT_KEY_UP) \
                and e.key in (events.K_RETURN, events.K_SPACE):
            if self.state_ == RunNode.NodePass:
                self.state_ = RunNode.NodePress

    def update_frame_self_childs(self):
        if not self.visible_ and not self.full_window_:
            return
        for i in range(len(self.children) - 1, -1, -1):
            self.children[i].update_frame_self_childs()
            if self.exit_:
                return
        if self.deal_event_:
            self.update_frame()

    def back_run_self_childs(self):
        for c in list(self.children):
            c.back_run_self_childs()
            if c.stay_frame_ > 0 and c.current_frame_ > c.stay_frame_:
                self.remove_child(c)
        self.back_run()
        self.current_frame_ += 1

    @staticmethod
    def draw_all():
        begin_base = 0
        for i, node in enumerate(RunNode.root_):
            node.back_run_self_childs()
            if node.full_window_:
                begin_base = i
        for i in range(begin_base, len(RunNode.root_)):
            RunNode.root_[i].draw_self_childs()

    def deal_event_self_childs(self, check_event: bool):
        queue = events.GameEventQueue.instance()
        queue.pump()
        if check_event and self.handle_frame_start():
            return
        handled = False

        while True:
            e = queue.pop()
            if e is None:
                break
            self.dispatch_event(e, check_event)
            handled = True
            if self.exit_:
                return
        if not handled:
            self.dispatch_event(events.Event(events.EVENT_FIRST), check_event)
        if check_event and not self.exit_:
            self.update_frame_self_childs()

    def dispatch_event(self, e, check_event: bool):
        if e.type == events.EVENT_QUIT:
            Engine.get_instance().stop = True
            return
        if e.type == events.EVENT_WINDOW_RESIZED:
            Engine.get_instance().update_present_rect()
            return
        self.check_state_self_childs(e, check_event)

    def deal_event(self, e):
        pass

    def deal_event2(self, e):
        pass

    def update_frame(self):
        pass

    def handle_frame_start(self) -> bool:
        return False


    def back_run(self):
        pass

    def draw(self):
        pass

    def on_entrance(self):
        pass

    def on_exit(self):
        pass

    def on_pressed_ok(self):
        pass

    def on_pressed_cancel(self):
        pass

    @staticmethod
    def present():
        import time

        eng = Engine.get_instance()
        t = eng.get_ticks() - RunNode.global_prev_present_ticks_
        eng.present()
        if not eng.stop:
            import os
            import sys

            if os.environ.get("KYS_BENCH") and eng.frame in (1, 2, 100, 101, 300, 301):
                sys.stderr.write(f"BENCH frame={eng.frame} t={t:.2f}\n")
            eng.frame_sleep(1000.0 / RunNode.refresh_interval_)
        RunNode.global_prev_present_ticks_ = eng.get_ticks()


    def run(self, in_root: bool = True) -> int:
        if RunNode.root_ and RunNode.root_[-1].exit_:
            return 1
        self.exit_ = False
        self.visible_ = True
        if in_root:
            RunNode.add_into_draw_top(self)
        self.on_entrance()
        self.running_ = True
        try:
            while True:
                if not RunNode.root_ or self.exit_:
                    break
                if Engine.get_instance().stop:
                    self.exit_ = True
                    break
                self.deal_event_self_childs(True)
                if self.exit_:
                    break
                RunNode.draw_all()
                self.check_frame()
                RunNode.present()
        finally:
            self.running_ = False
            self.on_exit()
            if in_root:
                RunNode.remove_from_draw(self)
        return self.result_

