"""Compare single-marker and fitted-curve estimates on the same Blender images.
Run python -B curve6/movie.py [--preview]. All frame numbers are 1-based.
Only detections and predictions are drawn. Fixed-window panels show the approach
sequence, even when a controller would already have lifted. In the replay the
controller stops using new estimates on the trigger frame.
"""
from pathlib import Path
import argparse, subprocess, sys, time
import numpy as np
import cv2
from PIL import Image,ImageDraw
D=Path(__file__).resolve().parent
ROOT=D.parent
sys.path.insert(0,str(ROOT/'lead6'))
from film6 import (View,text,read,place,badge,head,ff,W,H,CW,CH,M,BG,CARD,DARK,INK,SUB,JADE,BLUE,GOLD,LINE,WARN)
LO,HI=8.,22.
TAG=('右手','左手')
def img0():
    img=Image.new('RGB',(W,H),BG)
    return img,ImageDraw.Draw(img)
def number(v,nd=2,lead=False):
    if v is None or not np.isfinite(v):return '—'
    rounded=round(float(v),nd)
    if lead and rounded==LO and v<LO:return '<8'
    if lead and rounded==HI and v>HI:return '>22'
    return f'{rounded:.{nd}f}'
def mm(v,nd=2,lead=False):
    s=number(v,nd,lead)
    return s if s=='—' else s+' mm'
def ready(v):
    return v is not None and len(v)==2 and np.isfinite(np.array(v,float)).all()

OLD=ROOT/'pixel6'
CODES='ABCDEF'
END=dict(zip(CODES,[95,101,97,96,95,96]))
SIDE={'B':1,'C':0}   # model's left and right
FOCUS=(('B',99),('C',95),('C',97))
ORANGE='#FFAA77'
FIT='#82E4FF'
THEME=(ORANGE,JADE)
NAMES=('单点','局部曲线 + 轨迹预测')
def keyframes(code):
    return range(END[code]-2,END[code]+1)
def indices(row):
    return {z['frame']:z for z in row['frames']}
def present(v):
    return v is not None and bool(np.isfinite(v))
def lead_color(v):
    return JADE if within(v) else WARN if present(v) else SUB
def curve(z,side,eye):
    lines=z.get('curves')
    if not lines or not lines[side]:return []
    return [pt[eye] for pt in lines[side] if pt and ready(pt[eye])]
def mode(z,side,new):
    k=z['kind'][side]
    if k==0:return '缺测',SUB
    if k==2:return '轨迹预测',GOLD
    if new and curve(z,side,0):return '曲线拟合',JADE
    return ('图像估计',JADE) if new else ('单点估计',ORANGE)
def icon(d,x,y,k,r=13):
    if k is None:return
    x,y=round(x),round(y)
    colors={'hand':INK,'pred':GOLD,'old':ORANGE,'new':JADE,'fit':FIT}
    for color,w in [(BG,8),(colors[k],4)]:
        if k=='hand':
            d.line((x-r,y,x+r,y),color,w)
            d.line((x,y-r,x,y+r),color,w)
        elif k=='fit':
            d.line((x-r,y+2,x,y-2,x+r,y+1),color,w)
        elif k in ('old','pred'):
            if k=='old':
                xy=[(x-r,y-r),(x-r,y+r),(x+r,y+r),(x+r,y-r),(x-r,y-r)]
            else:
                xy=[(x,y-r),(x-r,y),(x,y+r),(x+r,y),(x,y-r)]
            d.line(xy,color,w,joint='curve')
        else:
            a=r+w*.5
            d.ellipse((x-a,y-a,x+a,y+a),outline=color,width=w)
def legend(d,suffix=''):
    for x,k,title in [(45,'hand','手底估计'),(205,'old','单点估计'),(373,'new','新版估计'),(540,'fit','拟合曲线'),(707,'pred','轨迹预测')]:
        icon(d,x,1038,k,10)
        text(d,x+22,1038,title,20,INK)
    text(d,W-M,1038,suffix,20,SUB,False,'rm',W-900)
def within(v):
    return v is not None and LO<=v<=HI
def meter(d,x,y,count,w=153):
    for k in range(3):
        a=x+k*(w/3);b=a+w/3-5
        d.rounded_rectangle((a,y,b,y+8),4,fill=JADE if k<count else LINE)
def path_for(name):
    p=Path(name)
    return p if p.is_absolute() else D/p
