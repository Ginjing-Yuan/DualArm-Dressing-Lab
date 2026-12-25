"""Kinematic frames in metres, angles in radians. URDF fixed-axis roll, pitch, yaw."""
from pathlib import Path
import math
import sys
import xml.etree.ElementTree as ET
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
ARM = ROOT/'vendor/agx/nero'
HAND = ROOT/'vendor/roh/ap002'
sys.path.insert(0, str(HAND/'scripts'))
from FingerMathURDF import HAND_FingerPosToAngle

def unit(v):
    return v / np.linalg.norm(v)

def frame(p=(0,0,0), R=None):
    m = np.eye(4)
    if R is not None:
        m[:3,:3] = R
    m[:3,3] = p
    return m

def rotation(axis, angle):
    x,y,z = unit(np.asarray(axis))
    k = np.array([[0,-z,y],[z,0,-x],[-y,x,0]])
    return frame(R=np.eye(3) + math.sin(angle)*k + (1-math.cos(angle))*(k@k))

def align(axis):
    z = unit(np.array(axis))
    ref = [1,0,0] if abs(z[0]) < 0.9 else [0,1,0]
    y = unit(np.cross(z,ref))
    return frame(R=np.column_stack([np.cross(y,z),y,z]))

def view(eye, target):
    z = unit(np.subtract(target,eye))
    x = unit(np.cross([0,0,1],z))
    return frame(eye,np.column_stack([x,np.cross(z,x),z]))

def vec(node,key):
    return np.fromstring(node.get(key),sep=' ')

def joints(path):
    for j in ET.parse(path).findall('joint'):
        o = j.find('origin')
        T = frame(vec(o,'xyz'))
        for a,theta in reversed(list(zip(np.eye(3),vec(o,'rpy')))):
            T = T @ rotation(a,theta)
        lim = j.find('limit')
        limits = [float(lim.get(k)) for k in ('lower','upper')] if lim is not None else [-math.pi,math.pi]
        axis = vec(j.find('axis'),'xyz') if j.find('axis') is not None else [0,0,1]
        yield (j.get('name'),j.find('parent').get('link'),j.find('child').get('link'),
               T,axis,j.get('type'),limits)

NERO = list(joints(ARM/'urdf/nero_description.urdf'))[1:]
FLANGE = next(joints(ARM/'urdf/nero_with_flange_description.xacro'))[3]
AP = list(joints(HAND/'urdf/rohand_right.urdf'))
# Base Z points into the room (-world Y), connector end (-local X) down.
SIDE = frame(R=[[0,-1,0],[0,0,-1],[1,0,0]])
# Hand extends towards its -X, wrist mounting plane normal is flange +Z.
WRIST = rotation([0,1,0],math.pi/2)

def fk(angles):
    T = SIDE.copy()
    chain = {}
    for (_,_,name,origin,axis,_,_),q in zip(NERO,angles,strict=True):
        T = T @ origin @ rotation(axis,q)
        chain[name]=T
    chain['flange']=T @ FLANGE
    return chain

def finger_table():
    """Factory ROS mapping order. Sample at 1 percent increments."""
    tables = []
    for i,code in enumerate(['th','if','mf','rf','lf']):
        labels = (['proximal','slider','connecting','distal'] if not i else
                  ['slider','slider_abpart','proximal','distal','connecting'])
        names = [code+'_'+k+'_link' for k in labels]
        maximum = next(row[-1][1] for row in AP if row[0]==code+'_slider_link')
        rows=[]
        for n in range(101):
            pos = maximum*n/100
            values=HAND_FingerPosToAngle(i,pos)
            values.insert(0 if i else 1,pos)
            rows.append(values)
        tables.append([names,rows])
    return tables
