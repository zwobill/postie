"""Run from the kit with Python. Reconcile the two pin conventions and installed GLB routes.
This is a geometry and documentation check, never an electrical test.
"""
from pathlib import Path
import csv, json
from itertools import combinations
from lxml import html
import numpy as np
import trimesh as tm
from manifold3d import Manifold as M, Mesh64

root=Path(__file__).resolve().parents[1]
bag=tm.load_scene(root/'Preview/Hardware.glb')
parts=json.loads((root/'Checks/print_parts.json').read_text())
def points(name):
    v=np.array(bag.geometry[name].vertices)
    return np.column_stack([v[:,0],-v[:,2],v[:,1]])*1000
def solid(name):
    if name in parts:
        m=tm.load_mesh(root/'STL'/(name+'.stl'))
        m.apply_transform(np.linalg.inv(parts[name]['matrix']))
        p=m.vertices
    else:
        m=bag.geometry[name]
        p=points(name)
    a=M(Mesh64(vert_properties=np.array(p,dtype=np.float64),tri_verts=np.array(m.faces,dtype=np.uint64)))
    assert a.volume()>0,name
    return a
def clear(a,b):
    assert (a^b).volume()<.00001, (a.bounding_box(),b.bounding_box(),(a^b).volume())
def box(c,size):return M.cube(size,True).translate(c)
def sweep(a,delta):return (a+a.translate(delta)).hull()
def path(name,n=10):
    return points(name).reshape((-1,n,3)).mean(axis=1)
def length(route):return np.linalg.norm(np.diff(route,axis=0),axis=1).sum()

# Transcribed separately from PIM672 schematic, sheet 1, MOTOR_A/B,
# and the DFRobot FIT0483 Interface.png (encoder end, six pins at right).
hat=['Motor +','Motor −','Encoder 3.3 V','Phase A','Phase B','Encoder GND']
fit=['Motor +','Encoder 3.3 V','Phase A','Phase B','Encoder GND','Motor −']
motor_pin=[fit.index(signal)+1 for signal in hat]
print('POSTIE 44B.15  /  DESIGN REVIEW  /  No physical measurements')
print('HAT pin 1 through 6 -> FIT0483',motor_pin)
doc=html.parse(str(root/'Wiring.html'))
table=[[c.text_content().strip() for c in row.xpath('./td')[:3]] for row in doc.xpath('//tr[td[4]//input[@data-port="A"]]')]
assert table==[[str(i),signal,str(motor_pin[i-1])] for i,signal in enumerate(hat,1)],table
items={z[0]:z for z in json.load(open(root/'Checks/Shopping.json'))}
assert items['E8'][4]==2 and '4079' in items['E8'][3]
assert '1, 6, 2, 3, 4, 5' in items['D3'][9]
assert '1, 6, 2, 3, 4, 5' in (root/'Start here.html').read_text()
rows=[]
wires=[]
for j,d,port in [(1,'L','A'),(-1,'R','B')]:
    lengths=[]
    for h,signal in enumerate(hat,1):
        k=motor_pin[h-1]
        key=f'Harness{d}_H{h}_M{k}'
        route=path(key)
        np.testing.assert_allclose(route[0],[13.07*j,2,27+(k-3.5)*j*1.45],atol=.002)
        np.testing.assert_allclose(route[-1],[7.4,77.25,83+j*5+3.5-h],atol=.002)
        for p,ref in [(route[0],'LeadPlug'+d),(route[-1],'HATplug'+d)]:
            cloud=points(ref)
            assert (p>=cloud.min(0)-.002).all() and (p<=cloud.max(0)+.002).all()
        wires.append(solid(key))
        dist=length(route)
        lengths.append(dist)
        assert dist<200
        rows.append([port,d,h,signal,k,round(dist,1),'',''])
    print(f'Port {port}, wheel {d}. Six paths verified. Model lengths {min(lengths):.1f} to {max(lengths):.1f} mm.')
with open(root/'Checks/Harness.csv','w',newline='',encoding='utf-8-sig') as f:
    out=csv.writer(f)
    out.writerow(['HAT channel','Robot side','HAT pin','Function','Motor pin','Model route mm only','Physical continuity','Physical isolation'])
    out.writerows(rows)
assert len([q for q in bag.geometry if q.startswith('Harness')])==12
for a,b in combinations(wires+[solid('Ribbon'),solid('AudioPair0'),solid('AudioPair1')],2):
    clear(a,b)
print('No modeled crossings through solids between the 12 wires, audio pair and CSI flex.')
tray=solid('02_Computer_tray')
# JST SH 6-way with ears, catalog 9 x 2.8 x 5. Check a larger plug and park the first set at the top.
plug=sweep(box((38,32,40.0),(10,7,4)),(0,20,0))
bundle=sweep(box((38,32,44.0),(7,7,1.5)),(0,20,0))
for a,b in [(plug,tray),(bundle,tray),(plug,bundle),(plug,solid('Pi3'))]:
    clear(a,b)
print('02 passed a 10 x 4 mm plug sweep with the first six leads held in a 7 x 1.5 mm strip above it.')
print('Pre-thread bare ends if actual housing dimensions or printed tolerances prevent passage.')
for d in 'LR':
    plug=sweep(solid('HATplug'+d),(14,0,0))
    for name in ['Pi3','PIM672','PowerPlug','Ribbon','HATplug'+('R' if d=='L' else 'L')]:
        clear(plug,solid(name))
    plug=sweep(solid('LeadPlug'+d),(0,11,0))
    for name in ['01_Body','06_Battery_drawer','Magnet'+d,'MotorShell'+d]:
        clear(plug,solid(name))
for part in ['BankUSB','PowerPlug']:
    for n in ['01_Body','02_Computer_tray','06_Battery_drawer','Ribbon','PIM672','HATplugL','HATplugR']:
        clear(sweep(solid(part),(27,0,0)),solid(n))
print('Both motor and HAT plug approaches, bank side port and Pi Micro-B insertion clear at nominal positions.')
usb=solid('USB0')+solid('USB1')+solid('Network')
mate=solid('AudioMate')
old=(mate.translate((0,-17,0))^usb).volume()
print(f'Direct HAT seating gives {old:.2f} cubic mm of estimated plug overlap with the USB housings.')
assert old>.01
for q in ['SPKplug','AudioMate','AudioPair0','AudioPair1','MotorABcontacts','PIM672']:
    clear(sweep(solid(q),(0,20,0)),usb)
    clear(solid(q).translate((0,-2,0)),usb)
for q in ['Riser1','Riser2']:
    assert np.isclose(np.ptp(points(q)[:,1]),8.5,atol=.001)
gap=points('AudioMate')[:,1].min()-max(points(n)[:,1].max() for n in ['USB0','USB1'])
print(f'Two 8.5 mm risers. Modeled AUDIO plug offset beyond the USB housing faces {gap:.2f} mm. Also tested at 2 mm reduced height.')
for i in (0,1):
    p=path('AudioPair'+str(i))
    print('Estimated speaker lead route',round(length(p),1),'mm')
    assert 30<length(p)<80
print('Speaker clearance depends on actual HAT socket position, mate height and strain relief. Extend both stock leads and support the risers.')
r=length(path('Ribbon',4))
assert 275<r<300
print(f'Nominal CSI path {r:.1f} mm with 300 mm cable. Plug insertion depth, twist, real bending and tape need hand fitting.')
print('No cut lengths inferred. No test of solder joints, continuity, current, voltage drop, polarity on real leads, connector seating or retention.')
print('PASS for the modeled paths only. Physical checks remain open.')
