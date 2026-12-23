import sys,re,struct
# usage: sjscan.py iso  -> scans every file of ISO9660 (2048) for SJIS text runs
path=sys.argv[1]; f=open(path,'rb'); maxbytes=int(sys.argv[2]) if len(sys.argv)>2 else 1<<40
pat=re.compile(rb'(?:[\x81-\x9f\xe0-\xef][\x40-\x7e\x80-\xfc]|[\x20-\x7e]){8,}')
jp=re.compile(rb'[\x82\x83][\x40-\xfc]')
def files():
    f.seek(16*2048); p=f.read(2048)
    st=[(struct.unpack('<I',p[158:162])[0],struct.unpack('<I',p[166:170])[0],'')]
    while st:
        l,s,pre=st.pop(); f.seek(l*2048); d=f.read(s); i=0
        while i<len(d):
            n=d[i]
            if n==0: i=(i//2048+1)*2048; continue
            r=d[i:i+n]; nm=r[33:33+r[32]]; e=struct.unpack('<I',r[2:6])[0]; sz=struct.unpack('<I',r[10:14])[0]; i+=n
            if nm in (b'\0',b'\1'): continue
            name=pre+'/'+nm.decode('latin1')
            if r[25]&2: st.append((e,sz,name))
            else: yield name,e,sz
for name,e,sz in files():
    if sz<100000 and not name.upper().endswith(('.ELF',)) and not re.search(r'SLP',name): pass
    tot=0; runs=0; samp=[]
    pos=0; f.seek(e*2048); left=min(sz,maxbytes)
    while left>0:
        b=f.read(min(left,64<<20)); left-=len(b)
        for m in pat.finditer(b):
            s=m.group(); k=len(jp.findall(s))
            if k>=5:
                runs+=1; tot+=k
                if len(samp)<4 and k>=8: samp.append(s[:60].decode('cp932','replace'))
    if runs: print('%-28s %12d runs=%7d kana~=%8d  %s'%(name,sz,runs,tot,' | '.join(samp)))
