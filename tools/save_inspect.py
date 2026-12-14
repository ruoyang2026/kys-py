import os
import sqlite3
import tempfile
import zipfile

p = r"E:\ai-ad\gamer\kys-cpp-4in1\game\save\0.zip"
z = zipfile.ZipFile(p)
print("entries", z.namelist())
name = next(n for n in z.namelist() if n.lower().endswith(".db"))
data = z.read(name)
f = tempfile.NamedTemporaryFile(delete=False, suffix=".db")
f.write(data)
f.close()
c = sqlite3.connect(f.name)
cur = c.cursor()
tables = [r[0] for r in cur.execute("select name from sqlite_master where type='table'")]
print("tables", tables)
for t in tables:
    cols = [r[1] for r in cur.execute(f"pragma table_info({t})")]
    n = cur.execute(f"select count(*) from {t}").fetchone()[0]
    print(t, n, cols[:8])
cols = [r[1] for r in cur.execute("pragma table_info(base)")]
row = cur.execute("select * from base").fetchone()
print("base cols", cols)
print("base row", row)
c.close()
os.unlink(f.name)
