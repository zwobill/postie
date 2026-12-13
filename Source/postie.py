"""Postie 44B.15. Twin gearmotors with removable TI evaluation module. Coordinates in mm. +Y rear, +Z up."""
from pathlib import Path
import cadquery as cq, math,os,json,sys
from math import pi,sin,cos,sqrt
import trimesh as tm
import numpy as np
root=Path(__file__).resolve().parents[1]
for directory in ['STL','CAD','Checks','Preview','Plates']:(root/directory).mkdir(exist_ok=True)
parts={};spec={};layout={};MARGIN=float(os.getenv('D_OFFSET','0.10'))
def b(x,y,z,w,d,h,r=0,axis='Y'):
    f=cq.Workplane().box(w,d,h)
    if r:f=f.edges('|'+axis).fillet(r)
    return f.val().translate((x,y,z))
def cyl(x,y,z,r,length,axis='Y'):
    a=cq.Vector(*{'X':(1,0,0),'Y':(0,1,0),'Z':(0,0,1)}[axis])
    return cq.Solid.makeCylinder(r,length,cq.Vector(x,y,z)-a*(length/2),a)
def rim(s,v,sel):
    return cq.Workplane(obj=s).faces(sel).edges().fillet(v).val()
def cham(s,v,sel):
    return cq.Workplane(obj=s).faces(sel).edges().chamfer(v).val()
def merge(s,*g):return s.fuse(*g).clean()
def drill(s,*tools):return s.cut(*tools).clean()
def side(s,k):return s if k==1 else s.mirror('YZ')
def add(n,m,plate,down='-Y',color='linen',qty=1):
    a=m.Solids()
    assert len(a)==1 and a[0].isValid(),(n,len(a),'bad CAD')
    m=a[0]
    parts[n]=m
    spec[n]=dict(plate=plate,down=down,color=color,qty=qty)
    print(n,round(m.Volume()/1000,2),flush=True)
def env(n,x,y,z,w,d,h):
    layout[n]=dict(c=(x,y,z),size=(w,d,h))