def load_rgb(path):
    with Image.open(path_for(path)) as im:return im.convert('RGB')
def crop(center,sz,w,h,scale=1.):
    width,height=sz
    ww=min(width,int(w*scale))
    hh=min(height,int(ww*h/w))
    uu=np.clip(int(round(center[0]-ww/2)),0,width-ww)
    vv=np.clip(int(round(center[1]-hh/2)),0,height-hh)
    return int(uu),int(vv),int(uu+ww),int(vv+hh)
def sidename(s):
    return '右侧' if s==0 else '左侧'
def uv(z,what,eye,j):
    view=z.get(what)
    if view is None or view[j] is None:return None
    return view[j][eye]

def image(code,f,eye):
    p=OLD/'photos'/code/f'{f:03d}_{"LR"[eye]}.png'
    src=load_rgb(p)
    if src.size!=(1600,960):raise ValueError('Expected the original 1600x960 Blender image: '+str(p))
    return src
def details(src,box,w,h,side,eye,old,new):
    tile=src.resize((w,h),Image.Resampling.BICUBIC,box=box)
    d=ImageDraw.Draw(tile)
    x,y,u,v=box
    def xy(p):return (round((p[0]+.5-x)*w/(u-x)),round((p[1]+.5-y)*h/(v-y)))
    if new:
        line=[xy(p) for p in curve(new,side,eye)]
        if len(line)>1:
            for color,width in ((BG,7),(FIT,3)):
                d.line(line,color,width,joint='curve')
    hand=uv(new or old,'hands',eye,side)
    if ready(hand):icon(d,*xy(hand),'hand',12)
    for row,k,r in [(old,'old',20 if new else 16),(new,'new',13)]:
        if row is None:continue
        rim=uv(row,'rims',eye,side)
        if ready(rim) and row['kind'][side]:
            icon(d,*xy(rim),'pred' if row['kind'][side]==2 else k,r)
    return tile
def choose_box(seq,side,eye,w,h,overview=False):
    # Common crop per eye so the left and right methods cannot drift apart.
    hands=[uv(z,'hands',eye,side) for z in seq]
    rims=[uv(z,'rims',eye,side) for z in seq]
    hands=[p for p in hands if ready(p)];rims=[p for p in rims if ready(p)]
    points=rims if overview and rims else hands+rims
    if not points:raise ValueError('Cannot center crop without any estimates')
    p=np.array(points)
    center=(p.max(0)+p.min(0))*.5
    width=max(116 if overview else 173,np.ptp(p[:,0])+35,(np.ptp(p[:,1])+(30 if overview else 52))*w/h)
    return crop(center,(1600,960),w,h,width/w)
def outcome(row):
    if row['success']:return '穿衣达标',JADE
    if not row['trigger']:return '未触发',WARN
    if not row['entry']:return '未同时入袖',WARN
    if not row['thread']:return '未完全贯通',WARN
    return '未保持覆盖',WARN
def trigger_text(row):
    return f"第 {row['trigger']} 帧触发" if row['trigger'] else '未触发提拉'
def compare_intro(old,new):
    img,d=img0()
    head(img,1,'袖窿最低点定位对比','同一张左镜头图中叠加两种估计。旧版在 B、C 组这三帧选中了相邻色标，估计超前量不足 8 mm。',
         f"单点方案    /    {sum(r['success'] for r in old.values())} 组穿衣达标，共 6 组",'固定双目机位    ·    同一接近序列    ·    提拉条件不变')
    for i,(c,f) in enumerate(FOCUS):
        side=SIDE[c];x=M+i*(CW+14)
        a,b=[indices(src[c])[f] for src in (old,new)]
        d.rectangle((x,134,x+CW-1,879),fill=CARD)
        text(d,x+22,170,f'{c} 组    /    模特{sidename(side)}',27,INK,True)
        text(d,x+CW-22,170,f'第 {f} 帧',23,SUB,False,'rm')
        box=choose_box([a,b],side,0,CW,367,True)
        img.paste(details(image(c,f,0),box,CW,367,side,0,a,b),(x,208))
        for j,title in enumerate(('单点','曲线方案')):
            text(d,x+353+j*213,620,title,23,THEME[j],True,'rm')
        for j,(label,key) in enumerate([('超前量','lead'),('三维误差','err'),('估计方式',None)]):
            y=691+j*74
            d.line((x+22,y-35,x+CW-24,y-35),LINE,1)
            text(d,x+24,y,label,23,SUB)
            for k,r in enumerate((a,b)):
                if key:
                    v=r[key][side];s=mm(v,lead=key=='lead')
                    fg=lead_color(v) if key=='lead' else INK
                else:s,fg=mode(r,side,k)
                text(d,x+353+k*213,y,s,25,fg,True,'rm')
    text(d,M,945,'双侧袖窿最低点均低于手底并向前超出 8 至 22 mm，每帧至少一侧有双目观测，连续 3 帧才提拉。',27,INK,True)
    legend(d,'三维误差只用于事后评分。左右均按模特自身区分。')
    return img

