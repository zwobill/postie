"""Flatten the installed Bambu Studio profiles for its command-line slicer."""
from pathlib import Path
import os,json
t=Path(os.environ['T'])
root=Path(os.environ.get('BBL',t/'Studio/BambuStudio.app/Contents/Resources/profiles/BBL'))
def resolve(name,kind):
    file=root/kind/(name+'.json')
    p=json.loads(file.read_text()); s=resolve(p.pop('inherits'),kind) if 'inherits' in p else {}
    for template in p.pop('include',[]):
        entry=json.loads((root/kind/(template+'.json')).read_text())
        s.update({k:v for k,v in entry.items() if k not in ('type','instantiation','name','from')})
    s.update(p);return s
for k,f,n in [('machine','machine','Bambu Lab P2S 0.4 nozzle'),('process','plain','0.20mm Standard @BBL P2S'),('filament','pla','Bambu PLA Basic @BBL P2S'),('filament','tpu','Generic TPU @BBL P2S')]:
    d=resolve(n,k)
    if k=='process':
        d.update(curr_bed_type='Textured PEI Plate',wall_loops='4',top_shell_layers='5',bottom_shell_layers='5',sparse_infill_density='18%',sparse_infill_pattern='gyroid')
        for fname,ext in [('shell',dict(wall_generator='arachne',support_interface_pattern='rectilinear',enable_support='1',support_type='normal(auto)',support_on_build_plate_only='0',support_threshold_angle='30',support_top_z_distance='0.2')),('support',dict(enable_support='1',support_type='normal(auto)',support_on_build_plate_only='0',support_threshold_angle='30',support_top_z_distance='0.2')),('tyre',dict(wall_loops='3',sparse_infill_density='15%'))]:
            (t/(fname+'.json')).write_text(json.dumps({**d,**ext},indent=1))
    (t/(f+'.json')).write_text(json.dumps(d,indent=1))
    print(n,len(d),d.get('type'))
