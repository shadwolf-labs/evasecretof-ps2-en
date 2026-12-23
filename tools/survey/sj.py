import sys
d=open(sys.argv[1],'rb').read(); lim=int(sys.argv[2]) if len(sys.argv)>2 else 3000
i=0; run=b''; out=[]
while i<len(d)-1:
    c=d[i]
    if (0x81<=c<=0x9f or 0xe0<=c<=0xef) and 0x40<=d[i+1]<=0xfc and d[i+1]!=0x7f:
        run+=d[i:i+2]; i+=2
    else:
        if len(run)>=6: out.append(run.decode('cp932','replace'))
        run=b''; i+=1
s=' | '.join(out); print(s[:lim])
