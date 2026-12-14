import os
import sys

root = r"E:\ai-ad\gamer\kys-py"
for base, _, files in os.walk(root):
    if "__pycache__" in base:
        continue
    for name in files:
        if not name.endswith((".py", ".json", ".md", ".bat")):
            continue
        p = os.path.join(base, name)
        data = open(p, "rb").read()
        try:
            text = data.decode("utf-8-sig")
        except UnicodeDecodeError as e:
            print("INVALID UTF8", p, e)
            continue
        bad = text.count("\ufffd")
        if bad:
            print("REPLACEMENT", p, bad)
print("scan done")
