from postie import *
import csv
torso();neck();head();decoration();wheels();tests();standins();bench()
colors={'linen':'FFF1D9','poppy':'D93424','graphite':'282332','rubber':'313037','slate':'3B4158'}
rot={'-Z':np.eye(4),'+Z':tm.transformations.rotation_matrix(pi,[1,0,0]),'-X':tm.transformations.rotation_matrix(-pi/2,[0,1,0]),'+X':tm.transformations.rotation_matrix(pi/2,[0,1,0]),'-Y':tm.transformations.rotation_matrix(pi/2,[1,0,0]),'+Y':tm.transformations.rotation_matrix(-pi/2,[1,0,0])}
assy=cq.Assembly(name='Postie_44B15')
scene=tm.Scene()
for name,s in parts.items():
    meta=spec[name];plate=meta['plate']
    rgb=bytes.fromhex(colors[meta['color']])
    if 0<plate<10 and not name.startswith(("20_","14_")):assy.add(s,name=name,color=cq.Color(*[(n/255.)**2.2 for n in rgb]))
    v,f=s.tessellate(.03,.105)
    m=tm.Trimesh(np.array([i.toTuple() for i in v]),np.array(f),process=True)
    m.update_faces(m.nondegenerate_faces(height=1e-6))
    m.remove_unreferenced_vertices()
    m.visual.face_colors=list(rgb)+[255]
    if plate>0:
        prev=m.copy()
        prev.apply_scale(.001)
        prev.apply_transform(tm.transformations.rotation_matrix(-pi/2,[1,0,0]))
        scene.add_geometry(prev,geom_name=name,node_name=name)
    a=rot[meta['down']].copy()
    m.apply_transform(a)
    move=-m.bounds[0];a[:3,3]=move;m.apply_translation(move)
    meta.update(matrix=a.tolist(),size_mm=m.extents.round(2).tolist(),rgb=colors[meta['color']])
    if plate==10:s.exportStep(str(root/'CAD/Bench stand.step'))
    dst=root/'STL'/(name+'.stl')
    m.export(str(dst))
    r=tm.load_mesh(dst)
    meta.update(watertight=bool(r.is_volume),parts=int(r.body_count),facets=int(len(r.faces)))
    print('STL',name,r.is_volume,r.body_count,flush=True)
(root/'Checks/print_parts.json').write_text(json.dumps(spec,indent=2))
(root/'Checks/components.json').write_text(json.dumps(layout,indent=2))
scene.export(str(root/'Preview/Postie.glb'))
assy.export(str(root/'CAD/Postie 44B15.step'))
print('saved',flush=True)
