import sys,struct
path,lba,size=sys.argv[1],int(sys.argv[2]),int(sys.argv[3]); out=sys.argv[4]
f=open(path,'rb'); raw=path.lower().endswith('.bin'); o=open(out,'wb'); n=(size+2047)//2048; buf=b''
for i in range(n):
    if raw: f.seek((lba+i)*2352); buf+=f.read(2352)[24:2072]
    else: f.seek((lba+i)*2048); buf+=f.read(2048)
o.write(buf[:size])
