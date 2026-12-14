"""Reference-only solids for the Pi 3 B+ and PIM672 mobile stack and stationary TI trial. Millimetres."""
from postie import *
stocks={}
def put(n,shape,color,group):
    assert shape.isValid(),n
    stocks[n]=(shape,color,group)
def hole(s,x,y,z,r):return s.cut(cyl(x,y,z,r,9))
def cub(n,sz,pos,c,g,rad=0):put(n,b(*pos,*sz,rad),c,g)
green='08705F';carbon='24232A';steel='999D9F';gold='CCA552';white='F7E7C9'
pi=b(0,47.3,56,56,1.6,85,3)
for x in [-24.5,24.5]:
    for z in [37,95]:pi=hole(pi,x,47.3,z,1.375)
put('Pi3',pi,green,'Pi')
cub('Network',(16,13.5,20),(17.3,54.85,21.5),steel,'Pi',.55)
for i,x in enumerate((-19, -1)):cub('USB'+str(i),(15.7,16,17),(x,56.1,20),steel,'Pi',.6)
# Board top at Y=48.10. Account for the 40-way header base and 2 x 8.50 risers.
cub('PiGPIO',(5,2.5,51),(-24.5,49.35,66),carbon,'Pi')
for i in range(2):
    cub('Riser'+str(i+1),(5,8.5,51.5),(-24.5,54.85+i*8.5,66),'414E5A' if i else '233445','HAT')

cub('MicroUSB',(6,3.5,8),(25.5,49.85,87.9),steel,'Pi')
cub('HDMI',(12,6.5,15),(22.5,51.35,66.5),steel,'Pi')
cub('CSI',(22.8,5.5,3.1),(16.45,50.85,53.5),white,'Pi')
cub('CPU',(15,2,15),(-8.5,49.1,71),steel,'Pi')
cub('SD',(11,1.3,13),(0,45.85,93.8),'AA3524','Pi')
# Nominal HAT PCB underside at Y=74.2. Mate height is an assumption to check in hand.
# Board and underside AUDIO jack placement estimated from Pimoroni top and bottom images.
hat=b(-12.75,75,66,30.5,1.6,65,2.4)
for x in (-24.5,-1.5):
    for z in (37,95):hat=hole(hat,x,75,z,1.45)
for i in range(20):
    for j in [-1,1]:hat=hole(hat,-24.5+j*1.27,75,41.87+i*2.54,.55)
put('PIM672',hat,carbon,'HAT')
cub('HATheader',(5,6.6,51),(-24.5,70.9,66),carbon,'HAT')
for i in range(20):
    for j in [-1,1]:
        put('Pin%d_%d'%(i,j),drill(cyl(-24.5+j*1.27,75.87,41.87+i*2.54,.91,.14),cyl(-24.5+j*1.27,75.87,41.87+i*2.54,.55,.3)),gold,'HAT')
for i,z in enumerate((88,78)):cub('Motor'+str(i),(4.25,2.9,8),(.375,77.25,z),white,'HAT')
cub('MotorABcontacts',(7,6,10),(-2,71.2,83),carbon,'HAT')
for i,z in enumerate((66,49)):
    cub('Bank'+str(i),(8,2.6,11),(-3.5,77.1,z),steel,'HAT')
    for j in range(4):
        cub('Led%d_%d'%(i,j),(2.4,1.2,2.2),(-10,76.4,z+(j-1.5)*2.54),white,'HAT')
        for k in range(3):
            cub('IO%d_%d_%d'%(i,j,k),(.67,5,.67),(-6+k*2.54,80.9,z+(j-1.5)*2.54),gold,'HAT')
# J3 opens down toward the Pi USB housings. The speaker must connect BEFORE seating the HAT.
cub('SPKplug',(6.4,3.6,5),(-8.5,72.4,36),white,'HAT')
cub('AudioMate',(5.6,3.3,5.6),(-8.5,72.4,30.7),'F2D9A9','Voice')
cub('PowerPlug',(28,8,12),(43,50.45,87.9),carbon,'Cable',2)
cub('PicoBladeSpeaker',(20,5,30),(-41,55.55,63),carbon,'Voice',8.2)
cub('Diaphragm',(15,0.6,25),(-41,58.35,63),'504B50','Voice',7)