def rows_for_frame(code,current,old,new):
    im,d=img0()
    side=SIDE[code];rng=keyframes(code)
    names=(NAMES[0]+'估计',NAMES[1])
    records=[indices(r) for r in (old,new)]
    head(im,2 if code=='B' else 3,f'{code} 组   /   模特{sidename(side)}袖窿放大',
         '两种方案使用同一对双目图。表格按固定三帧离线复核，若已启动提拉，后续接近图像不再参与控制。',
         f'第 {current} 帧    /    第 {min(rng)} 至 {max(rng)} 帧',
         '表内距离单位为 mm    ·    双侧超前量目标 8 至 22 mm')
    ww,hh=458,370
    seq=[r[f] for r in records for f in rng]
    boxes=[choose_box(seq,side,e,ww,hh) for e in (0,1)]
    eyes=[image(code,current,e) for e in (0,1)]
    for j,(row,tab) in enumerate(zip((old,new),records)):
        x=M+939*j;w=925
        tr=row['trigger'];s=tab[current]
        d.rectangle((x,126,x+w-1,993),fill=CARD)
        text(d,x+21,159,names[j],26,THEME[j],True)
        text(d,x+w-20,159,trigger_text(row),23,INK,True,'rm')
        for eye in (0,1):
            u=x+(w-ww)*eye
            tile=details(eyes[eye],boxes[eye],ww,hh,side,eye,s if not j else None,s if j else None)
            im.paste(tile,(u,193))
            badge(d,u+11,220,'左镜头' if not eye else '右镜头',INK,18)
        m,fg=mode(s,side,j)
        text(d,x+20,601,m,22,fg,True)
        text(d,x+172,601,sidename(side)+'超前量',22,SUB)
        v=s['lead'][side]
        text(d,x+468,601,mm(v,lead=True),26,lead_color(v),True,'rm')
        text(d,x+550,601,'三维误差',22,SUB)
        text(d,x+w-23,601,mm(s['err'][side]),26,INK,True,'rm')
        cols=[69,236,415,613,820]
        d.rectangle((x,639,x+w-1,704),fill=DARK)
        for u,t in zip(cols,['帧号','右侧超前量','左侧超前量',sidename(side)+'三维误差','连续达标']):
            text(d,x+u,670,t,21,SUB,False,'mm')
        for ii,f in enumerate(rng):
            z=tab[f]
            y=746+78*ii
            if f==current:
                d.rectangle((x,y-39,x+w-1,y+39),fill='#193D50')
                d.rectangle((x,y-39,x+6,y+39),fill=THEME[j])
            else:d.line((x+12,y-39,x+w-13,y-39),LINE,1)
            text(d,x+cols[0],y,str(f),27,THEME[j] if f==current else INK,True,'mm')
            for k in (0,1):
                n=z['lead'][k]
                text(d,x+cols[k+1],y,number(n,lead=True),27,lead_color(n),True,'mm')
            text(d,x+cols[3],y,number(z['err'][side]),26,INK,True,'mm')
            n=z['run']
            label='仅复核' if tr and f>tr else f'{n} 帧' if tr!=f else f'{n} 帧提拉'
            text(d,x+cols[-1],y,label,23,SUB if tr and f>tr else JADE if tr==f else INK,True,'mm')
        text(d,x+20,966,'关键三帧双侧平均三维误差',19,SUB)
        text(d,x+w-22,966,mm(row['rim_mm']),23,INK,True,'rm')
    legend(d,'绿色数值表示超前量在目标范围内。实际提拉还需通过高度和连续帧检查。')
    return im


