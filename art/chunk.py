"""Relic Chunky v3 reader/writer (rgm, rgt)"""
import struct
def parse(d,o=36,e=None):
    e=len(d) if e is None else e; out=[]
    while o<e:
        t=d[o:o+4]; assert t in(b'FOLD',b'DATA'),(o,d[o:o+16]); ty=d[o+4:o+8]; ver,sz,ns=struct.unpack_from('<3I',d,o+8); rest=d[o+20:o+28]; nm=d[o+28:o+28+ns]; s=o+28+ns
        out.append([t,ty,ver,nm,rest,parse(d,s,s+sz) if t==b'FOLD' else d[s:s+sz]]); o=s+sz
    return out
def ser(L):
    r=b''
    for t,ty,ver,nm,rest,p in L:
        b=ser(p) if t==b'FOLD' else p; r+=t+ty+struct.pack('<3I',ver,len(b),len(nm))+rest+nm+b
    return r
def show(L,ind=0,lim=70):
    for t,ty,ver,nm,rest,p in L:
        print(' '*ind,t.decode()[0],ty.decode('latin1'),ver,nm.decode('latin1')[:100],rest.hex() if rest!=b'\0'*8 else '','' if t==b'FOLD' else (len(p),p[:lim]))
        if t==b'FOLD': show(p,ind+2,lim)
