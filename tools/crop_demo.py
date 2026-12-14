from PIL import Image

img = Image.open(r"E:\ai-ad\gamer\kys-py\out\demo2.png")
crop = img.crop((60, 60, 520, 230)).resize((920, 340), Image.NEAREST)
crop.save(r"E:\ai-ad\gamer\kys-py\out\demo_text_crop.png")
print("ok")
