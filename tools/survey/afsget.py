import sys,struct
iso,lba,idx=sys.argv[1],int(sys.argv[2]),[int(x) for x in sys.argv[3].split(',')]; out=sys.argv[4]
f=open(iso,'rb'); base=lba*2048; f.seek(base+4); n=struct.unpack('<I',f.read(4))[0]; t=f.read(8*n)
for i in idx:
    o,s=struct.unpack('<II',t[i*8:i*8+8]); f.seek(base+o); open('%s_%d'%(out,i),'wb').write(f.read(s))
