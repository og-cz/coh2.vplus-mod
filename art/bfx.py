"""reads the curves of a .bfx effect: [kind u8][n u32][n times 0..1][n u32][n values]"""
import struct
H={0x869d8634:'sprite',0xbac6d253:'wrap',0x048682d6:'spray',0xa373242d:'combo',0xfe3b513b:'beam'}
def curves(d):
    out=[]; i=0
    while i<len(d)-20:
        n=struct.unpack_from('<I',d,i)[0]
        if 1<n<64 and i+8+8*n<=len(d) and struct.unpack_from('<I',d,i+4+4*n)[0]==n:
            t=struct.unpack_from('<%df'%n,d,i+4)
            if t[0]==0 and abs(t[-1]-1)<1e-4 and all(a<=b+1e-6 for a,b in zip(t,t[1:])): out.append((i,n,t,i+8+4*n)); i+=8+8*n; continue
        i+=1
    return out
def blocks(d):
    """groups of curves with the element kind before them"""
    B=[]; L=curves(d); end=0
    hs=sorted((p,h) for h in H for p in find(d,struct.pack('<I',h)))
    for c in L:
        h=[x for x in hs if x[0]<c[0]]; h=h[-1] if h else (0,0)
        if not B or B[-1][0]!=h: B.append((h,[]))
        B[-1][1].append(c)
    return B
def find(d,k):
    i=d.find(k)
    while i>=0: yield i; i=d.find(k,i+1)
