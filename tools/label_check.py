import re
import sqlite3
import zipfile

z = zipfile.ZipFile(r"E:\ai-ad\gamer\kys-cpp-4in1\game\save\0.zip")
c = sqlite3.connect(":memory:")
c.deserialize(z.read("1.db"))
cur = c.execute("select * from item limit 1")
cols = [d[0] for d in cur.description]
print("db cols:", [repr(x) for x in cols[:6]])

text = open(r"E:\ai-ad\gamer\kys-cpp-master\kys-cpp-master\src\NewSave.h",
            encoding="utf-8").read()
m = re.search(r"glz::meta<Item>(.*?)\n\};", text, re.S)
labels = re.findall(r'"([^"]+)"', m.group(1))[0::2]
print("meta labels:", [repr(x) for x in labels[:6]])
print("match:", labels[:3] == cols[:3])