# Torso. Straight flats on bed, rear entry +Y.
def torso():
    out=rim(b(0,-3.25,56,108,86.5,96,18.5),3.8,'<Y')
    inner=b(0,1.25,56,102.4,89.5,90.4,15.7)
    for j in [-1,1]:
        inner=drill(inner,cyl(51*j,-12.6,27,32,22,'X'))
    body=drill(out,inner)
    # Solid shelves integrated into wheel returns. Locator rails supported along the sidewall.

    for j in [-1,1]:
        body=drill(body,cyl(53*j,-12.6,27,29.5,21.6,'X'),cyl(41*j,-12.6,27,2.42,10,'X'),*[cyl(41*j,-12.6,z,1.0,10,'X') for z in (22.5,31.5)])
        for z in (28,90):
            body=merge(body,b(j*47,35, z,14,10,10,2))
            x=j*46
            body=drill(body,cyl(x,36,z,1.44,13),b(j*42.8,35.75,z,12.6,2.9,5.46))
        body=drill(body,b(j*12,-1,103,7.72,19.8,9,.55,'Z'))
    # Side ports for a folded A1653. Long straight ledges support the power drawer.
    body=drill(body,b(52,2,73.7,14,43,28.0,2.8,'X'))
    for j in [-1,1]:
        body=merge(body,b(47*j,1.7,57.0,9.6,76.6,3.0),b(47*j,-22,59,9.6,3,6))
    # Recessed 952 base, no spacer. Insert both supplied screws through ears.
    body=merge(body,b(0,27,13.4,30,24,7.8,4,'Z'))
    body=drill(body,b(0,27,8.5,25,19,10,4,'Z'),*[cyl(x,27,15,1.32,10,'Z') for x in (-7.35,7.35)])
    body=drill(body,b(0,9.9,60.75,101.7,60.9,4.5))
    add('01_Body',body,1)
    # Rear-loaded shelf. Strap battery before insertion. Fold connector in.
    tray=b(0,9.7,58.5,100,59.6,2.6,2,'Z')
    # Front and back lips. Two slots to anchor each retention loop.
    for y in (-18.95,24.4):
        tray=merge(tray,b(0,y,62,82,2,5.8,0.8))
    tray=merge(tray,b(-40.45,2.7,62.4,2.4,39,6.4,.8))
    for x in (-17,29):
        for y in (-16.86,22.18):tray=drill(tray,b(x,y,58,6.8,2,6))
    for x in (-31,-5,6,17,34):tray=drill(tray,b(x,2.6,58,5.5,26,8,2.6,'Z'))
    for j in [-1,1]:tray=merge(tray,b(j*40.45,-8,61.6,3.5,8,4.6,.9))
    add('06_Battery_drawer',tray.translate((0,0,1.3)),2,'-Z')

    # Removable open electronics back with integrated feet. Flat front on the bed.
    back=b(0,41.6,56,107.6,3.2,95.6,18.3)
    for j in (-1,1):

        for z in (28,90):back=drill(back,cyl(46*j,42,z,1.46,10))
    # Pi oriented with USB banks down, GPIO at -X, micro-USB at +X.
    # Local X = 28 - yPi and Z = 98.5 - xPi. Nut AF 5.3 mm.
    for x in [-24.5,24.5]:
        for z in [37,95]:
            back=merge(back,cyl(x,44.65,z,3.35,3.7))
            trap=cq.Workplane("XZ",origin=(x,42.45,z)).polygon(6,6.18).extrude(4).val()
            back=drill(back,cyl(x,43,z,1.39,11),trap)
    for x in range(-15,16,6):
        for z in (32,74):back=drill(back,b(x,42,z,3.6,9,31,1.76))
    for x in (36,43):
        for z in [48,68]:back=drill(back,b(x,42,z,4,9,14,1.9))
    # Speaker with extended leads. Tape only the rim and leave the ports open.
    back=merge(back,b(-41,47.8,63,21.8,10,33,3))
    for x in [-46,-41,-36]:
        back=drill(back,b(x,47,63,2.5,22,21,1.24))
    # Motor wire exit below the shelf, beside the computer.
    back=drill(back,b(38,42,41,14,12,10,3))
    add('02_Computer_tray',back,2,'-Y')
    env('Pi 3 B plus',0,47.3,56,56,1.6,85)
    env('Inventor HAT Mini',-12.75,75.5,66,30.5,15.8,65)
    env('GPIO riser pair',-24.5,59.1,66,5,17,51.5)
    env('AUDIO mate',-8.5,72.4,30.7,5.6,3.3,5.6)
    env('Speaker',-41,55.55,63,20,5,30)
    env('USB and Ethernet',0,56.1,19.45,55,16,16.1)
    env('Micro USB plug',44,50.2,87.9,35,9,13)
    env('CSI connector',16,51,53.5,23,5.8,3.5)
    # FP-7516 tail to +X. The active area is offset toward -X by 2.75.
    face=rim(b(0,-48.6,58,94,4.2,79,16),1.8,'<Y')
    face=drill(face,b(2.75,-46.4,58,71.6,3.4,47,1), b(0,-49,58,58.4,9,39.4,1.7),b(39,-46.7,58,7.8,3.4,24,1))
    # Decorative line embossed into the external bezel.
    groove=b(0,-50.7,58,86,1.2,71,13).cut(b(0,-50.7,58,83.6,3,68.6,11.8))
    face=drill(face,groove)
    add('03_Display_bezel',face,3,'-Y')


def neck():
    # Print on top face. Two keys retain the rectangular legs beneath the roof.
    col=cyl(0,-1,111,20.8,14,'Z')
    for x in [-12,12]:
        col=merge(col,b(x,-1,97.55,7,19,13.5,1,'Z'))
        col=drill(col,b(x,-1,98.6,5.2,26,4.6,.55,'Y'))
        k=merge(b(x,-1,98.6,4.5,34,3.95,.52),b(x,17,98.6,9,3.2,3.95,.7))
        add('05_Key_'+('L' if x>0 else 'R'),k,4,'-Z','poppy')
    for x in (-5,5):
        col=drill(col,cyl(x,-1,111,1.42,19,'Z'),cyl(x,-1,109,3.38,11.6,'Z'))
    add('04_Fixed_collar',col,4,'+Z')

