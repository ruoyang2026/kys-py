import re
import sqlite3
import zipfile

text = open(r"E:\ai-ad\gamer\kys-cpp-master\kys-cpp-master\src\NewSave.h",
            encoding="utf-8").read()
m = re.search(r"glz::meta<Item>(.*?)\n\};", text, re.S)
body = m.group(1)
labels = []
for line in body.splitlines():
    s = line.strip()
    if s.startswith('"'):
        labels.append(s.split('"')[1])

z = zipfile.ZipFile(r"E:\ai-ad\gamer\kys-cpp-4in1\game\save\0.zip")
c = sqlite3.connect(":memory:")
c.deserialize(z.read("1.db"))
cur = c.execute("select * from item limit 1")
cols = [d[0] for d in cur.description]
row = cur.fetchone()

out = open(r"E:\ai-ad\gamer\kys-py\out\item_fields.txt", "w", encoding="utf-8")
out.write(f"db cols {len(cols)} meta {len(labels)}\n")
for i, name in enumerate(cols):
    value = row[i]
    mark = ""
    if i < len(labels):
        mark = " meta=" + labels[i]
    out.write(f"{i:2d} {name} = {value!r}{mark}\n")
out.write("\nmeta labels:\n")
for i, name in enumerate(labels):
    out.write(f"{i:2d} {name}\n")
out.close()
print("written", len(cols), len(labels))
