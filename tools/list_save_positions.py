import glob
import os
import sqlite3
import zipfile

save_dir = r"E:\ai-ad\gamer\kys-cpp-4in1\game\save"
for path in sorted(glob.glob(os.path.join(save_dir, "*.zip")), key=lambda p: int(os.path.basename(p)[:-4])):
    slot = os.path.basename(path)[:-4]
    try:
        with zipfile.ZipFile(path) as z:
            name = next(n for n in z.namelist() if n.lower().endswith(".db"))
            data = z.read(name)
        c = sqlite3.connect(":memory:")
        c.deserialize(data)
        row = c.execute("select * from base").fetchone()
        print(slot, "InShip", row[0], "InSubMap", row[1], "Main", row[2], row[3], "Sub", row[4], row[5])
        c.close()
    except Exception as exc:
        print(slot, "ERR", exc)