def temporal(new):
    img,d=img0()
    head(img,4,'短时预测与重新定位','同一侧连续三帧的左镜头图。短时预测可补足缺测，色标重新可见后再用双目图像修正。',
         '曲线方案    /    两段接近动作','画面上方为模特右侧，下方为模特左侧')
    details_raw=read(D/'detection.json') if (D/'detection.json').exists() else {}
    for i,(code,side,f0) in enumerate([('F',0,92),('C',1,95)]):
        frames=indices(new[code])
        seq=[frames[f] for f in range(f0-1,f0+2)]
        diag=indices(details_raw[code])[f0]['diag'][side] if code in details_raw else {}
        title='F 组右侧' if not i else 'C 组左侧'
        expl='对比连续三帧的估计来源与前后距离。'
        if not i and seq[1]['kind'][side]==2:
            expl='第 92 帧用前几帧轨迹外推。另一侧超前量为 '+mm(seq[1]['lead'][1-side],lead=True)+'，未达到提拉条件。'
        if i and diag.get('recovered'):
            expl='第 95 帧重新识别到此前缺失的色标，修正最低点。第 95 至 97 帧的双侧判断见上一页。'
        top=125+436*i
        text(d,M,top+22,title,24,BLUE,True)
        text(d,M+173,top+22,expl,22,INK)
        w,h=CW,289
        box=choose_box(seq,side,0,w,h,True)
        for j,z in enumerate(seq):
            x=M+j*(CW+14);y=top+52;f=z['frame']
            img.paste(details(image(code,f,0),box,w,h,side,0,None,z),(x,y))
            badge(d,x+12,y+29,f'第 {f} 帧',INK,20)
            d.rectangle((x,y+h,x+w-1,y+h+65),fill=CARD)
            label,col=mode(z,side,True)
            text(d,x+18,y+h+32,label,21,col,True)
            val=z['lead'][side]
            text(d,x+160,y+h+32,'超前 '+mm(val,lead=True),20,lead_color(val),True)
            text(d,x+w-18,y+h+32,'误差 '+mm(z['err'][side]),20,INK,False,'rm')
    legend(d,'单侧超前量进入范围还需另一侧同时满足。误差为三维距离。')
    return img

class Trial:
    def __init__(self,rec):
        self.info=rec
        self.code=rec['code']
        self.tr=int(rec.get('trigger') or 0)
        self.entry=int(rec.get('entry') or 0)
        self.thread=int(rec.get('thread') or 0)
        self.success=bool(rec.get('success'))
        self.path=path_for(rec.get('source',self.code+'.npz'))
        if self.path.suffix!='.npz':self.path=self.path.with_suffix('.npz')
        self.v=v=View(self.path,CW,CH)
        self.height=round(v.height_m*100,1)
        self.n=v.n
        self.obs={int(z['frame']):z for z in rec['frames'] if not self.tr or z['frame']<=self.tr}
        self.start=min(self.obs)
        self.stop=self.tr or self.n
        assert self.stop<=self.n and v.fps==90 and v.q is not None and v.body==self.code+'2'
        if self.success:assert 0<self.tr<=self.entry<=self.thread<=self.n
        if self.tr:assert self.obs[self.tr]['run']>=3
        v.set_camera(8.,6.,(.023,-.47,.944),2.064*CW/CH)
        self.cache=None
    def state(self,f):
        if f>=self.n:
            if self.success:return '穿衣达标',JADE
            return ('未触发' if not self.tr else '提拉结束'),WARN
        if self.tr and f>=self.tr:
            if self.thread and f>=self.thread:return '已贯通',JADE
            if self.entry and f>=self.entry:return '已入袖',JADE
            return ('触发提拉' if f==self.tr else '提拉中'),JADE
        if f<self.start:return '准备接近',BLUE
        if f in self.obs and self.obs[f]['run']>0:return '连续判定',GOLD
        return '等待触发',BLUE
    def outcome(self):
        if self.success:return '双臂贯通，双肩覆盖'
        if not self.tr:return '未触发提拉'
        if not self.entry:return '双手未同时入袖'
        if not self.thread:return '未完全贯通'
        return '末段未保持覆盖'
    def panel(self,i):
        i=min(i,self.n-1)
        if self.cache and self.cache[0]==i:return self.cache[1]
        f=i+1
        tile=Image.new('RGB',(CW,CH),CARD)
        width=400;off=(CW-width)//2
        photo=Image.fromarray(cv2.cvtColor(self.v.frame(i),cv2.COLOR_BGR2RGB))
        tile.paste(photo.crop((off,0,off+width,CH)),(0,0))
        d=ImageDraw.Draw(tile)
        x=width+15;r=CW-15
        d.rectangle((width,0,CW,53),fill=DARK)
        text(d,x,26,self.code,29,INK,True)
        text(d,r,26,f'{self.height:.1f} cm',20,SUB,False,'rm')
        msg,col=self.state(f)
        text(d,x,84,msg,25,col,True)
        text(d,r,84,f'{f} 帧',16,SUB,False,'rm')
        d.line((x,114,r,114),LINE,1)
        triggered=bool(self.tr and f>=self.tr)
        z=self.obs.get(self.tr if triggered else f)
        for j in (0,1):
            y=139+88*j
            label,fg=mode(z,j,True) if z is not None else ('尚未判定',SUB)
            if triggered:label='触发时';fg=SUB
            val=z['lead'][j] if z is not None else None
            text(d,x,y,sidename(j),18,INK,True)
            text(d,r,y,label,17,fg,False,'rm')
            text(d,x,y+37,number(val,1,lead=True),25,JADE if within(val) else INK if val is not None else SUB,True)
            text(d,r,y+38,'mm',17,SUB,False,'rm')
            d.line((x,y+61,r,y+61),LINE,1)
        run=int(z['run']) if z else 0
        text(d,x,316,'触发时连续' if triggered else '连续达标',17,SUB)
        text(d,r,316,f'{run} 帧',21,JADE if run>=3 else INK,True,'rm')
        meter(d,x,338,run,186)
        note=self.outcome() if f==self.n else f'第 {self.tr} 帧触发' if triggered else (
            f'第 {self.start} 帧开始判定' if f<self.start else '等待两侧同时达标')
        text(d,x,383,note,18,col if f==self.n else INK,False,'lm',r-x)
        self.cache=(i,tile)
        return tile
