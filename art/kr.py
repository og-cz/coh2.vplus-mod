import bpy,math,mathutils,sys
def setup(res=(900,560),samples=24):
    s=bpy.context.scene; s.render.engine='CYCLES'; s.cycles.device='CPU'; s.cycles.samples=samples; s.cycles.use_denoising=True; s.render.resolution_x,s.render.resolution_y=res; s.view_settings.view_transform='Standard'
    w=bpy.data.worlds.new('w'); s.world=w; w.use_nodes=True; w.node_tree.nodes['Background'].inputs[0].default_value=(.55,.6,.66,1); w.node_tree.nodes['Background'].inputs[1].default_value=.7
    l=bpy.data.lights.new('sun','SUN'); l.energy=3; l.angle=.1; o=bpy.data.objects.new('sun',l); o.rotation_euler=(.7,.25,.6); s.collection.objects.link(o)
    c=bpy.data.cameras.new('c'); co=bpy.data.objects.new('c',c); s.collection.objects.link(co); s.camera=co; return co
def shot(co,path,az,el=20,dist=7.5,look=(0,0,.75),lens=60):
    a,e=math.radians(az),math.radians(el); p=mathutils.Vector(look)+dist*mathutils.Vector((math.cos(e)*math.sin(a),-math.cos(e)*math.cos(a),math.sin(e))); co.location=p; co.rotation_euler=(mathutils.Vector(look)-p).to_track_quat('-Z','Y').to_euler(); co.data.lens=lens; bpy.context.scene.render.filepath=path; bpy.ops.render.render(write_still=True)
