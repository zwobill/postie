"""Standalone Blender preview from the print meshes, preserving the design datums."""
import bpy,math,os,sys,json
from pathlib import Path
from mathutils import Matrix,Vector
root=Path(__file__).resolve().parents[1]
parts=json.loads((root/'Checks/print_parts.json').read_text())
bpy.ops.wm.read_factory_settings(use_empty=True)
s=bpy.context.scene;s.unit_settings.system='METRIC';s.unit_settings.length_unit='MILLIMETERS'
s.render.use_stamp_filename=False
s.world=bpy.data.worlds.new("Studio");s.world.use_nodes=True
s.world.node_tree.nodes.get("Background").inputs[0].default_value=(.62,.68,.76,1)
s.world.node_tree.nodes.get("Background").inputs[1].default_value=.44
def material(name,c):
    a=bpy.data.materials.new(name);a.use_nodes=True
    a.diffuse_color=tuple((d/255)**2.2 for d in bytes.fromhex(c))+(1,)
    q=a.node_tree.nodes.get('Principled BSDF');q.inputs['Base Color'].default_value=a.diffuse_color;q.inputs['Roughness'].default_value=.25 if name=='graphite' else .42
    return a
bodies={}
def coll(n):
    if n not in bodies:
        bodies[n]=bpy.data.collections.new(n);s.collection.children.link(bodies[n])
    return bodies[n]
def link(o,n):
    for c in list(o.users_collection):c.objects.unlink(o)
    coll(n).objects.link(o)
printed={}
for k,r in parts.items():
    if k.startswith(("00","20_","21_")):continue
    bpy.ops.wm.stl_import(filepath=str(root/'STL'/(k+'.stl')))
    o=bpy.context.object
    m=Matrix(r['matrix']).inverted()
    o.data.transform(Matrix.Scale(.001,4)@m)
    mat=material(r['color'],r['rgb'])
    o.data.materials.append(mat)
    for f in o.data.polygons:f.use_smooth=False
    o['Plate']=r['plate'];o['Use']='Rigid' if r['plate']!=8 else 'Flexible'
    link(o,'Plate %02d'%r['plate']);printed[k]=o
devs=json.loads((root/'Checks/devices.json').read_text())
bpy.ops.import_scene.gltf(filepath=str(root/'Preview/Hardware.glb'))
hardware={}
for n,d in devs.items():
    o=bpy.data.objects.get(n)
    assert o is not None,n
    o.data.materials.clear()
    o.data.materials.append(material(n,d['color']))
    o['Use']='Reference component. Exclude from print.'
    link(o,'Hardware '+d['group']);hardware[n]=o
for name,o in hardware.items():
    if devs[name]['group']=='Projector':o.hide_render=True;o.hide_set(True)
def studio(o):link(o,'Studio')
def aim(o,target):o.rotation_euler=(Vector(target)-o.location).to_track_quat('-Z','Y').to_euler()
def area(pt,watts,width,col):
    d=bpy.data.lights.new('Softbox','AREA');d.shape='DISK';d.energy=watts;d.size=width;d.color=col
    a=bpy.data.objects.new('Light',d);coll("Studio").objects.link(a);a.location=pt;aim(a,(0,0,.085))
area((-.23,-.26,.36),3.1,.26,(1,.89,.79));area((.35,-.11,.25),1.65,.28,(.91,.93,1));area((.1,.36,.38),4,.25,(1,.94,.85))
s.camera=bpy.data.objects.new('Camera',bpy.data.cameras.new('Camera'));cam=s.camera;coll('Studio').objects.link(cam)
cam.data.lens=78;cam.data.clip_start=.002;cam.location=(.215,-.531,.232);aim(cam,(0,-.008,.09))
bpy.ops.mesh.primitive_plane_add(size=50,location=(0,0,-.00004));floor=bpy.context.object;floor.data.materials.append(material('Floor','C9C1B7'));studio(floor)
# The display preview is a removable sample card. No electronics in the print files.
bpy.ops.mesh.primitive_cube_add(size=1,location=(.00275,-.0475,.058));display=bpy.context.object;display.dimensions=(.070,.0009,.045)
display.data.materials.append(material('Sample paper','FAF6ED'));studio(display)
def label(t,x,z,size,c):
    f=bpy.data.curves.new('Text','FONT');f.body=t;f.size=size;f.align_x='CENTER';f.align_y='CENTER';f.materials.append(material('Ink',c))
    font=root/'Source/Fonts/Roboto-Bold.ttf'
    if font.is_file():
        f.font=bpy.data.fonts.load(str(font),check_existing=True)
        if not f.font.packed_file:f.font.pack()
    a=bpy.data.objects.new('Paper artwork',f);coll('Studio').objects.link(a);a.rotation_euler.x=math.pi/2;a.location=(x,-.04805,z)