def grid(cases,i,total):
    img,d=img0()
    head(img,5,'曲线方案的六组穿衣回放','双侧均低于手底并超前 8 至 22 mm，每帧至少一侧有双目观测。连续 3 帧达标才提拉。',
         f'第 {i+1:03d} 帧    /    {total} 帧',f'第三视角   ·   90 Hz 采样   ·   慢放')
    for j,c in enumerate(cases):img.paste(c.panel(i),place(j))
    d.polygon([(42,1028),(52,1038),(42,1048),(32,1038)],fill=GOLD)
    text(d,66,1038,'前襟夹点',19,INK)
    text(d,239,1038,'右栏显示双目估计的超前量，提拉后保留触发帧读数。',20,SUB)
    n=sum(0<c.tr<=i+1 for c in cases)
    ok=sum(c.success and c.n<=i+1 for c in cases)
    text(d,W-M,1038,f'已触发  {n} / 6       穿衣达标  {ok} / 6',22,JADE,True,'rm')
    return img

def stats(old,new,metrics):
    im,d=img0()
    head(im,6,'袖窿最低点的定位误差','每组固定 3 帧，双侧共 36 个点位。两种方案均在同一接近序列上离线复核，缺测不计入均值。',
         '单点与局部曲线对照    /    六种体型','三维距离与超前量误差单位均为 mm')
    groups=(old,new);key=[m['key'] for m in metrics]
    upper=max([1]+[r['rim_mm'] for group in groups for r in group.values() if present(r['rim_mm'])])
    d.rectangle((M,133,921,799),fill=CARD)
    text(d,M+24,177,'各组关键帧的三维平均误差',24,INK,True)
    for i,(title,col) in enumerate(zip(('单点','曲线方案'),THEME)):
        u=560+139*i
        d.rectangle((u,171,u+29,183),fill=col)
        text(d,u+40,177,title,21,col,True)
    for i,c in enumerate(CODES):
        y=267+94*i
        d.line((M+22,y-46,895,y-46),LINE,1)
        text(d,M+24,y,c,29,INK,True)
        text(d,M+92,y,f'{END[c]-2}–{END[c]} 帧',21,SUB)
        for j,group in enumerate(groups):
            m=group[c]['rim_mm']
            yy=y-18+j*37
            if present(m):
                d.rectangle((258,yy-8,258+500*m/upper,yy+8),fill=THEME[j])
            text(d,880,yy,number(m),22,THEME[j],True,'rm')
    x=941
    d.rectangle((x,133,W-M,799),fill=CARD)
    text(d,x+23,177,'六组关键帧合计',24,INK,True)
    for j,title in enumerate(('单点','曲线方案')):
        text(d,x+624+j*280,177,title,23,THEME[j],True,'rm')
    render=lambda m,k: ('%d / %d'%(m[k],m['n'])) if k in ('under10','found') else (
        '%d / %d'%(m['direct'],m['predictions']) if k=='origin' else number(m[k]))
    for i,(name,k) in enumerate([('有估计 / 应测点位','found'),('双目估计 / 轨迹预测','origin'),('三维平均误差','mean'),('三维误差中位数','median'),('三维误差第 95 百分位','p95'),('最大三维误差','peak'),('三维误差 ≤ 10 mm / 应测点位','under10'),('超前量平均绝对误差','lead_mae')]):
        y=257+i*71
        d.line((x+22,y-36,W-M-23,y-36),LINE,1)
        text(d,x+24,y,name,22,INK)
        for j,m in enumerate(key):text(d,x+624+j*280,y,render(m,k),24,THEME[j],True,'rm')
    text(d,M,851,'实际判定期',25,INK,True)
    text(d,M+208,851,'从第 78 帧至各组触发或接近结束。判定期长短可能不同。',22,SUB)
    pair=metrics[-1].get('paired')
    if pair:
        u,v=pair['both_mean']
        text(d,W-M,851,f"共同检出 {pair['both_n']} 点的均误差    单点 {mm(u)}    曲线 {mm(v)}",21,BLUE,True,'rm')
    for j,m in enumerate(metrics):
        y=919+j*69;z=m['whole']
        d.rectangle((M,y-31,W-M,y+31),fill=CARD)
        for u,label in [(23,('单点','曲线方案')[j]),(290,f"双侧均有估计  {m['both_found']} / {m['frames']} 帧"),(757,f"有效点位  {z['found']} / {z['n']}"),(1140,f"三维平均误差  {mm(z['mean'])}"),(1542,f"≤ 10 mm   {z['under10']} / {z['n']}")]:
            text(d,M+u,y,label,22,INK if u>23 else THEME[j],u==23)
    return im