cub('Camera3',(25,1.12,23.86),(41,-30.44,152.53),green,'Eye',1)
cub('Autofocus',(10.8,6,10.8),(41,-34,155),carbon,'Eye',1)
put('LensTube',cyl(41,-39.1,155,5.25,4.2),carbon,'Eye')
put('Glass',cyl(41,-41.3,155,3.6,.2),'26384C','Eye')
cub('Socket',(19.4,4.5,6.5),(41,-27.6,144),white,'Eye')
# TI 160CP trial. Plan view from TI. Height, lens axis and locations are placeholders.
g='Projector'
put('TI_base',b(-22,-4,147.7,66,56,4,1.5,'Z'),carbon,g)
put('TI_formatter',b(-22,-4,168.1,66,56,1.6,1.5,'Z'),'AE2B2C',g)
for j in (-1,1):
    for k in (-1,1):
        put('Pillar%d_%d'%(j,k),cyl(-22+j*29,-4+k*24,158.5,1.75,17.6,'Z'),steel,g)
put('LightEngine',b(-34,-13,157.8,29,36,16.2,1.6),carbon,g)
put('OpticalBarrel',cyl(-40,-31,155,5.3,2),steel,g)
put('OutputLens',cyl(-40,-32,155,4.5,.18),'1E3E54',g)
for i,(x,y) in enumerate([(-31,5),(-11,-15),(-10,5),(-39,-19)]):
    put('Package%d'%i,b(x,y,170,11,11,2.2,.5,'Z'),carbon,g)
cub('USB_C_reference',(8,9,4.8),(-14,19,171.3),steel,g,.5)
cub('SD_reference',(14,12,2),(-37,17,169.9),steel,g,.4)
# Rear-loaded power. Fully folded donor, USB-C end to right.
bank=b(0,2.6,73.6,77,37,25,8,'X')
put('A1653',rim(rim(bank,.8,'<X'),.8,'>X'),'353950','Battery')
cub('BankUSB',(26,11,7),(51.8,2.6,74.3),carbon,'Power',1.4)
for x in (-17,29):
    for y in (-16.86,22.18):
        cub('TieSide%d_%d'%(x,y),(4.8,1.12,29.8),(x,y,72.4),'9F9B8E','Ties',.4)
    for z in (57.7,86.9):
        cub('TieBack%d_%d'%(x,z),(4.8,40,1.1),(x,2.66,z),'9F9B8E','Ties',.3)