label('Happy birthday,',0,.057,.0072,'29242A')
label('Maya!',0,.048,.012,'29242A')
# Ribbon outline of a heart on the sample card.
vs=[]
for radius in [1,.78]:
    for i in range(96):
        a=2*math.pi*i/96
        xx=16*math.sin(a)**3;zz=13*math.cos(a)-5*math.cos(2*a)-2*math.cos(3*a)-math.cos(4*a)
        vs.append((radius*xx*.00033,-.04808,.0685+radius*zz*.00032))
m=bpy.data.meshes.new('Heart ink');m.from_pydata(vs,[],[(j,(j+1)%96,96+(j+1)%96,96+j) for j in range(96)])
m.materials.append(material('Red ink','CE3426'));coll('Studio').objects.link(bpy.data.objects.new('Greeting',m))
s.render.engine='CYCLES';s.cycles.samples=12;s.cycles.use_denoising=True
s.render.resolution_x=1100;s.render.resolution_y=1100;s.render.resolution_percentage=int(os.getenv('SCALE','55'))
s.view_settings.view_transform='AgX'
s.view_settings.look='AgX - Medium High Contrast'
s.view_settings.exposure=-.65
s.render.image_settings.file_format='PNG'
for o in coll('Studio').objects:o.hide_set(True)
bpy.ops.object.select_all(action='DESELECT')
for a in bpy.context.screen.areas:
    if a.type=='VIEW_3D':
        sp=a.spaces.active;sp.overlay.show_overlays=False;sp.shading.color_type='MATERIAL'
        sp.clip_start=.0002;sp.clip_end=10
        g=sp.region_3d;g.view_distance=.345;g.view_location=(0,0,.09);g.view_rotation=cam.rotation_euler.to_quaternion();g.view_perspective='ORTHO'
s.render.filepath=str(root/'Preview/01 - Travel.png')
bpy.context.preferences.filepaths.save_version=0
bpy.ops.wm.save_as_mainfile(filepath=str(root/'CAD/Postie 44B15.blend'),compress=True)
bpy.ops.render.render(write_still=True)
printed['14_Travel_pupil'].hide_render=True
for name,o in hardware.items():
    if devs[name]['group']=='Projector':o.hide_render=False
s.render.filepath=str(root/'Preview/06 - Parked.png')
bpy.ops.render.render(write_still=True)
cam.location=(.26,.555,.275);aim(cam,(0,.010,.09))
s.render.filepath=str(root/'Preview/02 - Rear.png')
bpy.ops.render.render(write_still=True)
cam.location=(.12,.48,.209);aim(cam,(0,-.002,.088))
for k,o in printed.items():
    if k.startswith(('02',)):o.hide_render=True
for k,o in hardware.items():
    if devs[k]['group'] not in ['Neck','Deck','Eye','Projector','DriveL','DriveR','Battery','Caster','Ties','Wires']:o.hide_render=True
s.render.filepath=str(root/'Preview/03 - Inside.png')
bpy.ops.render.render(write_still=True)
for k,o in printed.items():o.hide_render=not k.startswith(('08','09','10','13'))
for k,o in hardware.items():o.hide_render=devs[k]['group'] not in ['Eye','Deck','Projector'] or k.startswith('Tie')
cam.location=(.115,.39,.39);aim(cam,(.002,-.006,.154))
s.render.filepath=str(root/'Preview/04 - Optics.png')
bpy.ops.render.render(write_still=True)

for k,o in printed.items():o.hide_render=not k.startswith(('15','16','17'))
for k,o in hardware.items():o.hide_render=devs[k]['group'] not in ['Caster','DriveL','DriveR'] and not k.startswith('LeadPlug')
for o in coll('Studio').objects:
    if o.type in ['MESH','FONT']:o.hide_render=True
cam.location=(.066,.329,.15);aim(cam,(0,-.001,.025))
s.render.filepath=str(root/'Preview/05 - Drive.png')
bpy.ops.render.render(write_still=True)

for o in printed.values():o.hide_render=True
for k,o in hardware.items():o.hide_render=not ((devs[k]['group']=='DriveL' and not k.startswith('Hub')) or k=='LeadPlugL')
k='21_Motor_test_stand'
bpy.ops.wm.stl_import(filepath=str(root/'STL'/(k+'.stl')))
o=bpy.context.object
o.data.transform(Matrix.Scale(.001,4)@Matrix(parts[k]['matrix']).inverted())
o.data.materials.append(material('Test stand',parts[k]['rgb']))
floor.location.z=-.00855;floor.hide_render=False
cam.location=(-.155,.151,.132);cam.data.lens=73;aim(cam,(.008,-.012,.014))
s.render.filepath=str(root/'Preview/07 - Bench.png')
bpy.ops.render.render(write_still=True)