def head():
    h=rim(b(0,-3,152,134,78,68,23.5),4.2,'<Y')
    h=drill(h,b(0,1,152,128,80,62,20.5))
    h=drill(h,b(0,6,184,160,83,87))
    h=drill(h,cyl(41,-41,155,9.15,14),cyl(-40,-41,155,16,12))
    for x in (-5,5):h=drill(h,cyl(x,-1,119,1.44,12,'Z'))
    for j in (-1,1):
        x=41+17*j
        h=merge(h,b(x,-34.8,152.5,7.8,10.4,11,1),b(41+11.98*j,-35.3,152.5,2.56,8.6,23,1.1),
            b(41+11.98*j,-34.55,139.6,2.5,11.7,1.6,.45))
        h=drill(h,cyl(x,-34.7,152.5,1.38,11.2),b(x,-34.2,155.8,5.46,2.9,13))
    for R,n in ((11.8,11),(15.1,13)):
        for i in range(n):
            a=.77*(i*2/(n-1)-1)
            h=drill(h,cyl(R*sin(a),-41,146.5-R*cos(a),.88,11))
    # Open slide supports with a removable gauge platform. Access collar bolts before platform.
    for x in (-50,13):
        h=merge(h,b(x,-2,130,4.5,75,21),b(x,-2,139.25,7,75,2.5))
        for y in (-14,17):
            h=drill(h,b(x,y,132,12,17,10,3,'X'))

    for j,d in [(1,'L'),(-1,'R')]:
        clip=drill(b(41+15.35*j,-28.15,152.5,9.8,2.9,9,1.5),cyl(41+17*j,-28,152.5,1.41,7))
        add('08_Camera_keeper_'+d,clip,4,'-Y','slate')
    platform=b(-20,-2,143.1,83,66,5.2,2,'Z')
    for x in [-39,-30,-21,-12,-3,5]:
        platform=drill(platform,b(x,-2,143.1,5,51,9,2.4,'Z'))
    for x in (-50,13):
        h=merge(h,b(x,0,135.6,8.6,10,9.8,.65,'Z'))
        h=drill(h,cyl(x,0,137,1.46,12,'Z'),b(x,0,135.85,12,5.46,2.9))
        platform=drill(platform,cyl(x,0,143.1,1.45,12,'Z'),cyl(x,0,145.6,3.18,4.6,'Z'))
    add('09_Optical_head',h,5)
    add('10_Module_deck',platform,9,'-Z')
def heart(x,y,z):
    # A rounded heart badge with two lobes and a softly blunted point
    p=cq.Workplane('XZ',origin=(x,y,z)).moveTo(0,3).threePointArc((5,4.1),(5,0)).lineTo(.65,-4.7).threePointArc((0,-4.98),(-.65,-4.7)).lineTo(-5,0).threePointArc((-5,4.1),(0,3)).close().extrude(1.4).val()
    return rim(p,.43,'<Y')
def decoration():
    # Mittens bridge the aesthetic reveal without a screw or a moving stalk.
    # Front against the outside of the bezel. The strap-like return bonds to its side.
    outline=[(37,80),(34.5,82),(34,85),(35.4,87.5),(38,88),(40.5,86.9),(41,91),(43.7,95),(48,96.5),(53,96.1),(56.7,93.9),(59,90),(59.5,84),(59.7,79),(61,75),(63,71),(63.5,66.5),(61.6,63),(57.7,61.3),(53,61.9),(49,65),(46.4,70),(43.2,75.5)]
    hand=cq.Workplane('XZ',origin=(0,-50.7,0)).spline(outline,periodic=True).close().extrude(6.6).val()
    hand=rim(hand,2.55,'<Y')
    # Large integrated bonding pad stays clear of body and bezel edge
    hand=merge(hand,b(53.3,-48.95,78,10.4,4.5,16,3))
    badge=heart(49.8,-57.3,86.2)
    for j,t in [(1,'L'),(-1,'R')]:
        add('11_Mitten_'+t,side(hand,j),6,'-Y','poppy')
        add('12_Heart_'+t,side(badge,j),3,'+Y')

    for x,n,r,zc in [(41,'Camera',8.8,155),(-40,'Projector',15.6,155)]:
        iris=rim(b(x,-43.3,154.5,38,2.6,41,18.4),1.15,'<Y')
        iris=drill(iris,cyl(x,-43.5,zc,r,10))
        add('13_'+n+'_eye',iris,7,'+Y','graphite')
def D(offset,h,z):
    return cyl(0,0,z,1.5+offset,h,'Z').cut(b(0,4+offset,z,10,6,h+2))
def tire():
    # Radial section. Narrow compliant interference and a centering bead.
    p=[(21.95,0),(25.1,0),(26.45,1.35),(27,3),(27,12.8),(26.45,14.45),(25.1,15.8),(21.95,15.8),(21.45,15.3),(21.45,9.6),(22.65,8.4),(22.65,7.4),(21.45,6.2),(21.45,.5)]
    a=cq.Workplane('XZ').polyline(p).close().revolve().val()
    return drill(a,*[cyl(27.32*cos(pi*(i+.5)/20),27.32*sin(pi*(i+.5)/20),7.9,1.0,24,'Z') for i in range(40)])