for j in (-1,1):
    g='DriveL' if j==1 else 'DriveR'
    d='L' if j==1 else 'R'
    # Gear face at |x| = 40. Flat at +Y. Motor goes in from behind.
    metal=b(35.5,-12.6,27,9,10,12,.5,'X')
    for z in (22.5,31.5):
        metal=drill(metal,cyl(39.6,-12.6,z,.835,3,'X'))
        bolt=merge(cyl(40.7,-12.6,z,.78,3,'X'),cyl(42.84,-12.6,z,1.6,1.28,'X'))
        put('MotorBolt'+d+str(int(z)),side(bolt,j),steel,g)
    put('Reduction'+d,side(metal,j),'D49F4A',g)
    # DFRobot FIT0483. X = 40 face, 31 gearbox end, 9.5 rear encoder end.
    # Length 30.5 behind face. Connector faces rear on both sides.
    put('MotorShell'+d,side(b(23.5,-12.6,27,15,10,12,4.75,'X'),j),steel,g)
    put('EncoderPCB'+d,side(b(15.5,-10.35,27,1,14.5,12,.55,'X'),j),'157365',g)
    put('Magnet'+d,cyl(j*11.62,-12.6,27,4.3,4.24,'X'),'26222D',g)
    put('EncoderBoss'+d,cyl(j*14.36,-12.6,27,1.15,1.24,'X'),gold,g)
    for sign in (-1,1):
        put('Hall'+d+('Up' if sign>0 else 'Down'),side(b(14.39,-12.6,27+3.9,1.2,3,1.7,.2,'X') if sign>0 else b(14.39,-12.6,27-3.9,1.2,3,1.7,.2,'X'),j),carbon,g)
    put('EncoderJack'+d,side(b(13.07,-5.3,27,3.85,4.4,11,.38),j),white,g)
    put('LeadPlug'+d,side(b(13.07,-.55,27,3.62,5.1,10.3,.22),j),'D8CEB6','Wires')
    put('HATplug'+d,b(4.95,77.25,83+j*5,4.9,2.8,9,.38,'X'),white,'Wires')
    put('Bearing'+d,drill(cyl(40.35*j,-12.6,27,2,.7,'X'),cyl(40.35*j,-12.6,27,1.53,1,'X')),steel,g)
    shaft=drill(cyl(44.5,-12.6,27,1.5,9,'X'),b(45,-8.6,27,10.1,6,6))
    put('Shaft'+d,side(shaft,j),steel,g)
    lock=merge(cyl(47.58,-6.8375,27,1.094,9.525),cyl(47.58,-1.225,27,2.19,1.7))
    nut=cq.Workplane('XZ',origin=(47.58,-5.8,27)).polygon(6,5.658).extrude(2).val()
    nut=nut.rotate((47.58,0,27),(47.58,1,27),0).cut(cyl(47.58,-6,27,1.105,6))
    put('HubLock'+d,side(lock,j),steel,g)
    put('HubNut'+d,side(nut,j),'BC8A44',g)
# 952 nominal housing. Screw heads are recessed into the moulded ear cutouts.
cup=cyl(0,27,9,7.6,9,'Z')
ball=cq.Workplane('XY').sphere(6.35).val().translate((0,27,6.35))
for j in (-1,1):
    x=7.35*j
    cup=merge(cup,cyl(x,27,12.45,2.8,2.1,'Z'))
    cup=drill(cup,cyl(x,27,8,1.18,19,'Z'),cyl(x,27,7.9,2.4,7,'Z'))
    put('FootBolt'+str(j),merge(cyl(x,27,16.955,1.09,11.11,'Z'),cyl(x,27,10.53,2.15,1.74,'Z')),steel,'Caster')
    nut=cq.Workplane('XY',origin=(x,27,17.3)).polygon(6,5.65).extrude(2).val().cut(cyl(x,27,18,1.12,5,'Z'))
    put('FootNut'+str(j),nut,'B99D63','Caster')
put('Housing',drill(cup,cyl(0,27,6,6.52,13.8,'Z')),carbon,'Caster')
put('Roller',ball,'F2EBDE','Caster')
# The flex is an illustrative centerline. Leave slack for a real relaxed curve.
def cable_path():
    pts=[(41,-27.6,140.75)]
    for a in np.linspace(0,pi2,19):pts.append((41,-16-11.6*cos(a),140-11.6*sin(a)))
    for a in np.linspace(0,1,25)[1:]:pts.append((41,-16+a*106,128.4))
    for a in np.linspace(0,pi2,23)[1:]:pts.append((41,90+32*sin(a),96.4+32*cos(a)))
    for a in np.linspace(0,1,40)[1:]:pts.append((41-24.55*(.5-.5*cos(a*2*pi2)),122,96.4-28*a))
    for a in np.linspace(0,pi2,24)[1:]:pts.append((16.45,107+15*cos(a),68.4-15*sin(a)))
    return np.array(pts+[(16.45,53.6,53.4)])
