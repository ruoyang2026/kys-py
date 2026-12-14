import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from kys.framework.cifa import CifaVM


class Host:
    def __init__(self):
        self.calls = []
        self.flags = {}

    def say(self, speaker, text):
        self.calls.append((speaker, text))

    def set_flag(self, name, value=1):
        self.flags[str(name)] = value
        return value

    def get_flag(self, name):
        return self.flags.get(str(name), 0)

    def choice(self, options, *rest):
        self.calls.append(("choice", options, rest))
        return 0


def test_cifa_if_while_flags():
    source = """
    int x = 1;
    while (x < 3)
    {
        x = x + 1;
    }
    if (x == 3)
    {
        say("", "ok");
    }
    else
    {
        say("", "bad");
    }
    set_flag("x", x);
    return 0;
    """
    host = Host()
    CifaVM(source, host, {}).run()
    assert host.calls == [("", "ok")]
    assert host.flags["x"] == 3


def test_cifa_choice_and_string():
    source = """
    string name = "hero";
    int pick = choice("yes", "no");
    if (pick == 0)
    {
        say(name, "picked yes");
    }
    return 0;
    """
    host = Host()
    CifaVM(source, host, {}).run()
    assert ("hero", "picked yes") in host.calls