def wheel(delta):
    p=[(0,0),(21.3,0),(21.6,.3),(21.6,6.4),(22.6,7.4),(22.6,8.4),(21.6,9.4),(21.6,15.5),(21.3,15.8),(19,15.8),(19,2.6),(5.7,2.6),(5.7,15.8),(2.58,15.8),(2.58,18.1),(0,18.1)]
    a=cq.Workplane('XZ').polyline(p).close().revolve().val()
    a=merge(a,*[b(12,0,8.4,14.4,2.35,12.8).rotate((0,0,0),(0,0,1),i*60) for i in range(6)])
    # Captive #2-56 radial lock bears on shaft flat. Access under the tyre.
    a=merge(a,b(0,5.5,12.1,7.9,9.6,7.4,.65,'Z'))
    a=drill(a,D(delta,12,15),b(0,5.85,14.5,5.46,2.9,8.5),
        cyl(0,6.5,13.32,1.42,12),cyl(0,19,13.32,2.75,16.8))

    return a
def wheel_pos(sh,j):
    return sh.rotate((0,0,0),(0,1,0),-90*j).translate((60.9*j,-12.6,27))
def wheels():
    a=wheel(MARGIN);t=drill(tire(),cyl(0,24,13.32,1.95,12))
    for j,q in [(1,'L'),(-1,'R')]:
        add('15_Rim_'+q,wheel_pos(a,j),3,'+X' if j==1 else '-X')
        add('16_Tyre_'+q,wheel_pos(t,j),8,'+X' if j==1 else '-X','rubber')
        cap=rim(cyl(j*61.75,-12.6,27,15.6,1.7,'X'),.72,'>X' if j==1 else '<X')
        cap=drill(cap,cyl(j*61.75,-12.6,27,7.8,8,'X'),*[cyl(j*61.75,-12.6+v,27+z,r,8,'X') for v,z,r in [(0,11.8,1.3),(4,11.25,1.0),(7.3,9.3,.8)]])
        add('17_Hub_ring_'+q,cap,6,'-X' if j==1 else '+X','poppy')

def tests():
    # Reproduce the screw, nut, slot and sliding key fits before long prints.
    g=b(0,0,4,58,24,8,2,'Z')
    for x in (-20,20):g=drill(g,cyl(x,0,4,1.43,10,'Z'))
    g=drill(g,b(-20,-6,3.75,5.46,19,2.9),cq.Workplane('XY',origin=(20,0,-1)).polygon(6,6.18).extrude(3.45).val(),
        b(0,0,4,5.2,32,4.6,.55,'Y'),b(9.5,0,4,7.72,19.8,10,.55,'Z'),D(.10,14,4).translate((-9,0,0)))
    add('00_Fit_coupon',g,0,'-Z')
    add('00_Test_key',b(0,0,1.975,4.5,29,3.95,.52),0,'-Z')

    test=b(0,0,1.1,23,19,2.2,2,'Z')
    test=drill(test,cyl(0,0,1,2.42,6,'Z'),*[cyl(0,y,1,1,6,'Z') for y in (-4.5,4.5)])
    add('00_Motor_face',test,0,'-Z')
def standins():
    cap=rim(cyl(41,-45.6,155,12.5,2),.64,'<Y')
    cap=merge(cap,b(41,-45.6,168,10,2,6,1.5))
    add('20_Lens_cap',cap,9,'+Y','poppy')
    # Opaque travel pupil only used when the bench projector has been removed.
    insert=merge(cyl(-40,-45.6,155,17.3,2),cyl(-40,-43.5,155,15.2,2.2),cyl(-40,-47,155,8.5,1.4))
    insert=drill(insert,cyl(-37,-47.65,158,1.7,1.1))
    add('14_Travel_pupil',insert,7,'+Y','slate')
    # Reference the centre of the window 9.3 mm above the TI deck.
    g=b(0,0,1.4,80,39,2.8,4,'Z')
    g=drill(g,cyl(-18,1.8,1.4,15.6,9,'Z'))
    g=merge(g,b(0,-9,7.8,72,2,10),*[b(x,1,7.8,2,19,10) for x in (-34.5,34.5)])
    add('00_Optical_gauge',g,0,'-Z')

def bench():
    # T10. Bench fixture for a single A motor. Same |X|=40 gear plane as 01.
    y=-12.6
    foot=b(6.1,y,-6.5,72.2,66,4,5,'Z')
    for z0 in (-23,23):
        foot=drill(foot,b(-16,y+z0,-6,17,6.8,8,3.3,'Z'))
    post=b(41.1,y,17.5,2.2,48,45,4,'X')
    f=merge(foot,post)
    for sign in (-1,1):
        rib=cq.Workplane("XZ",origin=(0,y+sign*18+1.9,0)).polyline([(13,-5),(40.8,-5),(40.8,30),(38.5,30)]).close().extrude(3.8).val()
        f=merge(f,rib)
    f=drill(f,cyl(41,y,27,2.42,10,'X'),*[cyl(41,y,z,1,10,'X') for z in (22.5,31.5)])
    add('21_Motor_test_stand',f,10,'-Z','poppy')
