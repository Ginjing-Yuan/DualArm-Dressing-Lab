"""Extra slide on the separate simulated pixel perturbation checks."""
from film6 import text,head,read,W,H,M,BG,CARD,INK,SUB,JADE,GOLD,BLUE,LINE,WARN
from PIL import Image,ImageDraw
from pathlib import Path
def sensitivity():
    dct=read(Path(__file__).parent/'sensitivity.json')
    im=Image.new('RGB',(W,H),BG);d=ImageDraw.Draw(im)
    head(im,7,'色标位置有轻微误差时，还会触发提拉吗？','手底和色标配对固定。给左右眼各色标中心分别加入高斯扰动，再做三角测量和连续三帧判定。','附加测试    /    每档每组 50 次','仅统计触发次数，未重复运行穿衣仿真')
    for i,(level,col) in enumerate([('0.1',BLUE),('0.25',GOLD)]):
        x=M+i*939
        d.rectangle((x,135,x+924,836),fill=CARD)
        text(d,x+26,184,'单眼像素误差标准差',24,SUB)
        text(d,x+895,184,f'{float(level):.2f} px',30,col,True,'rm')
        total=0
        for j,c in enumerate('ABCDEF'):
            n=dct[c][level]['triggered']
            y=281+78*j
            text(d,x+30,y,c,25,GOLD if c in 'BC' else INK,True)
            d.rectangle((x+101,y-10,x+698,y+10),fill=LINE)
            d.rectangle((x+101,y-10,x+101+n*597/50,y+10),fill=col)
            text(d,x+892,y,f'{n} / 50',24,INK,True,'rm')
            total+=n
        d.line((x+25,731,x+897,731),LINE,2)
        text(d,x+26,778,'六组触发比例',24,SUB)
        text(d,x+893,778,f'{total} / 300      {total/300:.1%}',30,col,True,'rm')
    text(d,M,903,'C 组最敏感',26,WARN,True)
    text(d,M+220,904,'无额外扰动时，第 97 帧右侧超前量为 9.12 mm，距离允许下限只有 1.12 mm。',25,INK)
    text(d,M,987,'适用范围',26,BLUE,True)
    text(d,M+220,988,'这项测试只改变已配对色标的像素位置。实际相机的误差分布、漏检与错误配对还需要实拍验证。',23,SUB)
    return im