pi2=math.pi/2
points=cable_path()
def meshRibbon():
    vs=[];fs=[]
    for i,p in enumerate(points):
        t=points[min(i+1,len(points)-1)]-points[max(0,i-1)]
        d=np.cross(t,[1.,0,0]);d=d/np.linalg.norm(d)
        for u,v in [(-8,.14),(8,.14),(8,-.14),(-8,-.14)]:vs.append(p+d*v+np.array([u,0,0]))
        if i:
            for k in range(4):
                a=(i-1)*4+k;b0=(i-1)*4+(k+1)%4
                fs.extend([(a,b0,b0+4),(a,b0+4,a+4)])
    n=len(vs)-4;fs.extend([(0,1,2),(2,3,0),(n,n+1,n+2),(n+2,n+3,n)])
    m=tm.Trimesh(np.array(vs),np.array(fs));m.fix_normals();assert m.is_volume
    return m
fast=[]
def screw(x,y,z,depth,group,axis='Y'):
    # Bearing plane and nut contact face. Hex across flats modeled at 4.90.
    j=len(fast)+1
    bolt=merge(cyl(0,-4.7625,0,1.094,9.525),cyl(0,.85,0,2.19,1.7))
    nut=cq.Workplane('XZ',origin=(0,-depth,0)).polygon(6,5.658).extrude(2).val().cut(cyl(0,-depth-1,0,1.105,4))
    if group=='Eye':nut=nut.rotate((0,0,0),(0,1,0),90)
    if axis in ('Z','Down'):
        bolt=bolt.rotate((0,0,0),(1,0,0),90 if axis=='Down' else -90)
        nut=nut.rotate((0,0,0),(1,0,0),90 if axis=='Down' else -90)
    fast.append(dict(x=x,y=y,z=z,d=depth,axis=axis,g=group))
    put('Screw%02d'%j,bolt.translate((x,y,z)),steel,group)
    put('Nut%02d'%j,nut.translate((x,y,z)),'B99D63',group)
for x in (-46,46):
    for z in (28,90):screw(x,43.2,z,6,'Mount')
for x in (-24.5,24.5):
    for z in (37,95):screw(x,48.1,z,5.65,'Pi')