def summary(cases,old,metrics):
    img,d=img0()
    head(img,8,'六种体型的穿衣结果','双目机位、每组外套、前襟夹点与提拉条件保持不变。表内误差为固定三帧内的袖窿最低点三维平均误差。',
         '静止半握拳    /    每种方案每组各一次','离地 1.70 m    ·    基线 120 mm    ·    下俯 65°')
    for i,metric in enumerate(metrics):
        x=M+i*939
        d.rectangle((x,137,x+924,274),fill=CARD)
        text(d,x+22,176,NAMES[i],25,THEME[i],True)
        text(d,x+22,234,'穿衣达标',22,SUB)
        text(d,x+175,232,f"{metric['hits']} / 6    ({metric['hits']/6:.1%})",33,INK,True)
        text(d,x+560,232,f"关键均误差   {mm(metric['key']['mean'])}",24,INK,True)
    cols=[51,266,461,644,846,1061,1208,1369,1539]
    for i,(x,title) in enumerate(zip(cols,['体型','单点误差','曲线误差','单点触发帧','曲线触发帧','入袖帧','贯通帧','单点结果','曲线方案结果'])):
        text(d,x,321,title,22,ORANGE if i in (1,3,7) else JADE if i!=0 else SUB,True)
    for j,c in enumerate(cases):
        y=392+j*78
        a=old[c.code];b=c.info
        d.rectangle((M,y-38,W-M,y+38),fill=DARK if j%2 else CARD)
        text(d,cols[0],y,c.code,26,GOLD if c.code in 'BC' else INK,True)
        text(d,cols[0]+47,y,f'{c.height:.1f} cm',21,SUB)
        for x,val in zip(cols[1:7],[mm(a['rim_mm']),mm(b['rim_mm']),a['trigger'] or '未触发',c.tr or '未触发',c.entry if c.entry and c.tr else '—',c.thread if c.thread and c.tr else '—']):
            text(d,x,y,val,22,INK if val not in ('—','未触发') else SUB,val not in ('—','未触发'))
        label,fg=outcome(a)
        text(d,cols[7],y,label,22,fg,True)
        text(d,cols[8],y,c.outcome(),22,JADE if c.success else WARN,True)
    d.line((M,848,W-M,848),LINE,2)
    for y,k,v in [(891,'实际控制','入袖帧、贯通帧均指曲线方案。触发后停止视觉判定，所有误差仅用于事后分析。'),
                  (950,'穿衣达标','最后 20 帧双臂均贯通袖筒，双肩保持覆盖。夹具仍夹持前襟。若要求末段双手持续完全露出袖口，达标为 0/6。'),
                  (1009,'试验范围','这六组使用相同的接近图像分别评估两种方案，结果仅代表本轮仿真。')]:
        text(d,45,y,k,22,BLUE,True)
        text(d,195,y,v,21,SUB,False,'lm',W-M-200)
    return img

