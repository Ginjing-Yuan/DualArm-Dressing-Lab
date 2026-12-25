"""Render six synchronized real trials, then an event-aligned sleeve cutaway.
    python lead6/film6.py
    python lead6/film6.py --preview  # render a few stills only
Each frame number shown is one-based. A trajectory ends at its last sample.
An occluded minimum is always a simulated annotation, never a camera measurement.
"""
from pathlib import Path
import sys,json,subprocess,time,functools,argparse
import numpy as np
from PIL import Image,ImageDraw,ImageFont
import cv2
D=Path(__file__).resolve().parent
sys.path.insert(0,str(D.parent/'build/movie_tools'))
from view6 import View
import imageio_ffmpeg as ff

W,H=1920,1080
CW,CH=612,430
M,G=28,14
TOP=116
BG='#091925';CARD='#102B3A';DARK='#0E2333';LINE='#2D4B5D'
INK='#F1F6FA';SUB='#ADC3D1';JADE='#36E0BD';WARN='#FFA188';BLUE='#9CD1FF';GOLD='#FFB634'
RED='#FF6563';WHITE='#FFFFFF'
def read(p):
    return json.loads(p.read_text(encoding='utf-8-sig'))
@functools.lru_cache(None)
def font(size,b):
    return ImageFont.truetype('C:/Windows/Fonts/msyh'+('bd' if b else '')+'.ttc',size)
def text(d,x,y,s,size=19,col=INK,b=False,anchor='lm',maxw=None):
    s=str(s)
    if maxw:
        while size>14 and font(size,b).getlength(s)>maxw:size-=1
    d.text((int(x),int(y)),s,font=font(size,b),fill=col,anchor=anchor)
def dot(d,x,y,r,col):
    x,y=int(x),int(y)
    d.ellipse((x-r,y-r,x+r,y+r),fill=col)
def point(d,x,y,low=True):
    if low:
        dot(d,x,y,9,BG);dot(d,x,y,7,GOLD);dot(d,x,y,2,BG)
    else:
        for col,width in [(BG,8),(WHITE,4)]:
            d.line((x-8,y,x+8,y),col,width)
            d.line((x,y-8,x,y+8),col,width)
def badge(d,x,y,s,c,sz=18):
    width=int(font(sz,True).getlength(s)+22)
    d.rounded_rectangle((x,y-16,x+width,y+16),7,fill=BG)
    text(d,x+11,y-1,s,sz,c,True)
def number(v):
    # Avoid rounding an out-of-band value to a displayed in-band number.
    if 9.95<=v<10:return '<10'
    if 20<v<20.05:return '>20'
    return f'{v:+.1f}' if abs(v)>=.05 else '0.0'
