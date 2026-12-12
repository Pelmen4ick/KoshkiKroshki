from PIL import Image, ImageDraw, ImageFont
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]; A=ROOT/'assets'
im=Image.open(A/'map_greendale.png').convert('RGBA').resize((1600,900),Image.Resampling.LANCZOS)
d=ImageDraw.Draw(im,'RGBA')
font='/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf'; bold='/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf'
def F(sz,b=False): return ImageFont.truetype(bold if b else font,sz)
def rr(box,fill,outline=(0,0,0,0),r=12,w=2): d.rounded_rectangle(box,radius=r,fill=fill,outline=outline,width=w)
def txt(s,xy,sz=20,fill=(255,238,199,255),b=False,anchor=None): d.text(xy,s,font=F(sz,b),fill=fill,anchor=anchor)
def sprite(name,box):
    stem=Path(name).stem
    variant=A/f'{stem}_{box[2]}x{box[3]}.png'
    source=variant if variant.exists() else (ROOT/'build'/'masters'/name)
    a=Image.open(source).convert('RGBA')
    if a.size!=(box[2],box[3]): a=a.resize((box[2],box[3]),Image.Resampling.LANCZOS)
    im.alpha_composite(a,(box[0],box[1]))
# Towers are grounded directly on the five engraved stone pads in the map.
for x,y,k,lv in [(475,268,'archer',1),(645,380,'cannon',1),(815,492,'mage',2),(985,604,'guard',1),(1155,716,'medic',1),(985,268,'bomber',1)]:
    sprite(f'cat_{k}_0.png',(x-74,y-128,148,148))
    if lv>1:
        for i in range(lv): d.ellipse((x-15+i*15,y+35,x-6+i*15,y+44),fill=(247,193,96,255),outline=(74,54,38,255),width=1)
# Enemies enter from the left; varied types and sizes match the real runtime.
for x,y,k,sc,hp in [(115,268,'puppy',.83,.72),(255,380,'runner',.78,.53),(350,492,'bulldog',1.05,.82),(190,604,'doberman',.9,.45),(220,716,'puppy',.83,.85),(350,268,'doberman',.9,.9)]:
    w=int(184*sc); h=int(184*sc); sprite(f'dog_{k}_2.png',(int(x-w/2),int(y-h+20),w,h))
    bw=int(72*sc); by=int(y-115*sc); rr((int(x-bw/2),by,int(x+bw/2),by+10),(37,34,34,240),(27,25,25,255),5,1)
    rr((int(x-bw/2+2),by+2,int(x-bw/2+2+(bw-4)*hp),by+8),(190,66,59,255),(190,66,59,255),3,1)
# Projectile trails and small impact effects.
for x,y,c in [(420,236,(255,219,127,255)),(510,350,(255,219,127,255)),(675,462,(158,120,239,255)),(760,574,(245,202,119,255))]:
    d.line((x+22,y,x-13,y),fill=c,width=5); d.ellipse((x-7,y-7,x+7,y+7),fill=c)
# Compact top HUD.
def panel(x,y,w,h):
    rr((x+4,y+6,x+w+4,y+h+6),(23,26,34,245),(11,14,20,255),17,2); rr((x,y,x+w,y+h),(51,43,43,250),(213,169,99,255),17,2)
panel(18,16,304,68); d.ellipse((33,27,73,67),fill=(239,185,91,255)); txt('320',(85,23),31,(255,238,199,255),True)
panel(337,16,205,68); d.ellipse((352,29,391,68),fill=(187,66,68,255),outline=(255,218,205,255),width=2); txt('♥',(371,48),23,(255,239,230,255),True,'mm'); txt('100',(401,23),30,(255,238,199,255),True)
panel(652,13,310,72); txt('ВОЛНА 2 / 4',(807,37),23,(255,237,202,255),True,'mm'); rr((674,59,940,72),(29,28,31,255),(90,72,57,255),6,1); rr((676,61,810,70),(211,153,73,255),(211,153,73,255),4,1)
for x,s,w in [(1164,'2x',70),(1240,'Ⅱ',58),(1304,'МЕНЮ',95),(1405,'?',52),(1463,'ВЫХОД',119)]:
    is_exit=s=='ВЫХОД'; rr((x,20,x+w,73),(102,47,49,255) if is_exit else (81,63,54,255),(204,119,105,255) if is_exit else (222,177,106,255),12,2); txt(s,(x+w/2,47),16 if is_exit else 19,(255,232,215,255) if is_exit else (250,237,210,255),True,'mm')
# Castle health panel.
rr((1344,116,1574,155),(43,37,35,245),(213,169,105,255),12,2); txt('ЗДОРОВЬЕ КРЕПОСТИ',(1459,127),12,(219,198,164,255),True,'mm'); rr((1357,139,1560,149),(28,27,30,255),(30,27,27,255),5,1); rr((1359,141,1530,147),(104,185,107,255),(104,185,107,255),3,1)
# Bottom cards.
rr((15,758,1098,886),(39,34,35,248),(199,154,99,255),16,2)
catDefs=[('archer','Лучник',100),('cannon','Турель',155),('mage','Чародей',175),('guard','Страж',130),('bomber','Бомбокот',210),('medic','Медик',165)]
for i,(k,n,cost) in enumerate(catDefs):
    x=25+i*178; y=768; rr((x,y,x+166,y+107),(62,54,52,255),(138,111,86,255),13,2); sprite(f'cat_{k}_0.png',(x+9,y+8,78,75)); txt(n,(x+91,y+25),14,(250,235,209,255),True); d.ellipse((x+94,y+72,x+113,y+91),fill=(235,181,82,255)); txt(str(cost),(x+137,y+82),17,(255,229,178,255),True,'mm')
panel(1110,758,472,128); txt('ГЛАВА 1  •  ЗЕЛЁНЫЕ ПОЛЯ',(1127,768),16,(221,179,111,255),True)
rr((1126,802,1322,862),(81,63,54,255),(222,177,106,255),12,2); txt('НАЧАТЬ ВОЛНУ',(1224,832),18,(250,237,210,255),True,'mm')
rr((1337,802,1559,862),(81,63,54,255),(222,177,106,255),12,2); txt('ЛЕДЯНАЯ ВОЛНА  90',(1448,832),17,(250,237,210,255),True,'mm')
im.convert('RGB').save(ROOT/'preview_native_game.png',quality=94)
