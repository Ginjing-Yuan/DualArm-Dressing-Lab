"""Static shape and grading scheme for the 6 by 3 comparison. World units m."""
from pathlib import Path
import sys,json
import numpy as np
D=Path(__file__).resolve().parent
ROOT=D.parent
W=ROOT/'wrist'
sys.path.insert(0,str(W))
import textile as tx
from stereo import OVERHEAD_WRIST_IDS
from route import model
T=tx.pattern()[-1]
REF=dict(np.load(ROOT/'standing_lab/patient.npz'))
CFG=json.loads((W/'TwillC.json').read_text())
# label, standing height, global width, torso width and depth, waist/belly fullness
PEOPLE={'A':('小个偏瘦',1.60,.921,.95,.92,-.020),
        'B':('小个腰腹丰满',1.64,.955,1.035,1.04,.095),
        'C':('中等偏瘦',1.70,.966,.984,.976,-.012),
        'D':('中等宽胯',1.74,1.,1.,1.02,.068),
        'E':('高个宽肩',1.79,1.046,1.026,1.034,.018),
        'F':('原始体型',None,1.,1.,1.,0.)}
# transverse scaling, depth, sleeve length, upper armhole arc circumference
GRADES={'S':(.978,.951,.924,.540),'M':(1.010,1.000,.968,.565),'L':(1.043,1.051,1.012,.590)}
def smooth(u):
    u=np.clip(u,0,1);return u*u*(3.-2*u)
def body(code):
    label,H,a,c,d,belly=PEOPLE[code]
    if H is None:return REF
    def deform(p):
        x,y,z=np.moveaxis(p,-1,0)
        trunk=smooth((.258-abs(x))/.077)*smooth((z-.60)/.24)*(1-smooth((z-1.30)/.19))
        fullness=np.exp(-((z-(.96 if code=='D' else 1.089))/.155)**2)
        width=a+(c-1+belly*fullness)*trunk
        depth=(1.+(d-1+belly*fullness)*trunk)
        height=z*H/np.ptp(REF['v'][:,2])
        return np.stack([x*width,-.61+(y+.61)*depth,height],axis=-1)
    return dict(REF,v=deform(REF['v']),j=deform(REF['j']))
def subject(code):
    b=body(code);joint=b['j']
    return dict(label=PEOPLE[code][0],height_cm=round(float(np.ptp(b['v'][:,2])*100),1),
       shoulder_cm=round(float(np.ptp(joint[:,0,0])*100),1),wrist_cm=round(float(np.ptp(joint[:,2,0])*100),1),
       dz_mm=int(np.rint((b['v'][list(OVERHEAD_WRIST_IDS),2]-REF['v'][list(OVERHEAD_WRIST_IDS),2]).mean()*1000)))
def circ(q):return np.linalg.norm(q-np.roll(q,1,axis=0),axis=1).sum()
def grade(code):
    sx,sy,sl,arc=GRADES[code]
    v=np.load(W/'Twill120.npz')['rest'].copy()
    old=v.copy()
    v[:,0]*=sx
    v[:,1]=-.597+(v[:,1]+.597)*sy
    # Keep the front grip patches and neck intact. Grade sewn armhole and sleeve cap together.
    for s in 'RL':
        ring=T[s+'_armscye']
        q=v[ring].copy()
        centre=np.array([q[:,0].mean(),-.597,1.539])
        scale=arc/circ(q)
        target=centre+(q-centre)*scale
        for part in ('front','back'):
            ids=T[s+'_'+part]
            j,k=np.indices(ids.shape)
            weight=smooth((k-10)/8)*np.where(j<=16,1.,(36-j)/20)
            shift=(target-q)[np.minimum(j,16) if part=='front' else (-np.minimum(j,16))%32]
            # Shared side seams are assigned once below.
            mask=((k<18)|(j<16)|(part=='back'))&~((part=='front')&(j==0)&(k>=9))&~((s=='L')&(part=='back')&(k==0))
            pts=ids[mask]
            v[pts]+=weight[mask][:,None]*shift[mask]
            broad=smooth(k/18)*np.where(j<=16,1.,(36-j)/20)
            v[pts,2]+=(broad-weight)[mask]*shift[:,:,2][mask]
            z0=old[pts,2]
            v[pts,2]+=np.maximum(1.227-z0,0)*(1.-sl)
        sleeve=T[s+'_sleeve'][:,:-1]
        for j,row in enumerate(sleeve[1:],1):
            fall=(1-j/(len(sleeve)-1))
            v[row]+=fall*(target-q)
            v[row,2]+=(1.-sl)*(1.539-old[row,2])*(1.-fall)
        assert np.allclose(v[ring],target)
    return v
def spec(code):
    v=grade(code)
    chest=sum(np.linalg.norm(np.diff(v[T[s+'_'+k][16]],axis=0),axis=1).sum() for s in 'RL' for k in ['front','back'])
    return dict(armhole_cm=round(float(circ(v[T['R_armscye']])*100),2),chest_cm=round(float(chest*100),1),
        length_cm=round(float((v[T['R_back'][0,0],2]-v[T['R_back'][-1,0],2])*100),1),
        cuff_cm=round(float(circ(v[T['R_cuff']])*100),1))
def prepare():
    for k in PEOPLE:np.savez(D/(k+'_body.npz'),**body(k))
    data={'people':{k:subject(k) for k in PEOPLE},'sizes':{k:spec(k) for k in GRADES}}
    (D/'design.json').write_text(json.dumps(data,indent=2,ensure_ascii=False),encoding='utf8')
    print(data)
if __name__=='__main__':prepare()
