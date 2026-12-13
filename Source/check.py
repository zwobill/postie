"""Check the delivered STL solids in assembly coordinates. mm."""
import json,math
from pathlib import Path
import numpy as np,trimesh as tm
from manifold3d import Manifold as M,Mesh64
from itertools import combinations
root=Path(__file__).resolve().parents[1]
info=json.loads((root/'Checks/print_parts.json').read_text())
dev=json.loads((root/'Checks/components.json').read_text())
def load(n):
    mesh=tm.load_mesh(root/'STL'/(n+'.stl'))
    assert mesh.is_volume and mesh.body_count==1 and abs(mesh.bounds[0,2])<.0001,n
    mesh.apply_transform(np.linalg.inv(info[n]['matrix']))
    a=M(Mesh64(vert_properties=np.array(mesh.vertices,dtype=np.float64),tri_verts=np.array(mesh.faces,dtype=np.uint64)))
    assert a.volume()>1,n
    return a
parts={n:load(n) for n in info}
def box(c,size):return M.cube(size,True).translate(c)
def cylinder(c,r,h,axis='Y'):
    return M.cylinder(h,r,r,64,center=True).rotate({'X':(0,90,0),'Y':(90,0,0),'Z':(0,0,0)}[axis]).translate(c)
envelopes={n:box(**v) for n,v in dev.items()}
def overlaps(a,b):
    p=np.asarray(a.bounding_box());q=np.asarray(b.bounding_box())
    if np.min(np.minimum(p[3:],q[3:])-np.maximum(p[:3],q[:3]))<.0001:return 0
    return max(0,(a^b).volume())
def sweep(s,dir,length):
    delta=[0,0,0];delta[dir]=length
    return (s+s.translate(delta)).hull()
def key(p):return next(k for k in parts if k.startswith(p+'_'))
errors=[]
def trial(a,k,b,title,eps=.004):
    err=overlaps(a,b)
    if err>eps:
        print('BLOCK',title,k,round(err,4),flush=True);errors.append((title,k))

hw=json.loads((root/'Checks/devices.json').read_text())
fast=json.loads((root/'Checks/fasteners.json').read_text())
model=tm.load_scene(root/'Preview/Hardware.glb')
def read(n):
    m=model.geometry[n].copy()
    m.apply_transform(tm.transformations.rotation_matrix(np.pi/2,[1,0,0]))
    m.apply_scale(1000.)
    return M(Mesh64(vert_properties=np.array(m.vertices,dtype=np.float64),tri_verts=np.array(m.faces,dtype=np.uint64)))
dev={n:read(n) for n in hw}
mech={k:v for k,v in parts.items() if not k.startswith(('00','20','14','21'))}
print(len(parts),'one-piece closed volumes on bed. All dimensions in mm.')
print('Tested against',len(dev),'reference meshes, including 14 panel fastener pairs, 2 hub locks, caster and four M1.6 screws.')
for (n,a),(m,v) in combinations({**mech,**dev}.items(),2):
    if n.startswith('15') and m.startswith('16'): continue
    if n.startswith('16') and m.startswith('15'): continue
    if n in dev and m in dev and hw[n]['group']==hw[m]['group'] and hw[n]['group'] not in ('DriveL','DriveR','Wires') and not any(i.startswith(('Screw','Nut')) for i in [n,m]):continue
    trial(a,m,v,'solid '+n)
for k,v in {**mech,**dev}.items():trial(parts[key('20')],k,v,'cap')
print('Test 5 mm driver shafts in assembly order')
for i,z in enumerate(fast,1):
    x,y,h,ax,g=[z[a] for a in ('x','y','z','axis','g')]
    tool=cylinder((x,y+51.8,h),2.5,100) if ax=='Y' else cylinder((x,y,h-51.8),2.5,100,'Z')
    if ax=='Down':tool=cylinder((x,y,h+51.8),2.5,100,'Z')
    if g=='Neck':frame={k:v for k,v in mech.items() if k.startswith(('04','09'))}
    elif g=='Eye':frame={k:v for k,v in mech.items() if k.startswith(('08','09'))}
    elif g=='Pi':frame={k:v for k,v in mech.items() if k.startswith('02')}
    else:frame=mech
    ex={'Deck':['Deck'],'Neck':[],'Eye':['Eye'],'Cover':['Eye','Cover'],'Pi':['Pi'],'Mount':['Pi','Mount','Voice']}[g]
    for k,v in {**frame,**{k:v for k,v in dev.items() if hw[k]['group'] in ex}}.items():trial(tool,k,v,'driver '+str(i))
print('Camera entry, axial keys, vertical collar entry, tray and board approach from rear')
for name in ['Camera3','Autofocus','LensTube','Glass','Socket']:
    trial(sweep(dev[name],1,83),'Head',mech[key('09')],name)
for name in [k for k in mech if k.startswith('05')]:
    for j in ['01','04']:
        for i in range(0,61):trial(mech[name].translate((0,i,0)),j,mech[key(j)],'key')
for i in range(40):
    trial(mech[key('04')].translate((0,0,i)), '01',mech[key('01')],'collar')
for i in range(16):
    trial(mech[key('02')].translate((0,i,0)), '01',mech[key('01')],'back')
