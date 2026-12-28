"""renders the finished .rgm as the game file says"""
import bpy,sys,numpy as np; sys.path[:0]=['/work','/work/asset']; from kr import *; from veh import *; import rgt,cv2
bpy.ops.wm.read_factory_settings(use_empty=True); O='/tmp/kub/out/'; f=O+'vplus_kubelwagen.rgm'; g,el,V,_,_=read(meshes(ck.parse(open(f,'rb').read()))[1][5][0][5]); P=V[:,:12].copy().view('<f4'); uv=np.stack([V[:,34]/256+(V[:,35]%32)/8192,V[:,33]/256+(V[:,32]%32)/8192],1); N=(V[:,20:23]/127.5-1)[:,::-1]
m,_=rgt.mips(O+'vplus_kubelwagen_dif.rgt'); cv2.imwrite('/tmp/kub/chk.png',rgt.decode(*max(m,key=lambda x:x[0]))[0]); img=bpy.data.images.load('/tmp/kub/chk.png')
mt=bpy.data.materials.new('m'); mt.use_nodes=True; t=mt.node_tree.nodes.new('ShaderNodeTexImage'); t.image=img; bs=mt.node_tree.nodes['Principled BSDF']; mt.node_tree.links.new(t.outputs[0],bs.inputs['Base Color']); bs.inputs['Roughness'].default_value=.65; mt.use_backface_culling=True
c=mt.node_tree; geo=c.nodes.new('ShaderNodeNewGeometry'); tr=c.nodes.new('ShaderNodeBsdfTransparent'); mx=c.nodes.new('ShaderNodeMixShader'); c.links.new(geo.outputs['Backfacing'],mx.inputs[0]); c.links.new(bs.outputs[0],mx.inputs[1]); c.links.new(tr.outputs[0],mx.inputs[2]); c.links.new(mx.outputs[0],c.nodes['Material Output'].inputs[0])
for nm,ix,_ in g:
    if 'critical' in nm: continue
    ix=ix[:,::-1]; me=bpy.data.meshes.new(nm); me.from_pydata([(float(-x),float(-z),float(y)) for x,y,z in P],[],ix.tolist()); l=me.uv_layers.new(); l.data.foreach_set('uv',np.stack([uv[ix.ravel(),0],1-uv[ix.ravel(),1]],1).astype(np.float32).ravel()); me.shade_smooth(); me.normals_split_custom_set([(float(-n[0]),float(-n[2]),float(n[1])) for n in N[ix.ravel()]]); o=bpy.data.objects.new(nm,me); bpy.context.scene.collection.objects.link(o); me.materials.append(mt)
co=setup(); bpy.context.scene.view_settings.exposure=.9
for i,a in enumerate((35,215,90)): shot(co,'/tmp/kub/f%d.png'%i,a,el=20 if i<2 else 5)
shot(co,'/tmp/kub/f3.png',30,el=48,dist=8)
