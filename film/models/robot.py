"""robot.py: a picture of the robot on a seamless sweep.  blender -b --factory-startup -P robot.py -- [size=900] [spp=96] [v=gold|steel] [pose=down|open|rest] [yaw=.6]
Needs what fine.py, wear.py and decal.swift make"""
import os,sys; sys.path.insert(0,os.path.dirname(os.path.abspath(__file__))); from paths import WORK,args
from rob import *
K=dict(q.split('=') for q in args() if '=' in q); w=int(K.get('size',900)); s=reset(w,w*5//4,int(K.get('spp',96)),6); v=K.get('v','gold')
R=robot(1 if v=='steel' else 0); A=Act(dict(fps=30,yaw=float(K.get('yaw',.6)),poses=[['0',K.get('pose','down')]],look=[[0,-.3,-.03]],t0=3.,sway=.4)); animate(R,A,10,10); s.frame_set(10)
de=M('sweep',(.075,.075,.077),.6); lathe('sweep',[(.0001,0)]+[(r,0) for r in(1.,3.,5.)]+[(6+2*math.sin(t),2-2*math.cos(t)) for t in np.linspace(0,pi/2,24)]+[(8,9)],[de],160,angle=60)
area((-2.6,-3.,3.2),(0,0,1.1),2.4,330,(1,.975,.94)); area((2.8,-1.2,1.8),(0,0,1.1),1.2,110,(.80,.90,1)); area((.9,2.8,2.6),(0,0,1.2),1.4,260,(1,.98,.96)); area((0,-1.,4.),(0,0,1),2.,120)
cam((.35,-6.2,1.35),(0,0,.93),100); render(WORK+'robot/robot_%s.png'%v,w,w*5//4,int(K.get('spp',96)))
