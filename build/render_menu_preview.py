from PIL import Image, ImageDraw, ImageFont
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]; A=ROOT/'assets'
im=Image.open(A/'menu_background.png').convert('RGBA')
d=ImageDraw.Draw(im,'RGBA')
font='/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf'; bold='/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf'
def F(sz,b=False): return ImageFont.truetype(bold if b else font,sz)
def rr(box,fill,outline=(0,0,0,0),r=12,w=2): d.rounded_rectangle(box,radius=r,fill=fill,outline=outline,width=w)
def txt(s,xy,sz,fill=(255,238,199,255),b=False,anchor=None): d.text(xy,s,font=F(sz,b),fill=fill,anchor=anchor)
def sprite(name,box):
    stem=Path(name).stem
    variant=A/f'{stem}_{box[2]}x{box[3]}.png'
    source=variant if variant.exists() else (ROOT/'build'/'masters'/name)
    a=Image.open(source).convert('RGBA')
    if a.size!=(box[2],box[3]): a=a.resize((box[2],box[3]),Image.Resampling.LANCZOS)
    im.alpha_composite(a,(box[0],box[1]))
# Main dark title plaque: all navigation is contained in this column.
rr((50,55,725,860),(20,21,28,246),(12,13,18,255),30,4); rr((55,55,705,845),(42,38,41,250),(220,179,116,255),26,3); rr((68,68,692,832),(35,35,40,246),(112,85,68,255),21,1)
rr((94,92,176,174),(91,66,50,255),(232,191,122,255),20,2)
d.ellipse((118,122,154,158),fill=(239,195,115,255)); d.ellipse((108,107,124,126),fill=(239,195,115,255)); d.ellipse((127,98,143,119),fill=(239,195,115,255)); d.ellipse((148,108,164,128),fill=(239,195,115,255))
txt('КОШКИ-КРОШКИ',(195,88),43,(255,239,211,255),True); txt('ОБОРОНА КОРОЛЕВСТВА',(198,145),17,(226,182,111,255),True); d.line((95,198,664,198),fill=(121,92,67,255),width=2)
txt('СОБАКИ ИДУТ К КОШАЧЬЕМУ ЗАМКУ',(96,220),20,(244,225,193,255),True)
for i,line in enumerate(['Собери отряд, расставь бойцов на пяти','линиях и не дай стае прорваться к воротам.','Каждая кошка защищает королевство','по-своему.']): txt(line,(96,264+i*29),20,(220,208,188,255))
buttons=[('НОВАЯ КАМПАНИЯ',416,True,False),('ПРОДОЛЖИТЬ ПРИКЛЮЧЕНИЕ',480,False,False),('ОТРЯД И БЕСТИАРИЙ',544,True,False),('НАСТРОЙКИ',608,True,False),('ВЫЙТИ ИЗ ИГРЫ',672,True,True)]
for label,y,en,exitb in buttons:
    bg=(91,48,49,255) if exitb else ((81,63,54,255) if en else (62,59,57,255)); edge=(185,104,91,255) if exitb else ((222,177,106,255) if en else (105,98,90,255)); col=(255,232,215,255) if exitb else ((250,237,210,255) if en else (143,136,127,255))
    rr((96,y,666,y+52),bg,edge,13,2); d.line((110,y+8,652,y+8),fill=(237,177,139,255) if exitb else (245,207,144,255),width=1); txt(label,(381,y+26),20,col,True,'mm')
d.line((96,748,666,748),fill=(104,84,69,255),width=1); txt('3 ГЛАВЫ  •  12 ВОЛН  •  6 УНИКАЛЬНЫХ БОЙЦОВ',(96,762),14,(174,158,139,255),True)
# Hero staging: two defenders only, with room between them and the castle silhouette.
rr((821,96,1471,154),(43,42,45,245),(210,170,111,255),18,2); txt('МЫ НЕ ПУСТИМ ИХ К МИСКЕ!',(1146,125),25,(255,240,212,255),True,'mm')
sprite('cat_archer_2.png',(865,390,350,350)); sprite('cat_mage_3.png',(1250,515,260,260))
for i,(title,value) in enumerate([('ЛОКАЦИИ','03'),('ВОЛНЫ','12'),('БОЙЦЫ','06')]):
    x=815+i*222; rr((x,788,x+202,850),(45,41,42,245),(173,135,91,255),13,1); txt(value,(x+39,820),24,(241,193,111,255),True,'mm'); txt(title,(x+70,818),15,(225,211,186,255),True,'lm')
im.convert('RGB').save(ROOT/'preview_menu.png',quality=95)
