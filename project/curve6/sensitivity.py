"""Additional image-only perturbation check, no access to any simulator truth.
Hold matched pairs, segmentation and hand estimate fixed. Jitter each already-
matched bead centre per eye, retriangulate, run the frozen causal estimator.
These are gate counts, NOT additional physical dressing trials.
"""
import controller as cc
import numpy as np, json, csv
from pathlib import Path
from concurrent.futures import ProcessPoolExecutor
D=cc.D

def prepare():
    source=cc.SRC/'photos'
    offsets=json.loads((cc.SRC/'hand_offsets.json').read_text())
    for c in 'ABCDEF':
        d=source/c
        frames=sorted(int(p.stem.split('_')[0]) for p in d.glob('*_L.png'))
        with cc.ThreadPoolExecutor(4) as pl:found=dict(zip(frames,pl.map(cc.pix.detect,[(d,f) for f in frames])))
        hand=cc.pix.hands([found[f] for f in frames[:12]],np.array(offsets[c]))
        yield (c,hand,{i:[[(k,p,area,cost) for k,p,area,cost in s if k<8] for s in found[i]] for i in frames[12:]})

def experiment(job):
    c,hand,found=job
    keys=[(f,s,k,p,area,cost) for f,pair in found.items() for s,side in enumerate(pair) for k,p,area,cost in side]
    q=np.stack([cc.pix.project(r[3]) for r in keys])
    rng=np.random.default_rng(314159+ord(c))
    result=[]
    for rep in range(50):
        noise=rng.normal(size=q.shape)
        for sigma in ((0.,.10,.25) if rep==0 else (.10,.25)):
            pos=cc.imagecal.reconstruct(q+noise*sigma)@cc.pix.R+cc.pix.O
            measurements={f:[[],[]] for f in found}
            for (f,s,k,p,area,cost),z in zip(keys,pos):
                measurements[f][s].append((k,z,area,cost))
            case=cc.sequence(c,hand,measurements)
            result.append((c,rep,sigma,case['trigger']))
    print(c,'done',flush=True)
    return result

if __name__=='__main__':
    jobs=list(prepare())
    with ProcessPoolExecutor(max_workers=3) as p:res=list(p.map(experiment,jobs))
    with (D/'sensitivity.csv').open('w',encoding='utf-8-sig',newline='') as fid:
        w=csv.writer(fid);w.writerow(['体型','试验序号','单眼中心噪声标准差_px','首次触发帧_0为未触发'])
        for rows in res:w.writerows(rows)
    gates=json.loads((D/'gates.json').read_text())
    counts={}
    for rows in res:
        c=rows[0][0]
        assert rows[0][3]==gates[c]
        counts[c]={}
        for sigma in [.1,.25]:
            a=[x[-1] for x in rows if x[2]==sigma]
            counts[c][str(sigma)]={'triggered':sum(t>0 for t in a),'same_frame':a.count(gates[c]),'n':len(a)}
    (D/'sensitivity.json').write_text(json.dumps(counts,indent=1))
    print(counts)
