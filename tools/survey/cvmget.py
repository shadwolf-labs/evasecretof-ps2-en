import sys
iso,lba,out=sys.argv[1],int(sys.argv[2]),sys.argv[3]; f=open(iso,'rb'); base=lba*2048+0x1800
for a in sys.argv[4:]:
    e,s,n=a.split(':'); f.seek(base+int(e)*2048); open(out+'/'+n,'wb').write(f.read(int(s)))
