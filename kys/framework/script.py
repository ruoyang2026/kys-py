"""Minimal story VM. Scripts are data; this module never imports game code."""
from __future__ import annotations


class ScriptError(Exception):
    pass


OPS = {
    "label", "say", "choice", "set_flag", "if_flag", "jump",
    "enter_submap", "exit_submap", "teleport",
    "give_item", "take_item", "add_team", "remove_team",
    "wait", "end", "battle", "open_shop",
}


class ScriptVM:
    def __init__(self, data: dict, host, state: dict):
        self.nodes = data.get("nodes", [])
        self.host = host
        self.state = state
        self.labels = {}
        for i, node in enumerate(self.nodes):
            if node.get("op") == "label":
                self.labels[node.get("name", "")] = i

    def run(self) -> int:
        pc = 0
        steps = 0
        while pc < len(self.nodes):
            node = self.nodes[pc]
            op = node.get("op")
            if op == "label":
                pc += 1
                continue
            if op == "say":
                self.host.say(node.get("speaker", ""), node.get("text", ""))
                pc += 1
            elif op == "choice":
                options = node.get("options", [])
                index = self.host.choice([o.get("text", "") for o in options])
                if 0 <= index < len(options) and options[index].get("label"):
                    pc = self.labels.get(options[index]["label"], pc + 1)
                else:
                    pc += 1
            elif op == "set_flag":
                self.state[node.get("name", "")] = node.get("value", 1)
                pc += 1
            elif op == "if_flag":
                if self.state.get(node.get("name", ""), 0) == node.get("value", 1):
                    pc += 1
                else:
                    pc = self.labels.get(node.get("label", ""), pc + 1)
            elif op == "jump":
                pc = self.labels.get(node.get("label", ""), pc + 1)
            elif op == "enter_submap":
                self.host.enter_submap(int(node.get("id", 0)))
                pc += 1
            elif op == "exit_submap":
                self.host.exit_submap()
                pc += 1
            elif op == "teleport":
                self.host.teleport(int(node.get("x", 0)), int(node.get("y", 0)))
                pc += 1
            elif op == "give_item":
                self.host.give_item(int(node.get("item", -1)), int(node.get("count", 1)))
                pc += 1
            elif op == "take_item":
                self.host.take_item(int(node.get("item", -1)), int(node.get("count", 1)))
                pc += 1
            elif op == "add_team":
                self.host.add_team(int(node.get("role", -1)))
                pc += 1
            elif op == "remove_team":
                self.host.remove_team(int(node.get("role", -1)))
                pc += 1
            elif op == "wait":
                self.host.wait(int(node.get("ms", 100)))
                pc += 1
            elif op == "battle":
                self.host.battle(int(node.get("id", 0)))
                pc += 1
            elif op == "open_shop":
                self.host.open_shop(int(node.get("shop", 0)))
                pc += 1
            elif op == "end":
                return 0
            else:
                raise ScriptError(f"unknown op: {op}")
            steps += 1
            if steps > 10000:
                raise ScriptError("script step limit exceeded")
        return 0
