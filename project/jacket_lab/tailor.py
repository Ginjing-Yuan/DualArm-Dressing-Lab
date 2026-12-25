"""Stand-up mannequin block, unfastened turn-down collar jacket. Geometry in mm, exports SI."""
from pathlib import Path
import numpy as np,math,json
from math import pi,cos,sin,sqrt
D=Path(__file__).resolve().parent
ROOT=D.parent
H=16;N=18;K=9;M=36
def s(t):
    t=max(0.,min(1.,t))
    return t*t*(3-2*t)
def profile(t,*pairs):
    return float(np.interp(t,*zip(*pairs)))
def pattern():
    v=[];f=[];uv=[];region=[];tags={};edges={};groups={}
    spine={};midcollar={}
    def pt(x,y,z):
        v.append((x,y,z));return len(v)-1
    def save(name,x): tags[name]=np.array(x,dtype=int)
    def grid(A,name,U,W):
        A=np.array(A);save(name,A)
        for i in range(len(A)-1):
            for j in range(A.shape[1]-1):
                f.append([A[i,j],A[i,j+1],A[i+1,j+1],A[i+1,j]])
                region.append(name)
                uv.append([(U[j],W[i]),(U[j+1],W[i]),(U[j+1],W[i+1]),(U[j],W[i+1])])
    for sign,side in [(-1,'R'),(1,'L')]:
        shoulder={};side_seam={}
        for front in [False,True]:
            dy=-1 if front else 1
            A=[]
            for j in range(M+1):
                row=[]
                for i in range(N+1):
                    u=i/N
                    if j==0 and i>=K and front: idx=shoulder[i]
                    elif j>=H and i==N and front:idx=side_seam[j]
                    elif not front and i==0 and sign==1:idx=spine[j]
                    else:
                        t=min(j/H,1)
                        # Full neckline and a 13 cm shoulder seam, continuous out to the sleeve cap.
                        q=min(i/K,1)
                        a0=.165 if front else 0.
                        a=a0+(pi/2-a0)*q
                        w=max(0,(i-K)/(N-K))
                        xt=85*sin(a)+132*w
                        yt=-608+dy*(124 if front else 93)*cos(a)+13*w
                        zt=1575-(81 if front else 14)*cos(a)**1.55-36*w**1.55
                        if j<=H:
                            side_z=1539-156*(1-cos(pi*t))
                            side_y=-595+dy*94*sin(pi*t)-3*t
                            side_x=217-49*s(t)-10*sin(pi*t)+8*s((t-.65)/.35)
                            # Intermediate chest section; ease over the wearer without extending the shoulder cut.
                            b=(.10 if front else 0.)+(pi/2-(.10 if front else 0.))*u
                            ym=(-803 if front else -439)+(side_y-(-803 if front else -439))*(1-cos(pi*u/2))**1.26
                            xp=side_x*sin(b)
                            grow=s(t*2.04)
                            x=xt*(1-grow)+xp*grow+(side_x-217)*u**4*(1-grow)
                            y=yt*(1-grow)+ym*grow+(side_y+595)*u**3*(1-grow)
                            if front:y-=35*sin(pi*min(t*2,1))*(1-u**3)
                            else:y+=30*sin(pi*min(t*2,1))*(1-u**3)
                            z=(zt*(1-t)+1227*t)*(1-u**3)+side_z*u**3
                            if not front:
                                z+=33*sin(pi*min(1,2.1*t))*(1-u**6)*s((u-.12)/.41)
                                y+=11*sin(pi*min(1,2.1*t))*(1-u**4)*s((u-.12)/.4)
                        else:
                            t=(j-H)/(M-H)
                            side_x=profile(t,(0,176),(.1,188),(.25,193),(.52,202),(.77,218),(.88,221),(1,214))
                            side_y=-598-11*s(t*2)
                            ctr=((-803+15*s(t*2)) if front else (-439+5*s(t*2)))
                            b0=(.10+.036*s(t)) if front else 0.
                            b=b0+(pi/2-b0)*u
                            x=side_x*sin(b)
                            y=ctr+(side_y-ctr)*(1-cos(pi*u/2))**1.26
                            z=1227-350*t
                        # Subtle fabric ease along the body, leaving the seams and zipper tape flush.
                        x-=10*sin(pi*u**9)*s((j-10)/5)*(1-s((j-16)/5))
                        amp=sin(pi*u)*s(j/12)
                        y+=dy*amp*(3*sin(14*u+j*.28)+2.3*cos(31*u-j*.15+sign)+1.7*sin(.86*j+u*5))
                        if j>H:
                            z+=sin(pi*u)*2.5*sin(u*14+sign)*s((j-H)/10)
                        idx=pt(sign*x,y,z)
                        if not front:
                            if i==0:spine[j]=idx
                            if j==0 and i>=K:shoulder[i]=idx
                            if i==N and j>=H:side_seam[j]=idx
                    row.append(idx)
                A.append(row)
            A=np.array(A)
            grid(A,side+('_front' if front else '_back'),np.linspace(0,1,N+1),np.linspace(0,1,M+1))
            if front:F=A
            else:B=A
        save(side+'_shoulder',F[0,K:]); save(side+'_placket',F[:,0])
        save(side+'_grasp',F[0:2,0:2].flatten())
        save(side+'_side',F[H:,-1])
        # Sewn set-in sleeve. Its first 32 points are shared by the bodice.
        ring=np.r_[F[:H+1,-1],B[H-1:0:-1,-1]]
        save(side+'_armscye',ring)
        arm=[[*ring,ring[0]]]
        # crown, underarm, centre X, transverse radii, Y centre
        sections=[
            (1533,1210,221,28,93,-588),(1520,1197,235,42,91,-583),
            (1500,1185,240,48,89,-578),(1475,1171,248,54,87,-574),
            (1444,1158,256,59,85,-570),(1408,1145,263,63,83,-566),
            (1370,1131,270,66,81,-561),(1330,1118,278,68,78,-557),
            (1290,1104,284,69,75,-555),(1250,1090,289,68,73,-552),
            (1210,1077,292,66,70,-551),(1170,1061,294,64,68,-550),
            (1130,1047,296,62,66,-548),(1100,1032,296,59,63,-546),
            (1072,1017,298,56,60,-545),(1044,1002,299,55,58,-543),
            (1017,986,301,54,57,-541),(992,973,302,52,56,-540),
            (979,963,302,48,54,-539),(969,953,302,45,52,-539),
            (956,940,302,45,52,-539),(942,926,302,45,52,-539),(929,913,302,45,52,-539)]
        for j,(top,bt,cx,rx,ry,cy) in enumerate(sections,1):
            row=[]
            for i in range(2*H):
                a=pi*i/H
                ease=(sin(j*1.16+3*a+sign)*1.85+cos(5*a-j*.3)*1.5+1.55*sin(2*a+.74*j))*s(j/5)*(1-s((j-17)/3))
                x=cx+(rx+ease)*cos(a)
                y=cy-(ry+ease)*sin(a)+sign*8*s(j/7)+12*(1-s(j/7))*s(j/2)*(1 if sign==1 else 0)
                z=(top+bt)/2+(top-bt)/2*cos(a)-3.5*sin(a)+ease
                row.append(pt(sign*x,y,z))
            arm.append(row+[row[0]])
        grid(arm,side+'_sleeve',np.linspace(0,1,2*H+1),np.linspace(0,1,len(arm)))
        save(side+'_cuff',arm[-1][:-1])
        # Collar stand, folded edge and leaf. Transition into a lowered front point.
        neck=np.r_[B[0,:K+1],F[0,K-1::-1]]
        save(side+'_neck',neck)
        collar=[neck.tolist()]
        for j in range(1,10):
            row=[]
            for i,idx in enumerate(neck):
                if i==0 and sign==1:
                    row.append(midcollar[j]);continue
                x,y,z=v[idx];x=abs(x)
                q=i/(K*2)
                a=pi*q-.165*max(0,q*2-1)
                if j<=3:
                    length=[0,1,3,9][j];dz=[0,14,25,29][j]
                    X=x+length*sin(a)+4*(j/3)*q**5
                    Y=y+length*cos(a)
                    Z=z+dz
                else:
                    r=(j-3)/6
                    # Form the two pointed leaves of a spread collar.
                    ex=profile(q,(0,0),(.25,102),(.5,151),(.71,143),(.84,126),(.925,99),(1,62))
                    ey=profile(q,(0,-465),(.25,-491),(.5,-603),(.71,-720),(.84,-767),(.925,-791),(1,-814))
                    ez=profile(q,(0,1517),(.25,1539),(.39,1565),(.5,1560),(.71,1532),(.84,1501),(.925,1464),(1,1420))
                    X=(x+9*sin(a)+4*q**5)*(1-r)+ex*r+sin(a)*6*sin(pi*r)
                    Y=(y+9*cos(a))*(1-r)+ey*r+cos(a)*15*sin(pi*r)
                    Z=(z+29)*(1-r)+ez*r+9*sin(pi*r)+22*r*(1-s(q/.5))
                row.append(pt(sign*X,Y,Z))
                if i==0:midcollar[j]=row[-1]
            collar.append(row)
        grid(collar,side+'_collar',np.linspace(0,1,len(neck)),np.linspace(0,1,len(collar)))
        save(side+'_collar_tip',[collar[-1][-1]])
    # Orient all faces with a consistent winding by walking the half edges.
    from collections import defaultdict
    adjacency=defaultdict(list)
    for i,face in enumerate(f):
        for a,b in zip(face,face[1:]+face[:1]):adjacency[tuple(sorted((a,b)))].append((i,a<b))
    assert max(len(t) for t in adjacency.values())==2
    q=[0];rev={0:True}
    for i in q:
        face=f[i]
        for a,b in zip(face,face[1:]+face[:1]):
            for j,flag in adjacency[tuple(sorted((a,b)))]:
                if i==j:continue
                r=rev[i]^((a<b)==flag)
                if j not in rev:rev[j]=r;q.append(j)
                else:assert rev[j]==r
    assert len(q)==len(f)
    for i in range(len(f)):
        if rev[i]:f[i].reverse();uv[i].reverse()
    return np.array(v)*.001,np.array(f),np.array(uv),np.array(region),tags
if __name__=='__main__':
    v,f,uv,regions,tags=pattern()
    print(v.shape,f.shape)
    for name,a in tags.items():
        if a.ndim==1:print(name,len(a),np.linalg.norm(np.diff(v[a],axis=0),axis=1).sum().round(3))
