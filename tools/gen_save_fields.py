import json
import re
import sqlite3
import zipfile

text = open(r"E:\ai-ad\gamer\kys-cpp-master\kys-cpp-master\src\NewSave.h",
            encoding="utf-8").read()

metas = {}
for name in ["BaseInfo", "ItemList", "Role", "Item", "Magic", "SubMapInfo", "Shop"]:
    m = re.search(r"glz::meta<" + name + r">(.*?)\n\};", text, re.S)
    if not m:
        continue
    body = m.group(1)
    labels = re.findall(r'"([^"]+)"\s*,', body)
    metas[name] = labels
    print(name, "labels", len(labels))

z = zipfile.ZipFile(r"E:\ai-ad\gamer\kys-cpp-4in1\game\save\0.zip")
c = sqlite3.connect(":memory:")
c.deserialize(z.read("1.db"))
for table, meta in [("base", "BaseInfo"), ("role", "Role"), ("item", "Item"),
                    ("magic", "Magic"), ("submap", "SubMapInfo"), ("bag", "ItemList"),
                    ("shop", "Shop")]:
    cur = c.execute(f"select * from {table} limit 1")
    cols = [d[0] for d in cur.description]
    labels = metas.get(meta, [])
    hits = [col in labels for col in cols]
    print(table, "cols", len(cols), "meta", len(labels), "matched", sum(hits), "/", len(cols),
          "order_equal", cols == labels)
    if sum(hits) != len(cols):
        missing = [i for i, h in enumerate(hits) if not h]
        print("  missing idx", missing[:8])
json.dump(metas, open(r"E:\ai-ad\gamer\kys-py\kys\game\save_fields.json", "w",
                      encoding="utf-8"), ensure_ascii=False, indent=1)
print("written")