def generate(cfg,out,preview=False,metrics=None):
    def save(im,name):
        im.save(out/(name+'.png'),compress_level=3)
    recs=cfg['trials']
    old={r['code']:r for r in read(OLD/'video.json')['trials']}
    new={r['code']:r for r in recs}
    both=(read(OLD/'metrics.json'),read(D/'metrics.json') if metrics is None else metrics)
    for data,m in zip((old,new),both):
        assert m['hits']==sum(r['success'] for r in data.values())
        assert m['triggers']==sum(bool(r['trigger']) for r in data.values())
        errs=[]
        for c,row in data.items():
            sub=[v for f in keyframes(c) for v in indices(row)[f]['err'] if present(v)]
            assert not sub or np.isclose(np.mean(sub),row['rim_mm'],atol=.001)
            errs.extend(sub)
        assert len(errs)==m['key']['found'] and np.isclose(np.mean(errs),m['key']['mean'],atol=.001)
    im=compare_intro(old,new)
    save(im,'Cover')
    if not preview:yield im,174
    for c in SIDE:
        for n,f in enumerate(keyframes(c)):
            im=rows_for_frame(c,f,old[c],new[c])
            save(im,f'{c}{f:03d}')
            if not preview:yield im,[88,41,88][n]
    im=temporal(new)
    save(im,'Temporal')
    if not preview:yield im,186
    print('Stereo review ready',flush=True)
    cases=[]
    try:
        for r in recs:cases.append(Trial(r))
        last=max(t.n for t in cases)
        capture=min(last-1,max(new[c]['trigger'] or END[c] for c in SIDE)-1)
        d=max(285,last)
        for i in ([capture,last-1] if preview else range(last)):
            frame=grid(cases,i,last)
            if i==capture:save(frame,'Full')
            if i==last-1:save(frame,'End')
            if not preview:
                k=(i+1)*d//last-i*d//last
                yield frame,k+int(90<=i<=101)*5+int(i==0)*22+int(i==last-1)*43
                if i%60==0:print('Replay',i+1,'of',last,flush=True)
        im=stats(old,new,both);save(im,'Stats')
        if not preview:yield im,234
        from noise_film import sensitivity
        im=sensitivity();save(im,'Noise')
        if not preview:yield im,217
        im=summary(cases,old,both);save(im,'Summary')
        if not preview:yield im,230
    finally:
        for c in cases:c.v.close()
def main(config,out,preview=False):
    tick=time.monotonic()
    out.mkdir(exist_ok=True,parents=True)
    cfg=read(config)
    assert ''.join(c['code'] for c in cfg['trials'])=='ABCDEF'
    path=out/'Compare.mp4';temp=out/'Compare.part.mp4'
    proc=None;n=0
    try:
        if not preview:
            cmd=[ff.get_ffmpeg_exe(),'-hide_banner','-loglevel','error','-y','-f','rawvideo','-pix_fmt','rgb24','-s','1920x1080','-r','30','-i','-','-an','-c:v','libx264','-threads','3','-preset','veryfast','-crf','16','-pix_fmt','yuv420p','-movflags','+faststart',str(temp)]
            proc=subprocess.Popen(cmd,stdin=subprocess.PIPE)
        for img,count in generate(cfg,out,preview):
            buf=img.tobytes()
            for _ in range(count):proc.stdin.write(buf)
            n+=count
    finally:
        if proc:
            proc.stdin.close()
            if proc.wait():raise RuntimeError('ffmpeg encoding failed')
    if not preview:
        count,seconds=ff.count_frames_and_secs(str(temp))
        assert n==count and abs(seconds-n/30)<.1
        temp.replace(path)
        print(path,n,seconds,flush=True)
    print('Elapsed',round(time.monotonic()-tick,1),'s',flush=True)
if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--preview',action='store_true')
    parser.add_argument('--config',type=Path,default=D/'video.json')
    args=parser.parse_args()
    main(args.config,D/'movie_preview' if args.preview else D,args.preview)