for x in (24,58):screw(x,-26.7,152.5,6.05,'Eye')
for x in (-5,5):screw(x,-1,114.8,6.2,'Neck','Z')
for x in (-50,13):screw(x,0,143.3,6,'Deck','Down')
if __name__=='__main__':
    data={}
    assembly=cq.Assembly(name='Postie_reference_hardware')
    scene=tm.Scene()
    fixture=cq.Assembly(name='Single_test')
    bench()
    fixture.add(parts['21_Motor_test_stand'],name='Clamp_down_stand',color=cq.Color('tomato'))
    def output(n,m,col,g):
        m.update_faces(m.nondegenerate_faces(height=1e-6));m.remove_unreferenced_vertices()
        assert m.is_volume,n
        data[n]=dict(color=col,group=g)
        m.visual.face_colors=list(bytes.fromhex(col))+[255]
        m.apply_scale(.001);m.apply_transform(tm.transformations.rotation_matrix(-math.pi/2,[1,0,0]))
        scene.add_geometry(m,geom_name=n,node_name=n)
    for n,(obj,c,g) in stocks.items():
        assembly.add(obj,name=n,color=cq.Color(*[(v/255)**2.2 for v in bytes.fromhex(c)]))
        if g=='DriveL' and not n.startswith('Hub') or n=='LeadPlugL':
            fixture.add(obj,name=n,color=cq.Color(*[(v/255.)**2.2 for v in bytes.fromhex(c)]))
        v,f=obj.tessellate(.025,.13)
        output(n,tm.Trimesh(np.array([a.toTuple() for a in v]),np.array(f)),c,g)
    output('Ribbon',meshRibbon(),'E9A54B','Cable')
    def route(n,g,pts,r,c):
        for j in range(len(pts)-1):
            output(n+str(j),tm.creation.cylinder(r,segment=pts[j:j+2]),c,g)
    route('USBC','Power',[(64.5,2.6,74.3),(80,6,73),(85,22,81),(81,43,88),(70,50,88),(57,50,88)],2,'494459')
    # Six PTFE/PVC conductors per wheel. Names show the electrical map, not colors.
    # Route splice joints separately in the cavity. Both SH ends pass the tray one at a time.
    def wire(points,r=.46):
        pt=np.array(points,float);step=np.diff(pt,axis=0)
        step/=np.linalg.norm(step,axis=1)[:,None]
        tangent=np.vstack([step[0],step[:-1]+step[1:],step[-1]])
        vs=[];fs=[];axis=np.array([1.,0.,0.])
        for idx,w in enumerate(tangent):
            w=w/np.linalg.norm(w)
            v=np.cross(w,axis);v=v/np.linalg.norm(v)
            axis=np.cross(v,w)
            for k in range(10):
                a=k*math.pi*.2;vs.append(pt[idx]+r*(axis*cos(a)+v*sin(a)))
                if idx:
                    u=(idx-1)*10+k;h=(idx-1)*10+(k+1)%10
                    fs.extend([[u,h,h+10],[u,h+10,u+10]])
        end=len(vs)-10
        for k in range(1,9):fs.extend([[0,k+1,k],[end,end+k,end+k+1]])
        m=tm.Trimesh(np.array(vs),np.array(fs));m.fix_normals();return m
    for j,d in [(1,'L'),(-1,'R')]:
        for i,k in enumerate([1,6,2,3,4,5]):
            # Color key by HAT pin order. Adapter reorders the six circuits.
            dz=2.5-i
            u=27+(k-3.5)*j*1.45
            x=38+j*3.05
            z=41+dz*1.27
            zz=83+j*5+dz
            # Fan out sideways before changing order. Separate bends at the tray.
            mx=13.07*j
            p=[(mx,2,u),(mx,3,u),(mx+1.62*dz,7,u),(mx+1.62*dz,13,30+dz*1.6),
               (mx,16,30+dz*1.6),((x+mx)/2,21,34+dz*1.6),(x-4,26,38+dz*1.55),
               (x,31,z),(x,48,z),(x,54-dz*.6,z),(x-2+dz*.7,61-dz*.9,45+dz*1.3),
               (x-1+dz*1.1,66+j*1.8,52+dz*1.3),(31+j*4+dz*1.35,67+j*2,60+dz*1.2),
               (21+j*3+dz*1.35,78+j*2,zz-7),(19+j*1.9+dz,79+j,zz-2+dz*.27),
               (12.75,77.85,zz+dz*.29),(11,77.25,zz),(7.4,77.25,zz)]
            output('Harness'+d+'_H'+str(i+1)+'_M'+str(k),wire(p),['D04439','643884','ED991D','147B6C','267CD0','252733'][i],'Wires')
    fixture.export(str(root/'CAD/One motor bench.step'))
    # Leave service slack. The stock 30 mm lead needs two insulated extensions.
    for i in [0,1]:
        j=i-.5
        pp=[(-8.5+j*1.25,72.4,27.9),(-8.5+j*1.25,72.4,24),
            (-11+j*1.3,72.4+j*1.45,21.5),(-24,72+j*1.45,21.5),
            (-32,69+j*1.45,24),(-37,63+j*1.45,31),
            (-41+j*1.4,58+j*1.45,40),(-41+j*1.4,56,45),(-41+j*1.4,56,48)]
        output('AudioPair'+str(i),wire(pp,.44),'C9362C' if i else '302D31','Cable')
    print('Audio routing length per lead',np.linalg.norm(np.diff(np.array(pp),axis=0),axis=1).sum())
    scene.export(root/'Preview/Hardware.glb')
    (root/'Checks/devices.json').write_text(json.dumps(data,indent=2))
    (root/'Checks/fasteners.json').write_text(json.dumps(fast,indent=2))
    assembly.export(str(root/'CAD/Hardware reference.step'))
    print('Hardware solids',len(stocks),'cable centerline mm',sum(np.linalg.norm(np.diff(points,axis=0),axis=1)))