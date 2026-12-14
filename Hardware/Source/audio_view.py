"""Render the raised HAT, underside speaker connector and USB stacks from below."""
from pathlib import Path
import bpy,json
from mathutils import Vector
root=Path(__file__).resolve().parents[1]
bpy.ops.wm.open_mainfile(filepath=str(root/'CAD/Postie 44B15.blend'))
scene=bpy.context.scene
scene.render.use_stamp_filename=False
for o in scene.objects:
    if o.type in ['MESH','FONT']:o.hide_render=True
for name,info in json.loads((root/'Checks/devices.json').read_text()).items():
    if info['group'] in ['Pi','HAT','Voice'] or name.startswith(('AudioPair','HATplug')):
        bpy.data.objects[name].hide_render=False
for p,w in [((-.15,.13,-.12),1.15),((.16,.14,-.04),.85)]:
    light=bpy.data.lights.new('Fill','AREA')
    light.energy=w;light.size=.2
    obj=bpy.data.objects.new('Fill',light)
    scene.collection.objects.link(obj)
    obj.location=p
    obj.rotation_euler=(Vector((0,.05,.035))-obj.location).to_track_quat('-Z','Y').to_euler()
cam=scene.camera
cam.location=(-.116,.220,-.129)
cam.data.lens=77
cam.rotation_euler=(Vector((-.011,.060,.052))-cam.location).to_track_quat('-Z','Y').to_euler()
scene.world.node_tree.nodes.get('Background').inputs[0].default_value=(1,.94,.78,1)
scene.world.node_tree.nodes.get('Background').inputs[1].default_value=.81
scene.render.filepath=str(root/'Preview/08 - Audio.png')
bpy.ops.render.render(write_still=True)
