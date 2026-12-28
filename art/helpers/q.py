import sys,glob,os,re; sys.path[:0]=['/work/coh2.vplus-mod/tools']
import rgd; from flat import *
V='/work/coh2.vplus-mod/vanilla/attribdata/attrib/'; Y='/tmp/y_t/attrib/attrib/'
def child(t,k):
    for e in (t if isinstance(t,list) else []):
        if rgd.name(e[0])==k: return e
def node(t,*p):
    e=None
    for k in p:
        e=child(t,k)
        if e is None: return None
        t=e[2]
    return e
