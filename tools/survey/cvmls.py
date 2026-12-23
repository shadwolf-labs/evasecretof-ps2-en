import sys,struct,collections
path=sys.argv[1]; base=int(sys.argv[2])*2048+0x1800; f=open(path,'rb')
def sec(n,cnt=1): f.seek(base+n*2048); return f.read(2048*cnt)
pvd=sec(16); root=pvd[156:190]; ext=collections.Counter(); exs=collections.Counter(); out=[]
def walk(lba,size,pre):
    d=sec(lba,(size+2047)//2048); i=0
    while i<len(d):
        l=d[i]
        if l==0: i=(i//2048+1)*2048; continue
        r=d[i:i+l]; el=struct.unpack('<I',r[2:6])[0]; sz=struct.unpack('<I',r[10:14])[0]; nm=r[33:33+r[32]]; i+=l
        if nm in (b'\0',b'\1'): continue
        name=pre+'/'+nm.decode('cp932','replace').split(';')[0]
        if r[25]&2: walk(el,sz,name)
        else:
            e=name.rsplit('.',1)[-1].upper() if '.' in name.split('/')[-1] else '-'; ext[e]+=1; exs[e]+=sz; out.append((name,sz,el))
walk(struct.unpack('<I',root[2:6])[0],struct.unpack('<I',root[10:14])[0],'')
print(len(out),'files')
for k,v in ext.most_common(): print('%-6s %6d %12d'%(k,v,exs[k]))
dirs=collections.Counter(n.rsplit('/',1)[0] for n,_,_ in out)
print(dirs.most_common(40))
open(sys.argv[3],'w').write('\n'.join('%d\t%d\t%s'%(s,e,n) for n,s,e in out))