for n in ['Pi3','HATheader','PIM672','Network','USB0','USB1','PowerPlug','PicoBladeSpeaker']:
    for i in range(14):trial(dev[n].translate((0,i,0)),'tray',mech[key('02')],n)
print('Drawer insertion from open back with cell and loops, before plugging in the supply')
for k in [key('06'),'A1653']+[n for n in dev if n.startswith('Tie')]:
    a={**mech,**dev}[k]
    for j in range(0,67):
        trial(a.translate((0,j,0)),'01',mech[key('01')],'slide '+k)
print('Open bench fit only. 66 x 56 board, provisional 28 height, no cables. Check +/- 5 mm lateral adjustment.')
for dx in [-5,0,5]:
    unit=box([-22+dx,-4,159.7],[66,56,28])
    for k,v in {**mech,**{k:v for k,v in dev.items() if hw[k]['group'] in ['Eye','Deck','Cable']}}.items():
        trial(sweep(unit,2,65),k,v,'load trial')
for k,v in {**mech,**{k:v for k,v in dev.items() if hw[k]['group']!='Projector'}}.items():trial(parts[key('14')],k,v,'travel')
print('Nominal optical clearance for a 9 mm lens. Check on an open bench before use.')
beam=(box([-40,-32,155],[9,.02,9])+box([-40,-45,155],[24,.02,18])).hull()
for k,v in mech.items():trial(beam,k,v,'projection path')
print('Motor insertion from rear, then slide 11 mm outward. Shaft, case and encoder tested separately.')
for j,d in [(1,'L'),(-1,'R')]:
    for k in ['Shaft','MotorShell','Bearing','Reduction','EncoderPCB','EncoderBoss','EncoderJack','LeadPlug','Magnet','Hall']:
        for n,v in dev.items():
            if not n.startswith(k+d):continue
            trial(sweep(v.translate((-11*j,0,0)),1,70),'01',mech[key('01')],'enter '+n)
            trial(sweep(v,0,-11*j),'01',mech[key('01')],'seat '+n)
    for z in (22.5,31.5):
        trial(cylinder((j*76,-12.6,z),1.8,64,'X'),'01',mech[key('01')],'M1.6 shaft')
    for h in ('15','16'):
        wheel=mech[next(k for k in mech if k.startswith(h) and k.endswith('_'+d))]
        trial(sweep(wheel,0,24*j),'01',mech[key('01')],'wheel entry')
        # Rotate the wheels over one turn at 5 degree intervals. No wire slack is presumed here.
        for i in range(0,360,5):
            w=wheel.translate((0,12.6,-27)).rotate((i,0,0)).translate((0,-12.6,27))
            trial(w,'01',mech[key('01')],'rotation')
            for label in ['MotorBolt'+d+'22','MotorBolt'+d+'31','BankUSB']:
                trial(w,label,dev[label],'rotation')
        drill=cylinder((j*47.58,8,27),1.45,18,'Y')
        trial(drill,'access',wheel,'radial hub tool '+d)
print("FIT0483 full 30.5 x 14.5 x 12.1 mm envelope. Nominal 19 mm gap between encoder backs.")
for j,d in [(1,'L'),(-1,'R')]:
    case=box((24.75*j,-10.35,27),(30.5,14.5,12.1))
    trial(sweep(case.translate((-11*j,0,0)),1,70),'01',mech[key('01')],'rear envelope '+d)
    trial(sweep(case,0,-11*j),'01',mech[key('01')],'lateral envelope '+d)
    trial(sweep(dev['Shaft'+d],0,j),'rim',mech['15_Rim_'+d],'9 and 10 mm shaft '+d)
    trial(sweep(dev['Shaft'+d],0,j),'lock',dev['HubLock'+d],'9 and 10 mm shaft '+d)
    for n,v in dev.items():
        if hw[n]['group']=='Drive'+d and not n.startswith('Hub') or n=='LeadPlug'+d:
            trial(v,key('21'),parts[key('21')] if d=='L' else parts[key('21')].mirror((1,0,0)),'bench '+n)
    for role in ('15_Rim_','16_Tyre_','17_Hub_ring_'):
        trial(mech[role+d],key('21'),parts[key('21')] if d=='L' else parts[key('21')].mirror((1,0,0)),'bench '+role+d)
    assert all('Harness'+d+'_H'+str(i)+'_M'+str(k) in dev for i,k in enumerate([1,6,2,3,4,5],1))
for z in (22.5,31.5):
    trial(cylinder((76,-12.6,z),1.8,64,'X'),'21',parts[key('21')],'bench driver')
trial(sweep(box((38,30,41),(8,5,4)),1,34),'02',mech[key('02')],'one loose plug at a time')
print('Trial fixture, wheel, shaft depths, tray plug and six paths per side checked.')
print('Rounded proxies, wire paths and sample angles do not prove dynamic, thermal, electrical or optical performance.')
print('Simple camera insertion tests use a straight path without flex or keepers.')
print('Exclusions: intended tire stretch, internal details within non-drive device groups, printed tolerance, tape, tool handles and flex mechanics.')
print('Errors:',len(errors))
assert not errors
