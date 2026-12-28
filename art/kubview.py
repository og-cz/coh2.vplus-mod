import bpy,sys,mathutils
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.wm.usd_import(filepath=sys.argv[1])
dg=bpy.context.evaluated_depsgraph_get(); tot=0; lo=[1e9]*3; hi=[-1e9]*3
for o in bpy.data.objects:
    if o.type!='MESH': print(o.type,o.name,[round(x,2) for x in o.matrix_world.to_scale()]); continue
    m=o.data; m.calc_loop_triangles(); t=len(m.loop_triangles); tot+=t
    c=[o.matrix_world@mathutils.Vector(v) for v in o.bound_box]
    for v in c:
        for i in range(3): lo[i]=min(lo[i],v[i]); hi[i]=max(hi[i],v[i])
    print('MESH',o.name,t,'tris uv',[u.name for u in m.uv_layers],[s.material.name if s.material else None for s in o.material_slots],[round(max(v[i] for v in c)-min(v[i] for v in c),2) for i in range(3)])
print('TOTAL tris',tot,'size',[round(hi[i]-lo[i],2) for i in range(3)],lo)
for i in bpy.data.images: print('IMG',i.name,i.size[:])
bpy.ops.wm.save_as_mainfile(filepath='/tmp/kub/k.blend')
