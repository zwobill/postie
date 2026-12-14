"""Regenerate GLB preview in meters with Y up from the actual plate geometry."""
import numpy as np,trimesh as tm,json
from pathlib import Path
root=Path(__file__).resolve().parents[1]
sc=tm.Scene()
for name,obj in json.loads((root/'Checks/print_parts.json').read_text()).items():
    m=tm.load_mesh(root/'STL'/(name+'.stl'))
    m.apply_transform(np.linalg.inv(obj['matrix']))
    m.apply_scale(.001);m.apply_transform(tm.transformations.rotation_matrix(-np.pi/2,[1,0,0]))
    m.visual.face_colors=list(bytes.fromhex(obj['rgb']))+[255]
    sc.add_geometry(m,geom_name=name,node_name=name)
devices=tm.load_scene(root/'Preview/Hardware.glb')
for n,m in devices.geometry.items():sc.add_geometry(m,geom_name=n,node_name=n)
sc.export(root/'Preview/Explorer.glb')
for key in list(sc.geometry):
    if key.startswith(("00","20_","14_","21_")):sc.delete_geometry(key)
sc.export(root/'Preview/Postie.glb')
print('Overall X Y-height Z-depth',sc.extents*1000)
