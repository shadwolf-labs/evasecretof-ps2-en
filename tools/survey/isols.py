import sys,struct
path=sys.argv[1]; f=open(path,'rb')
raw=path.lower().endswith('.bin')
def sec(n,cnt=1):
    if raw:
        out=b''
        for i in range(cnt):
            f.seek((n+i)*2352); s=f.read(2352)
            out+=s[24:24+2048]
        return out
    f.seek(n*2048); return f.read(2048*cnt)
pvd=sec(16)
print('VOL',pvd[40:72].decode('ascii','replace').strip(),'blocks',struct.unpack('<I',pvd[80:84])[0])
root=pvd[156:190]
def walk(lba,size,pre,depth=0):
    d=sec(lba,(size+2047)//2048); i=0
    while i<len(d):
        l=d[i]
        if l==0:
            i=(i//2048+1)*2048; continue
        r=d[i:i+l]; el=struct.unpack('<I',r[2:6])[0]; sz=struct.unpack('<I',r[10:14])[0]; fl=r[25]; nl=r[32]; nm=r[33:33+nl]
        i+=l
        if nm in (b'\0',b'\1'): continue
        name=pre+'/'+nm.decode('ascii','replace')
        if fl&2:
            print('DIR ',name); walk(el,sz,name,depth+1)
        else: print('%10d %8d %s'%(sz,el,name))
walk(struct.unpack('<I',root[2:6])[0],struct.unpack('<I',root[10:14])[0],'')
