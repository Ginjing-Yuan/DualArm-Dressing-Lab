"""Offline metrology only. No scoring data are inputs to controller.py or motion.py."""
import json,hashlib,csv,re
import numpy as np
from controller import D,SRC
from pixels import project
OLD=D.parent/'predict6'
def read(p):return json.loads(p.read_text(encoding='utf-8-sig'))
def writecsv(name,rows):
    with (D/name).open('w',encoding='utf-8-sig',newline='') as f:
        w=csv.DictWriter(f,fieldnames=rows[0].keys());w.writeheader()
        for row in rows:w.writerow({k:round(float(v),5) if isinstance(v,(np.float64,np.float32,float)) else v for k,v in row.items()})
def stats(rows):
    err=np.array([r['袖窿误差_mm'] for r in rows if r['袖窿误差_mm'] is not None])
    lead=np.abs([r['超前量偏差_mm'] for r in rows if r['超前量偏差_mm'] is not None])
    return dict(n=len(rows),found=len(err),direct=sum(r['数据来源']=='双目' for r in rows),
                predictions=sum(r['数据来源']=='外推' for r in rows),under10=int(sum(err<=10)),
                mean=float(err.mean()),median=float(np.median(err)),p95=float(np.percentile(err,95)),peak=float(max(err)),
                lead_mae=float(lead.mean()),lead_peak=float(max(lead)))
