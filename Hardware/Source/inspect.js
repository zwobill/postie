import * as T from 'three';
import {OrbitControls} from 'three/addons/controls/OrbitControls.js';
import {GLTFLoader} from 'three/addons/loaders/GLTFLoader.js';
import {RoomEnvironment} from 'three/addons/environments/RoomEnvironment.js';
const by=k=>document.getElementById(k),q=s=>document.querySelector(s),canvas=q('canvas'),holder=q('main');
const {parts,plates,devices}=JSON.parse(by('parts').textContent);
const text=[
'Test a hex nut, a side slot and a sliding key. Test the motor face, shaft and optical gauge before the long prints.',
'Front face down. Clear both roof slots and all four inward-facing nut pockets.',
'Keep the Pi exposed on the vented tray. Load the power bank onto the drawer before closing the rear.',
'Tape the paper and bezel to the front. The two hearts and two D-bore rims share this plate.',
'Install the two camera keepers and bolt the collar through the head floor. Push the two keys in from behind.',
'Front down. Clear the camera posts, optical paths and deck slots before installing the camera.',
'Mittens sit across the bezel. Fit the red trim to the outer wheel faces.',
'The large eye accepts the removable travel pupil. Remove it before projecting.',
'Print the pair in TPU 95A. Match the external spool material before slicing.',
'Bolt the removable TI trial deck down from above. Use the cap over the camera only.',
'Clamp the stand down. Fit one motor with two M1.6 × 3 mm screws. Keep the shaft clear and check the six wires before power.'];
let dock=false,hardware=false,focus="",selected=-1,rear=false,objs=[],ready=false;
const nav=q('nav'),footer=q('footer'),explode=by('explode'),V=(...p)=>new T.Vector3(...p);
for(const [i,p] of plates.entries()){
 const b=document.createElement('button');b.className='row';b.innerHTML='<b>'+String(i).padStart(2,'0')+'</b><span>'+p[1]+'<small>'+p[2]+' · '+p[3]+(+p[3]===1?' piece · ':' pieces · ')+Math.ceil(+p[5])+' g</small></span>';b.onclick=()=>select(i);nav.append(b)
}
function notes(){
 const i=selected;[...nav.children].forEach((e,j)=>e.setAttribute('aria-pressed',j===i));
 by('front').setAttribute('aria-pressed',!hardware&&!rear&&i===-1);by('back').setAttribute('aria-pressed',!hardware&&rear&&i===-1);
 if(hardware){
  footer.innerHTML=(focus?'<strong>'+groupData[focus][0]+'</strong><p>'+groupData[focus][2]+'</p>':'<strong>Drive and optics</strong><p>Pick a group to isolate it. Drag to orbit and zoom to check the hardware. Cable shapes are illustrative.</p>')+(['DriveL','DriveR','Wires','HAT','Voice','Cable'].includes(focus)?(focus==='Voice'||focus==='HAT'||focus==='Cable'?'<a href="Wiring.html#stack">Rear wiring ↗</a>':'<a href="Wiring.html">Six-wire pin map ↗</a>'):'<a href="Start%20here.html">Open assembly guide ↗</a>');
  return
 }
 footer.innerHTML=i<0?'<strong>Check the two modes</strong><p>0.4 mm nozzle · 0.20 mm layers · Textured PEI. Test the hex pocket, side slot, gearmotor and neck key first.</p><a href="Start%20here.html">Print and assembly guide ↗</a>':'<strong>'+plates[i][1]+'</strong><p>'+text[i]+'</p><a href="Plates/'+encodeURIComponent(String(i).padStart(2,'0')+' - '+plates[i][1]+'.3mf')+'" download>Get plate '+String(i).padStart(2,'0')+' · 3MF ↓</a>';
}
const scene=new T.Scene(),cam=new T.PerspectiveCamera(22,1,.001,10);
let renderer,ctl;
function draw(){if(ready)renderer.render(scene,cam)}
function view(){
 if(!ready)return;
 const w=holder.clientWidth,h=holder.clientHeight;
 renderer.setSize(w,h,false);cam.aspect=w/h;cam.updateProjectionMatrix();
 const dir=selected===10?V(-.85,.63,-1):rear?V(.40,.23,-1):V(.44,.26,1);
 ctl.target.set(0,.087,0);
 cam.position.copy(ctl.target).addScaledVector(dir.normalize(),1);
 ctl.update();arrange()
}
function delta(i,s){
 if(i===1)return V(0,0,0);
 if(i===2)return V(0,0,-.101);
 if(i===3)return V(0,0,.072);
 if(i===4)return V(0,.056,0);
 if(i===5)return V(0,0,-.058);
 if(i===6)return V(0,.018,-.052);
 if(i===7||i===20)return V(0,.044,0);
 if(i===8)return V(0,.098,-.036);
 if(i===9)return V(0,.098,0);
 if(i===10)return V(0,.125,0);
 if(i===11||i===12)return V(.025*s,0,i===11?.096:.117);
 if(i===13||i===14)return V(0,.098,i===13?.051:.086);
 if(i===15||i===16||i===17)return V(s*({15:.065,16:.026,17:.099})[i],0,0);
 if(i===18)return V(0,-.03,0);
 return V(s*.016,0,0)
}
function arrange(){
    by('dock').setAttribute('aria-pressed',dock);by('dock').textContent=dock?'Travel':'Fit TI';
 notes();if(!ready)return;
 const t=hardware?0:+explode.value/100;
 for(const [key,button] of buttons)button.setAttribute('aria-pressed',focus===key);
 for(const {o,key,normal,ghost} of objs){
    const dev=devices[key],i=+key.slice(0,2),match=!dev&&selected===parts[key].plate;
    if(selected===10){
      o.visible=i===21||(dev?.group==='DriveL'&&!key.startsWith('Hub'))||key==='LeadPlugL';
      o.material=normal;o.position.set(-.006,.074,-.012);continue
    }
    if(i===21){o.visible=false;continue}
    o.visible=selected===0?i===0:i!==0&&(i!==20||selected===9);
    if(i===14&&dock&&selected!==7)o.visible=false;
    if(dev?.group==='Projector'&&(!dock||selected===7))o.visible=false;
    o.material=selected<0||match?normal:ghost;
    if(dev){
      const group=dev.group;
      if(hardware){o.material=(!focus||focus===group)?normal:ghost}
      o.position.copy(delta(({Deck:10,Eye:8,Neck:4,Pi:2,HAT:2,Mount:2,Voice:2,Cable:2,Projector:9,DriveL:1,DriveR:1,Caster:18,Battery:6})[group],1)).multiplyScalar(t);
      if(group==='HAT')o.position.z-=t*.046;
      if(group==='Voice')o.position.x-=t*.028;
      if(group==='Projector')o.position.y+=t*.052;
      if(group==='Battery')o.position.y+=t*.024;
      if(group==='DriveL'||group==='DriveR')o.position.x+=(group==='DriveL'?1:-1)*t*.026;
      if(t>0&&['Ties','Cable','Wires','Power'].includes(group))o.visible=false;
    }else{
      if(hardware){
        o.material=ghost;o.visible=i!==0&&i!==20&&i!==14&&+explode.value>0;
        if(focus==='Eye'||focus==='Neck'||focus==='Projector')o.visible=o.visible&&i!==10&&i!==8;
      }
      o.position.copy(delta(i,key.endsWith('_L')?1:-1)).multiplyScalar(t);
      if(i===0){
        const [x,y]=key.includes('Optical')?[0,116]:key.includes('coupon')?[-25,74]:key.includes('Motor')?[24,74]:[46,74];
        o.rotation.x=Math.PI/2;o.position.set(x/1000,y/1000,.002);
      }
      if(i===20)o.position.set(.015,-.02,.042);
    }
    ghost.opacity=hardware?+explode.value/650:.065;
 }
 const span=selected===10?Math.max(.124,.137/cam.aspect):selected===0?Math.max(.169,.172/cam.aspect):Math.max(.319+.24*t,(.275+.34*t)/cam.aspect);
 cam.position.sub(ctl.target).normalize().multiplyScalar(span/(2*Math.tan(cam.fov*Math.PI/360))).add(ctl.target);
 ctl.update();draw()
}
function select(i){
 selected=selected===i?-1:i;
 if(selected===7)dock=false;if(selected===0){explode.value='0';rear=false;view()}
 else if(selected>0){if(selected===10||selected===2||selected===4||selected===9)rear=true;else if([3,6,7].includes(selected))rear=false;view()}
 arrange()
}
const groupData={
Projector:['TI projection module','DLPDLCR160CPEVM · 66 × 56 mm','Only for stationary fitting. Preload the images on microSD. The optical center and 28 mm height are estimates. Remove the module before driving.','#B4372D'],
DriveL:["Left wheel drive \u00b7 A", "DFRobot FIT0483 \u00b7 100:1 + encoder", "Start with one on plate 10. Check the rear socket and the 3 mm shaft flat before fitting both M1.6 screws.", "#CA8A2B"],
DriveR:["Right wheel drive \u00b7 B", "DFRobot FIT0483 \u00b7 100:1 + encoder", "Robot right. Buy after the A test passes. Verify motor and encoder direction with both wheels raised.", "#CA8A2B"],
HAT:["Motor driver and audio", "PIM672 \u00b7 onboard DRV8833", "Use two E8 risers for AUDIO clearance. Attach J3 before seating. Confirm startup current with one motor first.", "#303038"],
Caster:["Rear ball caster", "Pololu 952 \u00b7 13.5 mm", "Use the kit hardware without spacers. Check that the ball rotates freely.", "#2D3336"],
Battery:["Removable power bank", "Anker A1653 \u00b7 5,000 mAh", "Fold the attached plug. Present the USB-C receptacle to the side opening. Remove the bank for charging.", "#444966"],
Deck:['Deck bolts','Two recessed #2-56 pairs','Insert nuts laterally into the supports and tighten from above. Keep the entire top face flush.','#8A6B44'],
Power:["USB power path", "USB-C to Micro-B", "The bank feeds the Pi. The TI board takes a separate fixed 5 V supply at rest. The cord path omits excess length.", "#655774"],
Wires:["Motor leads", "6 circuits per wheel", "Splice each supplied lead to a Pololu 5541. The pin order changes. Pass each plug through the rear tray separately.", "#B8513D"],
Ties:["Retention loops", "Two ties \u00b7 nominal routes", "Two through the drawer. Two additional ties manage the external cable slack.", "#877B6D"],

 Pi:['Raspberry Pi 3 B+','SC0073 · 85 × 56 mm','Install with the USB banks at the bottom. The card faces up. Use four screw and nut pairs before adding the HAT.','#178368'],
 Eye:['Camera and keepers','Camera Module 3 Standard','Seat the lens behind the smaller eye. The two screws are outside the board, with the keeper lips facing inward.','#198569'],
 Voice:['Speaker','Adafruit 3923 · 30 × 20 × 5 mm','Extend both leads by about 60 mm. Fit AUDIO on the underside before seating the HAT. Keep both outputs isolated from ground.','#555158'],
 Cable:['Cable paths','Camera, audio and Pi plug','The gold ribbon runs from the camera, under the optics to the CSI connector. Verify bends and lead reach in hand.','#ce8a24'],
 Neck:['Collar bolts','2 pairs','From below the collar, fasten upward into two nuts on the head floor. Install the two sliding keys after seating the head.','#a59979'],
 Mount:['Tray bolts','4 pairs','Fix the tray after inserting the neck keys. Pass both drive cables through the tray first.','#ad6f4d']
};
const rows=by('hardwareRows'),buttons=[];
for(const [key,[name,sub,desc,color]] of Object.entries(groupData)){
 const button=document.createElement('button');button.className='row';
 button.innerHTML='<b style="background:'+color+'"></b><span>'+name+'<small>'+sub+'</small></span>';
 button.onclick=()=>{focus=focus===key?'':key;if(key==='Projector')dock=true;arrange()};rows.append(button);buttons.push([key,button])
}
const lead=q('section p').textContent;
function mode(on){
 hardware=on;focus='';rows.hidden=!on;nav.hidden=on;
 by('hardware').setAttribute('aria-pressed',on);by('hardware').textContent=on?'Print plates':'Hardware';
 q('section h2').textContent=on?'Hardware layout':'P2S print plates';
 q('section p').textContent=on?'Pick a component group. Use Shell to change transparency. Select it again to restore all hardware.':lead;
 q('label').textContent=on?'Shell':'Separate';explode.value=on?42:0;
}
by('dock').onclick=()=>{dock=!dock;mode(false);selected=-1;rear=false;view();notes()};
by('hardware').onclick=()=>{if(hardware){reset(false);return}mode(true);rear=true;selected=-1;view();notes()};
function reset(flag){mode(false);selected=-1;rear=flag;explode.value=0;view();notes()}
by('home').onclick=()=>{dock=false;reset(false)};by('front').onclick=()=>reset(false);by('back').onclick=()=>reset(true);
explode.oninput=()=>{if(selected===0)selected=-1;arrange()};notes();
async function start(){
 renderer=new T.WebGLRenderer({canvas,alpha:true,antialias:true});renderer.setPixelRatio(Math.min(2,devicePixelRatio));
 renderer.toneMapping=T.ACESFilmicToneMapping;renderer.toneMappingExposure=1.17;
 const gen=new T.PMREMGenerator(renderer),rm=new RoomEnvironment();scene.environment=gen.fromScene(rm,.04).texture;scene.environmentIntensity=.46;gen.dispose();rm.dispose();
 for(const [x,y,z,p] of [[-.2,.4,.34,2],[.36,.29,-.33,2],[.25,.08,.1,.62]]){
 const l=new T.DirectionalLight(0xfff1dc,p);l.position.set(x,y,z);scene.add(l)}
 ctl=new OrbitControls(cam,canvas);ctl.enablePan=false;ctl.maxDistance=2.7;ctl.minDistance=.14;ctl.addEventListener('change',draw);
 const data=Uint8Array.from(atob(by('mesh').textContent),c=>c.charCodeAt(0));
 const model=(await new GLTFLoader().parseAsync(data.buffer,'')).scene;scene.add(model);
 const ghost=new T.MeshBasicMaterial({transparent:true,opacity:.055,color:0x938777,depthWrite:false});
 model.traverse(o=>{if(!o.isMesh)return;const key=o.name;
 const normal=new T.MeshStandardMaterial({color:parseInt(parts[key]?.rgb||devices[key].color,16),roughness:.49,metalness:.025,flatShading:true});objs.push({o,key,normal,ghost})});
 ready=true;by('loading').hidden=true;new ResizeObserver(view).observe(holder);view();document.body.dataset.meshes=objs.length;
 const locate=()=>{const key=location.hash.slice(1);if(key==='Bench'){mode(false);selected=-1;select(10);return}if(Object.hasOwn(groupData,key)){mode(true);dock=key==='Projector';focus=key;rear=!['Projector','Eye'].includes(key);selected=-1;view();notes()}};
 window.addEventListener('hashchange',locate);locate()
}
start().catch(e=>{console.error(e);by('loading').textContent='3D unavailable. Open the preview images in the kit.'})