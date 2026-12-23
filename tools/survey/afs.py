import sys,struct,collections
# afs.py iso lba  -> parse AFS at lba
iso=sys.argv[1]; lba=int(sys.argv[2]); f=open(iso,'rb'); base=lba*2048
f.seek(base); h=f.read(8); assert h[:3]==b'AFS',h; n=struct.unpack('<I',h[4:8])[0]
t=f.read(8*n); ents=[struct.unpack('<II',t[i*8:i*8+8]) for i in range(n)]
mg=collections.Counter(); ex={}
for i,(o,s) in enumerate(ents):
    f.seek(base+o); b=f.read(16); k=b[:4]
    key=k if all(32<=c<127 for c in k) else k.hex()
    mg[key]+=1; ex.setdefault(key,(i,s,b.hex()))
print(n,'entries; total',sum(s for o,s in ents))
for k,v in mg.most_common(25): print(k,v,ex[k])