def evaluate():
    for file,sig in read(D/'locked.json').items():
        assert hashlib.sha256((D.parent/file).read_bytes()).hexdigest()==sig
    gates=read(D/'gates.json');data=read(D/'detection.json')
    cases=[];hands=[];allrows=[];results=[]
    # These identities are the physical sewing order emitted by the imaging scene.
    mesh_ids=np.array([[18,*range(730,997,19),*range(322,36,-19)],[2299,*range(2975,3242,19),*range(2587,2316,-18)]])
    assert mesh_ids.shape==(2,32)
    for c,obs in data.items():
        gate=gates[c];assert gate==obs['trigger']
        with np.load(OLD/f'pre{c}.npz') as a:
            tips=a['tips'];rings=a['v'][:,mesh_ids]
        xyz=np.load(OLD/f'pre{c}_check.npz')['xyz']
        np.testing.assert_allclose(xyz,rings[np.arange(len(xyz))[:,None],np.arange(2),rings[:,:,:,2].argmin(-1)],atol=1e-6)
        ref=read(OLD/f'{c}_result.json')['trigger']
        moment=read(D/f'{c}_result.json')
        assert moment['trigger']==gate
        hand=np.array(obs['hands']);e=np.linalg.norm(hand-tips,axis=1)*1000
        hands.extend(e);rows=[];frames=[]
        for z in obs['frames']:
            f=z['frame']
            if f<78:continue
            live=not gate or f<=gate
            i=f-1
            err=[]
            for s in range(2):
                p=z['rims'][s];truth=xyz[i,s]
                delta=(p-truth)*1000 if p is not None else None
                mm=float(np.linalg.norm(delta)) if p is not None else None
                err.append(mm)
                gt=(tips[s,1]-truth[1])*1000;lead=z['lead'][s]
                nearest=int(np.linalg.norm(rings[i,s]-p,axis=1).argmin()) if p is not None else None
                lo=int(np.argmin(rings[i,s,:,2]))
                row={'组别':c,'帧':f,'模特侧':'右' if s==0 else '左','关键三帧':int(ref-2<=f<=ref),'连续达标':z['run'],'提拉触发':int(f==gate),
                    '数据来源':['缺测','双目','外推'][z['kind'][s]],'检测标记数':z['counts'][s],'预测融合点数':z['diag'][s].get('predicted_tags',0),'近等高点数':z['diag'][s].get('near',0),'重新看见最低点':int(z['diag'][s].get('recovered',0)),'插值节点':int(z['diag'][s].get('interpolated',0)),'手底误差_mm':e[s],'袖窿误差_mm':mm,
                    '超前量估计_mm':lead,'超前量真值_mm':gt,'超前量偏差_mm':lead-gt if lead is not None else None,
                    '低于手底估计_mm':z['below'][s],'低于手底真值_mm':1000*(tips[s,2]-truth[2]),
                    '最低点序号':lo,'估计最近点序号':nearest,'最近点高于最低点_mm':1000*(rings[i,s,nearest,2]-truth[2]) if nearest is not None else None}
                for name,pt in [('手底估计',hand[s]),('手底真值',tips[s]),('袖窿估计',p),('袖窿真值',truth)]:
                    for j,axis in enumerate('XYZ'):row[name+axis+'_mm']=pt[j]*1000 if pt is not None else None
                if live:rows.append(row)
            frames.append(dict(frame=f,curves=[[project(p) for p in line] for line in z['curves']],hands=[project(p) for p in hand],rims=[project(p) for p in z['rims']],kind=z['kind'],lead=z['lead'],err=err,run=z['run']))
        allrows+=rows
        critical=[r for r in rows if r['关键三帧']]
        assert len(critical)==6
        key=stats(critical);whole=stats(rows)
        results.append({'组别':c,'右手底误差_mm':e[0],'左手底误差_mm':e[1],'平均手底误差_mm':e.mean(),
           '关键起帧':ref-2,'关键末帧':ref,'关键有效侧次':key['found'],'关键袖窿均误差_mm':key['mean'],'关键袖窿最大误差_mm':key['peak'],
           '关键超前量平均绝对误差_mm':key['lead_mae'],'判定总侧次':whole['n'],'双目侧次':whole['direct'],'外推侧次':whole['predictions'],
           '缺测侧次':whole['n']-whole['found'],'判定期有效袖窿均误差_mm':whole['mean'],'最长连续达标帧':max(z['run'] for z in frames if not gate or z['frame']<=gate),
           '提拉帧':gate or None,'双手入袖帧':moment['entry'] or None,'双臂贯通帧':moment['thread'] or None,'穿衣结果':'成功' if moment['success'] else '未触发' if not gate else '未完成'})
        cases.append(dict(code=c,trigger=gate,entry=moment['entry'],thread=moment['thread'],success=moment['success'],hand_mm=e.mean(),rim_mm=key['mean'],frames=frames))
    key=stats([r for r in allrows if r['关键三帧']])
    overview=dict(hand_mean=float(np.mean(hands)),hand_peak=float(max(hands)),key=key,whole=stats(allrows),
         frames=len(allrows)//2,both_found=sum(0 not in f['kind'] for rec in cases for f in rec['frames'] if not rec['trigger'] or f['frame']<=rec['trigger']),
         hits=sum(c['success'] for c in cases),triggers=sum(bool(c['trigger']) for c in cases))
    ident=lambda r:(r['组别'],int(r['帧']),r['模特侧'])
    with (SRC/'frames.csv').open(encoding='utf-8-sig') as fid:
        before={ident(r):r for r in csv.DictReader(fid)}
    comp=[]; paired=[]
    for r in allrows:
        code,fr,side=ident(r)
        old=before[ident(r)]
        now=r['袖窿误差_mm']
        prev=float(old['袖窿误差_mm']) if old['袖窿误差_mm'] else None
        comp.append({'体型':code,'帧':fr,'模特侧':side,'关键帧':r['关键三帧'],'旧三维误差_mm':prev,'新三维误差_mm':now,
          '旧超前量_mm':old['超前量估计_mm'],'新超前量_mm':r['超前量估计_mm'],'真实超前量_mm':r['超前量真值_mm'],
          '旧连续合格':old['连续达标'],'新连续合格':r['连续达标'],'新识别方式':r['数据来源']})
        paired.append((prev,now))
    pair=np.array(paired,dtype=float)
    same=pair[np.isfinite(pair).all(axis=1)]
    overview['paired']=dict(total=len(pair),found=np.isfinite(pair).sum(0).tolist(),under10=(pair<=10).sum(0).tolist(),means=np.nanmean(pair,0).tolist(),both_n=len(same),both_mean=same.mean(0).tolist(),both_median=np.median(same,0).tolist())
    print(json.dumps(overview,indent=2))
    writecsv('comparison.csv',comp)
    writecsv('frames.csv',allrows);writecsv('summary.csv',results)
    notes=['手底取双手平均。袖窿取每组固定 3 帧。36 个点位中有 %d 个误差不超过 10 mm。'%key['under10'],
        '末 20 帧双臂贯通袖筒、双肩持续覆盖。未要求夹具松开或双手完全露出。',
        '仅评估静止半握拳与配套外套。手底由手标和其他五组的轮廓照片估算。每侧袖窿装有 32 个色标。']
    (D/'video.json').write_text(json.dumps(dict(trials=cases,notes=notes),ensure_ascii=False,allow_nan=False),encoding='utf8')
    (D/'metrics.json').write_text(json.dumps(overview,allow_nan=False,indent=2))
if __name__=='__main__':evaluate()
