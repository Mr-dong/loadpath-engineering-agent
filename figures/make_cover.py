"""Generate the Kaggle card image. Requires Pillow."""
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

out = Path(__file__).resolve().parent
scale = 2
im = Image.new("RGB", (560*scale, 280*scale))
d = ImageDraw.Draw(im)
def line(points, fill, width=1):
    d.line([(int(x*scale), int(y*scale)) for x,y in points], fill=fill, width=width*scale)
def font(size, bold=False):
    paths = (["/System/Library/Fonts/Supplemental/Arial Bold.ttf",
              "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"] if bold else
             ["/System/Library/Fonts/Supplemental/Arial.ttf",
              "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"])
    for p in paths:
        try: return ImageFont.truetype(p, size*scale)
        except OSError: pass
    return ImageFont.load_default()
def label(x,y,s,size,color,bold=False):
    d.text((x*scale,y*scale),s,font=font(size,bold),fill=color)
for y in range(280):
    c = (13+y//35, 31+y//16, 43+y//13)
    d.rectangle((0,y*scale,1120,(y+1)*scale),fill=c)
for x in range(290,580,22):
    line([(x,0),(x-85,280)],"#244654")
for y in range(0,300,20):
    line([(295,y),(560,y-36)],"#244654")
# Isometric structural frame.
def project(x,y,z):
    return (395+15*x-12*y, 185+5*x+5*y-15*z)
for z in range(4):
    for x in range(7):
        line([project(x,0,z),project(x,5,z)],"#4f9eaa")
    for y in range(6):
        line([project(0,y,z),project(6,y,z)],"#65b7bd")
for x in range(7):
    for y in range(6):
        line([project(x,y,0),project(x,y,3)],"#75c4c4")
line([project(0,1,2),project(4,1,2),project(4,4,2),project(6,4,2)],"#f3b860",3)
line([(24,46),(86,46)],"#f3b860",3)
label(24,17,"PHYSICAL ENGINEERING",11,"#91bfc7",True)
label(24,64,"LOADPATH",38,"#f3f8f7",True)
label(26,124,"Engineering agent",20,"#b9d9dc")
label(26,154,"Evidence · Compute · Verify",12,"#f3b860")
label(26,245,"PLE  /  AGENT HARNESS",10,"#91bfc7",True)
im.resize((560,280),Image.Resampling.LANCZOS).save(out/"cover.png")