def place(k):
    return M+(CW+G)*(k%3),TOP+(CH+G)*(k//3)
def runlen(good):
    t=np.arange(len(good))+1
    return t-np.maximum.accumulate(np.where(good,0,t))

class Trial:
    def __init__(self,s,source=D):
        self.s=s;f=source/(s+'.npz')
        m=self.meta=read(source/(s+'_result.json'))
        self.info=read(source/(s+'_vis.json'))
        self.tr=int(m['trigger']);self.entry=int(m.get('entry') or 0)
        self.thread=int(m.get('thread') or 0)
        self.eye_ok=bool(self.info['valid_trigger'])
        self.success=bool(self.tr and self.eye_ok and m['success'])
        self.view=View(f,CW,CH)
        a=self.view
        self.n=a.n;self.height=a.height_m*100;self.tips=a.tips
        assert a.body==s+'2' and a.fps==90 and 0<=self.tr<=self.n
        assert self.info['trigger']==self.tr and self.info['frames']==self.n
        with np.load(source/(s+'_vis.npz')) as v:
            self.low=v['low_xyz']
            self.vis=v['low_visible'].astype(bool)
            self.lead=v['front_mm'];self.dz=v['height_mm']
            self.run=v['seen_run'];self.geom=v['run']
            ids=v['low']
            true=a.v[:,a.rings]
            np.testing.assert_array_equal(true[...,2].argmin(2),ids)
            np.testing.assert_allclose(true[np.arange(self.n)[:,None],np.arange(2),ids],self.low,atol=1e-7)
            np.testing.assert_allclose(v['tips'],self.tips,atol=1e-7)
            np.testing.assert_allclose(self.lead,(self.tips[None,:,1]-self.low[:,:,1])*1000,atol=.001)
            np.testing.assert_allclose(self.dz,(self.low[:,:,2]-self.tips[None,:,2])*1000,atol=.001)
            self.obst=v['block'][np.arange(self.n)[:,None],np.arange(2),ids]
            self.names=list(v['block_names'].astype(str))
            np.testing.assert_array_equal(self.vis,(self.obst==0).all(2))
        self.inband=(self.lead>=10)&(self.lead<=20)
        self.lower=self.dz<0
        self.geom_ok=self.inband&self.lower
        np.testing.assert_array_equal(self.run,runlen((self.geom_ok&self.vis).all(1)))
        np.testing.assert_array_equal(self.geom,runlen(self.geom_ok.all(1)))
        self.upto=self.tr or self.n
        # In execute.control() the first 77 samples position the garment.
        # Count only the following approach frames in the decision statistics.
        self.start=max(0,int(m.get('gate_start',78 if 'trajectory' in m else 1))-1)
        eligible=np.arange(self.n)>=self.start
        self.run=runlen(eligible&(self.geom_ok&self.vis).all(1))
        self.geom=runlen(eligible&self.geom_ok.all(1))
        self.best=int(self.run[:self.upto].max())
        self.best_geom=int(self.geom[:self.upto].max())
        self.event=self.tr-1 if self.tr else self.closest()
        self.last=None
        self.full()
    def full(self):
        # Uniform camera and fixed physical scale for all bodies.
        self.view.set_camera(8.,6.,(.023,-.47,.944),2.064*CW/CH)
    def detail(self):
        self.view.set_camera(6.,17.,(0.,-.53,float(self.tips[:,2].mean())+.012),1.078)
    def closest(self):
        if self.meta.get('closest'):
            i=int(self.meta['closest'])-1
            if not (0<=i<self.n):raise ValueError('Closest sample out of range')
            return i
        # No extrapolation. Prefer the longest simultaneous run, then smallest
        # worst geometric violation; use visibility and centring to break ties.
        gap=np.maximum(np.abs(self.lead-15.)-5.,0.)+np.maximum(self.dz,0.)
        return int(np.lexsort((np.max(abs(self.lead-15),axis=1),-self.vis.sum(1),
                                gap.max(1),-self.run))[0])
    def block(self,i,j):
        if self.vis[i,j]:return '双目可见'
        words={'hand':'手部遮挡','other_body':'人体遮挡','cloth':'衣片遮挡',
               'extra':'机械臂遮挡','outside':'视野以外','merged':'标记重叠'}
        kinds=[self.names[k] for k in self.obst[i,j] if k>0]
        return words.get(kinds[0],'双目不可见')
    def reason(self):
        if self.success:return '双臂贯通，双肩覆盖'
        if self.meta.get('stop')=='stretch':return '布料局部伸长超限'
        if self.tr:
            if not self.eye_ok:return '触发窗口被遮挡'
            if self.meta.get('stop')=='missed sleeve':
                return '试提后未保持双侧入袖' if self.entry else '试提后双手未同时入袖'
            if not self.entry:return '试提后双手未同时入袖'
            if not self.thread:return '双侧袖筒未同时贯通'
            return '末段未保持贯通和覆盖'
        if self.best_geom>=3:
            covered=(self.geom>0)&(~self.vis[:,1])
            if covered.any() and self.vis[self.geom>0,0].all():
                return '左侧最低点受挡'
            return '几何达标，双目受挡'
        if self.best_geom>0:
            j=int(self.run[:self.upto].argmax())+1
            if j<self.upto and self.lead[j,0]<10 and not self.vis[j,1]:
                return '右侧回落，左侧受挡'
            return '连续不足 3 帧，另有遮挡' if self.best<self.best_geom else '几何连续不足 3 帧'
        band=self.inband[self.start:]
        if band.all(1).any():return '超前达标时高度不符'
        if band.any(0).all():return '两侧未同时进入范围'
        missing=np.flatnonzero(~band.any(0))
        return ('双侧' if len(missing)==2 else '右侧' if missing[0]==0 else '左侧')+'超前量未达标'
    def state(self,i):
        f=i+1
        if f>=self.n:
            if self.success:return '穿衣达标',JADE
            return ('试提结束' if self.tr else '已停止'),WARN
        if self.tr and f>=self.tr:
            if not self.eye_ok:return '复核未过',WARN
            if self.thread and f>=self.thread:return '已贯通',JADE
            if self.entry and f>=self.entry:return '已入袖',JADE
            return ('触发提拉' if f==self.tr else '提拉中'),JADE
        if i<self.start:return '准备接近',BLUE
        if self.run[i]:return '连续判定',GOLD
        return '等待触发',BLUE
    def image(self,k,cut):
        i=min(self.n-1,max(0,k))
        if self.last is not None and self.last[:2]==(i,cut):return self.last[-1]
        img=Image.new('RGB',(CW,CH),CARD)
        pixels=self.view.frame(i,markers=not cut,cutaway=cut)
        photo=Image.fromarray(cv2.cvtColor(pixels,cv2.COLOR_BGR2RGB))
        if cut:self.cutpanel(img,photo,i)
        else:self.panel(img,photo,i)
        self.last=(i,cut,img)
        return img
    def panel(self,img,photo,i):
        width=404;u=(CW-width)//2
        img.paste(photo.crop((u,0,u+width,CH)),(0,0))
        d=ImageDraw.Draw(img)
        x=width+16;r=CW-16
        d.rectangle((width,0,CW,53),fill=DARK)
        text(d,x,26,self.s,29,INK,True)
        text(d,r,26,f'{self.height:.1f} cm',20,SUB,False,'rm')
        msg,col=self.state(i)
        text(d,x,85,msg,25,col,True)
        text(d,r,85,f'{i+1} 帧',16,SUB,False,'rm')
        d.line((x,114,r,114),LINE,1)
        for j in [0,1]:
            y=139+88*j
            text(d,x,y,'右侧' if not j else '左侧',18,INK,True)
            text(d,r,y,self.block(i,j),17,JADE if self.vis[i,j] else WARN,False,'rm')
            text(d,x,y+37,number(self.lead[i,j]),25,JADE if self.inband[i,j] else INK,True)
            text(d,r,y+38,'mm',17,SUB,False,'rm')
            d.line((x,y+61,r,y+61),LINE,1)
        triggered=self.tr and i+1>=self.tr
        run=int(self.run[self.tr-1 if triggered else i])
        text(d,x,316,'触发时连续' if triggered else '连续达标',17,SUB)
        text(d,r,316,f'{run} 帧',21,JADE if run>=3 else INK,True,'rm')
        for j in range(3):
            d.rounded_rectangle((x+60*j,338,x+60*j+53,346),3,fill=JADE if run>j else LINE)
        if i==self.n-1:
            note=self.reason()
        elif triggered:
            note=f'第 {self.tr} 帧触发'
        else:note='两侧均低于手底' if self.lower[i].all() else '高度条件未满足'
        text(d,x,383,note,18,col if i==self.n-1 else INK,False,'lm',r-x)
        if self.view.q is None:badge(d,8,22,'仅显示夹点',GOLD,15)
    def cutpanel(self,img,photo,i):
        hh=300;v=(CH-hh)//2
        img.paste(photo.crop((0,v,CW,v+hh)))
        d=ImageDraw.Draw(img)
        # Mark world-truth points even when hidden from the camera. Visibility
        # below uses both stereo eyes on the original, fully clothed scene.
        for xyz,low in ((self.low[i],True),(self.tips,False)):
            for u,y in self.view.project(xyz):
                if 0<=u<CW and 0<=y-v<hh:point(d,int(u),int(y-v),low)
        badge(d,10,25,f'{self.s}   {self.height:.1f} cm',INK,18)
        badge(d,CW-103,25,f'{i+1:03d} 帧',INK,17)
        msg,col=self.state(i)
        badge(d,10,hh-25,msg,col,17)
        d.line((0,hh,CW,hh),LINE,1)
        for j in [0,1]:
            x=16+239*j
            num=number(self.lead[i,j])
            text(d,x,hh+27,'右侧' if j==0 else '左侧',19,SUB,True)
            text(d,x+64,hh+26,num,26,JADE if self.inband[i,j] else INK,True)
            text(d,x+186,hh+27,'mm',16,SUB,False,'rm')
            text(d,x,hh+66,self.block(i,j),18,JADE if self.vis[i,j] else WARN)
            text(d,x+191,hh+65,('低 ' if self.lower[i,j] else '高 ' if self.dz[i,j]>0 else '齐平')+
                 (f'{abs(self.dz[i,j]):.1f}' if self.dz[i,j]!=0 else ''),17,SUB if self.lower[i,j] else WARN,False,'rm')
            d.line((x+212,hh+14,x+212,hh+83),LINE,1)
        run=int(self.run[i])
        text(d,538,hh+26,'连续达标',18,SUB,True,'mm')
        text(d,538,hh+64,f'{run} 帧',24,JADE if run>=3 else INK,True,'mm')
        d.rectangle((0,hh+94,CW,CH),fill=DARK)
        if self.tr and i+1>=self.tr:
            footer=f'第 {self.tr} 帧触发提拉' if self.eye_ok else '试提后双目复核未通过'
            c=JADE if self.eye_ok else WARN
        elif not self.tr and i>self.event:
            footer=self.reason();c=WARN
        elif self.run[i]:
            footer=f'还需连续达标 {3-int(self.run[i])} 帧才提拉';c=GOLD
        elif not self.inband[i].all():
            footer='两侧超前量尚未同时进入范围';c=SUB
        elif not self.lower[i].all():
            footer='袖窿最低点尚未同时低于手底';c=SUB
        else:footer='双目未同时看到两个最低点';c=WARN
        text(d,16,hh+111,footer,17,c)
        for j in range(3):
            x=CW-123+j*37;d.rounded_rectangle((x,hh+107,x+30,hh+114),3,fill=JADE if run>j else LINE)

def head(img,k,title,subtitle,right,tag):
    d=ImageDraw.Draw(img)
    text(d,M,42,f'0{k}',36,JADE,True)
    d.line((90,24,90,60),LINE,2)
    text(d,112,41,title,36,INK,True)
    text(d,M,89,subtitle,21,SUB)
    text(d,W-M,40,right,24,INK,True,'rm')
    text(d,W-M,87,tag,19,BLUE,False,'rm')

def compose(trials,j,cut,total):
    img=Image.new('RGB',(W,H),BG);d=ImageDraw.Draw(img)
    if cut:
        phase='判定时刻' if j==0 else f'判定前 {abs(j)} 帧' if j<0 else f'判定后 {j} 帧'
        head(img,2,'双手与袖窿的相对位置','隐藏前后片与翻领。标记取仿真真值，双目可见性按完整衣物和机械臂复核。',phase,'各组对齐至触发帧，未触发组对齐至最接近帧')
    else:
        head(img,1,'六种体型的双臂穿衣试验','双侧袖窿最低点须同时满足双目可见、低于手底、超前 10 至 20 mm，连续 3 帧才触发。',f'第 {j+1:03d} 帧    /    {total} 帧',f'仿真时间 {j/90:.3f} s     ·     90 Hz 采样     ·     慢放')
    for k,c in enumerate(trials):
        idx=c.event+j if cut else j
        img.paste(c.image(idx,cut),place(k))
    if cut:
        point(d,42,1038,False);text(d,63,1038,'手部最低点',19,INK)
        point(d,224,1038,True);text(d,247,1038,'袖窿最低点',19,INK)
        d.line((394,1038,429,1038),JADE,5)
        text(d,444,1038,'袖窿缝线',19,INK)
        text(d,622,1038,'正值表示袖窿超前。高低差单位为 mm，左右按模特自身区分。',19,SUB)
        text(d,W-28,1038,'逐帧回放   ·   画面止于实录末帧',18,BLUE,False,'rm')
    else:
        d.polygon([(42,1028),(52,1038),(42,1048),(32,1038)],fill=GOLD)
        text(d,66,1038,'前襟夹点',19,INK)
        text(d,224,1038,'各侧数值为袖窿最低点相对手底的超前量，负值代表落后。',19,SUB)
        text(d,1044,1038,'停止后保留末帧',19,SUB)
        n=sum(0<c.tr<=j+1 for c in trials)
        ok=sum(c.success and c.n<=j+1 for c in trials)
        text(d,W-M,1038,f'已触发  {n} / 6       穿衣达标  {ok} / 6',22,JADE,True,'rm')
    return img

def summary(trials):
    img=Image.new('RGB',(W,H),BG);d=ImageDraw.Draw(img)
    head(img,3,'提拉判定与穿衣结果','按仿真记录逐帧核对。双侧均需超前 10 至 20 mm、低于手底，且两台相机都看得见。','六种体型    /    六次试验','静止模特   ·   半握拳   ·   前方双目')
    counts=[sum(c.tr>0 for c in trials),sum(c.eye_ok for c in trials),sum(c.tr>0 and c.entry>0 for c in trials),sum(c.success for c in trials)]
    for j,(name,n) in enumerate(zip(['触发提拉','通过双目复核','双手进入袖窿','穿衣达标'],counts)):
        x=28+469*j
        d.rounded_rectangle((x,134,x+454,239),10,fill=CARD)
        text(d,x+23,185,name,23,SUB,True)
        text(d,x+422,185,f'{n} / 6',37,JADE if n else INK,True,'rm')
    cols=[62,266,431,616,808,1000,1185,1387]
    for x,t in zip(cols,['模特','取值帧','右侧超前量','左侧超前量','双目可见','连续最长','触发帧','试验结果']):
        text(d,x,296,t,21,SUB,True)
    for k,c in enumerate(trials):
        y=364+83*k
        d.rectangle((28,y-40,W-28,y+40),fill=CARD if not k%2 else DARK)
        i=c.event
        text(d,cols[0],y,c.s,26,INK,True)
        text(d,cols[0]+44,y,f'{c.height:.1f} cm',21,SUB)
        text(d,cols[1],y,str(i+1),23,INK,True)
        for j in [0,1]:
            text(d,cols[2+j],y,number(c.lead[i,j])+' mm',22,JADE if c.inband[i,j] else INK,True)
        mask=c.vis[i];note='两侧' if mask.all() else '仅右侧' if mask[0] else '仅左侧' if mask[1] else '均不可见'
        text(d,cols[4],y,note,22,JADE if mask.all() else WARN,True)
        text(d,cols[5],y,f'{c.best} 帧',22,JADE if c.best>=3 else INK,True)
        text(d,cols[6],y,str(c.tr) if c.tr else '未触发',22,JADE if c.eye_ok else SUB,True)
        note=c.reason()
        if not c.tr and c.best==2 and c.event+1<c.n and c.run[c.event]==2:
            note=f'第 {c.event+2} 帧'+note
        text(d,cols[7],y,note,22,JADE if c.success else WARN,True)
    d.line((28,851,W-28,851),LINE,2)
    text(d,45,894,'取值帧',22,BLUE,True)
    text(d,195,894,'取触发帧，未触发时取记录中最接近目标的帧。连续最长只统计判定开始至触发或停止。',21,SUB)
    text(d,45,955,'穿衣达标',22,BLUE,True)
    text(d,195,955,'触发窗口通过双目复核，末 20 帧双臂贯通袖筒、双肩保持覆盖。结束时夹具仍夹住前襟。',21,SUB)
    text(d,45,1016,'试验范围',22,BLUE,True)
    text(d,195,1016,'逐体型调参，手底已知，双目采用理想对应点。夹具和衣物仍有局部交面，尚未验证实机。',21,SUB)
    return img

def pictures(trials,out,preview):
    n=max(c.n for c in trials)
    def save(im,name):
        im.save(out/(name+'.png'),compress_level=3)
    if preview:
        save(compose(trials,min(max(0,c.event-1) for c in trials),False,n),'Full')
        save(compose(trials,n-1,False,n),'End')
    else:
        # Retain every source sample, including the complete trigger interval.
        duration=max(n,248)
        for i in range(n):
            im=compose(trials,i,False,n)
            k=(i+1)*duration//n-i*duration//n
            yield im,k+(49 if i==0 else 0)+(38 if i==n-1 else 0)
            if i%60==0:print('full',i+1,'of',n,flush=True)
    for c in trials:c.detail()
    pre=min(33,min(c.event for c in trials))
    after=min(25,max(c.n-1-c.event for c in trials))
    steps=pre+after+1
    for j in ([0] if preview else range(-pre,after+1)):
        im=compose(trials,j,True,n)
        if j==0:save(im,'Cover')
        h=j+pre
        if not preview:
            k=(h+1)*218//steps-h*218//steps
            yield im,k+(5 if abs(j)<=3 else 0)+(42 if j==0 else 0)+(18 if j==after else 0)
    im=summary(trials)
    save(im,'Summary')
    if not preview:yield im,167

def main(source=D,preview=False):
    t=time.monotonic()
    out=source/'preview' if preview else source
    out.mkdir(exist_ok=True,parents=True)
    cases=[Trial(s,source) for s in 'ABCDEF']
    print('Loaded',[(c.s,c.n,c.event+1,c.tr,c.reason()) for c in cases],flush=True)
    ffproc=None;n=0
    path=out/'Compare.mp4';temp=out/'Compare.part.mp4'
    try:
        if not preview:
            cmd=[ff.get_ffmpeg_exe(),'-hide_banner','-loglevel','error','-y','-f','rawvideo','-pix_fmt','rgb24','-s','1920x1080','-r','30','-i','-','-an','-c:v','libx264','-threads','3','-preset','veryfast','-crf','16','-pix_fmt','yuv420p','-movflags','+faststart',str(temp)]
            ffproc=subprocess.Popen(cmd,stdin=subprocess.PIPE)
        for im,k in pictures(cases,out,preview):
            data=im.tobytes()
            for _ in range(k):ffproc.stdin.write(data)
            n+=k
    finally:
        for c in cases:c.view.close()
        if ffproc:
            ffproc.stdin.close()
            if ffproc.wait():raise RuntimeError('ffmpeg failed')
    if not preview:
        count,seconds=ff.count_frames_and_secs(str(temp))
        assert n==count and abs(seconds-n/30)<.1
        temp.replace(path)
        print(path,n,seconds,flush=True)
    print('Elapsed',round(time.monotonic()-t,1),'seconds',flush=True)
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--preview',action='store_true')
    p.add_argument('--source',type=Path,default=D)
    a=p.parse_args()
    main(a.source,a.preview)
