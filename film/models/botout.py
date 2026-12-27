import bot,struct,numpy as np
ORD=['pelvis','chest','head','armL','foreL','armR','foreR','thighL','shinL','footL','thighR','shinR','footR']
def write(B,path):
    out=open(path,'wb'); out.write(b'EL11'+struct.pack('<I',len(B))); n=0
    for name in [q for q in ORD if q in B]:
        p,no,t,a,piv,par=B[name]; V=np.concatenate([p-np.array(piv),no,a[:,:3],a[:,3:4],a[:,1:3],np.zeros((len(p),1))],1).astype('<f4')
        for z in(name,par or ''): b=z.encode(); out.write(struct.pack('<I',len(b))+b)
        out.write(struct.pack('<3fII',*piv,len(p),t.size)); out.write(V.tobytes()); out.write(t.astype('<u4').tobytes()); n+=len(t)
    print(path.split('/')[-1],n)
