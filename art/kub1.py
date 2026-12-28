"""VW Typ 82 (Kesenkai, Sketchfab, CC BY 4.0) -> parts for the game's Kuebelwagen. Writes /tmp/kub/parts.npz"""
import bpy,bmesh,sys,numpy as np,cv2; from mathutils import Vector
T0='/tmp/kub/0/Material.00%d_baseColor.png'; TARGET=22000; S=1.137; OY=.965
bpy.ops.wm.open_mainfile(filepath='/tmp/kub/k.blend'); src=[o for o in bpy.data.objects if o.type=='MESH']; WC={(sx,k):(sx*.66,y,-.505) for sx in(1,-1) for k,y in(('f',-1.235),('r',1.07))}
AL={i:cv2.imread(T0%i,-1)[...,3] for i in(1,2,3,4)}; pieces={}; drop=0
for o in src:
    mi=int(o.name.split('Material_00')[1][0]); bm=bmesh.new(); bm.from_mesh(o.data); bm.transform(o.matrix_world); uvl=bm.loops.layers.uv.active
    # glass out
    for f in bm.faces:
        u=np.mean([l[uvl].uv[:] for l in f.loops],0)%1.; f.tag=bool(AL[mi][min(1023,int((1-u[1])*1024)),min(1023,int(u[0]*1024))]<190)
    g=[f for f in bm.faces if f.tag]; drop+=len(g); bmesh.ops.delete(bm,geom=g,context='FACES'); bmesh.ops.remove_doubles(bm,verts=bm.verts,dist=2e-5); bm.verts.index_update(); bm.verts.ensure_lookup_table()
    lab=[-1]*len(bm.verts); comp=[]
    for v in bm.verts:
        if lab[v.index]>=0: continue
        st=[v]; lab[v.index]=len(comp); c=[]
        while st:
            a=st.pop(); c.append(a.index)
            for e in a.link_edges:
                b=e.other_vert(a)
                if lab[b.index]<0: lab[b.index]=len(comp); st.append(b)
        P=np.array([bm.verts[i].co[:] for i in c]); lo,hi=P.min(0),P.max(0); k='body'
        for (sx,w),(cx,cy,cz) in WC.items():
            if np.hypot(P[:,1]-cy,P[:,2]-cz).max()<.345 and (lo[0]*sx if sx>0 else -hi[0])>.545 and abs(P[:,0]).max()<.80: k='w%s%s'%(w,'l' if sx>0 else 'r')
        if lo[0]>.10 and hi[0]<.50 and lo[1]>-.56 and hi[1]<-.37 and lo[2]>.05 and hi[2]<.37 and len(c)>1000: k='steer'
        comp.append(k)
    for k in set(comp):
        b2=bm.copy(); b2.verts.ensure_lookup_table(); bmesh.ops.delete(b2,geom=[v for v in b2.verts if comp[lab[v.index]]!=k],context='VERTS'); m=bpy.data.meshes.new('%s_%d'%(k,mi)); b2.to_mesh(m); ob=bpy.data.objects.new(m.name,m); bpy.context.scene.collection.objects.link(ob); pieces[k,mi]=(ob,o); b2.free()
tot=sum(len(p.data.polygons) for p,_ in pieces.values()); print('triangles without glass',tot,'glass',drop)
out={}
for (k,mi),(ob,orig) in pieces.items():
    n=len(ob.data.polygons); r=min(1,TARGET/tot*(.8 if k.startswith('w') else .45 if k=='steer' else 1.12))
    bpy.context.view_layer.objects.active=ob; md=ob.modifiers.new('d','DECIMATE'); md.ratio=r; md.use_collapse_triangulate=True
    dt=ob.modifiers.new('n','DATA_TRANSFER'); dt.object=orig; dt.use_loop_data=True; dt.data_types_loops={'CUSTOM_NORMAL'}; dt.loop_mapping='POLYINTERP_NEAREST'
    ob.data.shade_smooth(); dg=bpy.context.evaluated_depsgraph_get(); me=ob.evaluated_get(dg).to_mesh(); me.calc_loop_triangles(); uv=me.uv_layers.active.data; cn=me.corner_normals
    A=[]
    for t in me.loop_triangles:
        l=t.loops; U=np.array([uv[i].uv[:] for i in l]); U-=np.floor(U.mean(0))
        for j in range(3): A.append([*me.vertices[me.loops[l[j]].vertex_index].co,*cn[l[j]].vector,min(max(U[j,0],.0005),.9995),min(max(U[j,1],.0005),.9995),mi])
    out.setdefault(k,[]).append(np.array(A,np.float32)); print(k,mi,n,'->',len(A)//3)
np.savez('/tmp/kub/parts.npz',**{k:np.vstack(v) for k,v in out.items()}); print({k:sum(len(x) for x in v)//3 for k,v in out.items()})
