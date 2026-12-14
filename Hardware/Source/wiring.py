"""Draw a pin-to-pin map and a local worksheet for each wheel."""
from pathlib import Path
root=Path(__file__).resolve().parents[1]
rows=[(1,'Motor +','B6392A'),(6,'Motor −','69378A'),(2,'Encoder 3.3 V','AA5A0A'),(3,'Phase A','097963'),(4,'Phase B','275DB0'),(5,'Encoder GND','373645')]
page="""<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>Postie 44B.15 • Wiring review</title>
<style>
img{width:100%;border-radius:14px;display:block}figure{margin:0}figcaption{font-size:13px;margin:6px 0 13px;color:#69594f}li{margin:0 0 10px}ol{padding-left:22px}li::marker{font-weight:bold;color:#ad3424}.proof label{padding:7px 0;display:flex;gap:9px;align-items:flex-start}.proof input{flex-shrink:0}.proof{padding:18px}.proof output{display:block;margin-top:12px}h3{margin-bottom:5px}.probe{display:grid;grid-template-columns:1fr 1fr;gap:12px;padding:14px;background:white;border-radius:12px}.probe div{font-size:14px}.probe strong{display:block;color:#146d58}@media(max-width:540px){.probe{grid-template-columns:1fr}}@media print{#stack{break-before:page}.proof{break-inside:avoid}img{max-width:260px}p,li{font-size:10pt}}
*{box-sizing:border-box}body{font:16px/1.52 system-ui,sans-serif;color:#30292a;background:#faf7f0;max-width:880px;margin:auto;padding:30px 22px 60px}header,nav,.spread{display:flex;align-items:center;justify-content:space-between;gap:14px;flex-wrap:wrap}
header{border-bottom:1px solid #dad3c9;padding-bottom:14px;font-weight:650;font-size:14px}header b,a{color:#aa3223}a{text-underline-offset:3px}h1,h2{letter-spacing:-.035em;line-height:1.1}h1{font-size:clamp(34px,5.5vw,53px);margin:33px 0 12px}h2{margin:28px 0 11px;font-size:26px}p{margin:10px 0}strong{font-weight:680}small{font-size:14px;color:#665950}aside{margin:16px 0;border-radius:13px;padding:14px 17px;background:#f6e6d5}section{background:#fffdf9;border:1px solid #e8ded1;border-radius:18px;padding:15px 19px}svg{display:block;width:100%;margin:auto;max-width:700px}svg text{font:bold 16px system-ui}svg .pin{fill:white;text-anchor:middle;font-size:15px}svg .sub{font-size:14px;fill:#72665d}
table{width:100%;border-collapse:collapse;text-align:left}td,th{padding:8px 10px;border-bottom:1px solid #e2dace;font-size:15px}th{font-size:13px}tr>*:nth-last-child(-n+2){text-align:center}input[type=checkbox]{width:21px;height:21px;accent-color:#007863;vertical-align:middle;cursor:pointer}label{display:block;cursor:pointer}
button{background:#3c312e;color:white;font:600 14px system-ui;padding:9px 18px;border-radius:26px;border:0;cursor:pointer}output{font-weight:650;color:#116754}.cols{display:grid;grid-template-columns:1fr 1fr;gap:16px}input[type=number],select{font:inherit;display:block;margin:5px 0 12px;width:100%;padding:8px;border:1px solid #b9ada3;border-radius:7px;background:white;color:#30292a}fieldset{min-width:0;border-radius:14px;border:1px solid #dbccbb;padding:14px}legend{font-weight:700}pre{white-space:pre-wrap;overflow-wrap:anywhere;color:white;background:#322e32;padding:15px;border-radius:10px;font-size:14px}footer{margin-top:26px;border-top:1px solid #d8cabc;padding-top:16px;font-size:14px}
@media(max-width:620px){body{padding:14px 12px 36px}.cols{grid-template-columns:1fr}td,th{padding:7px 4px;font-size:13px}section{padding:10px 6px}header{gap:8px}svg{min-width:465px}.chart{overflow-x:auto}}
@media print{body{padding:0;background:white;font-size:10pt}header nav,button{display:none}svg{max-width:480px}td,th{padding:2px 4px}section,fieldset,table{break-inside:avoid}h2{break-after:avoid}pre{background:white;color:black}#cal{break-before:page}}
</style>
<header><b>POSTIE &nbsp; 44B.15 &nbsp; / &nbsp; WIRING REVIEW</b><nav><a href="#stack">Rear wiring</a><a href="Start%20here.html#test">Test sequence</a><a href="View%20assembly.html#Wires">Harness in 3D</a></nav></header>
<h1>Six wires per wheel</h1>
<p>Use a Pololu 5541 pigtail on the Inventor HAT Mini and the supplied cable on the FIT0483. Start with port A. Build the second harness after the single-motor test passes.</p>
<aside><strong>Disconnect power and unplug both ends before checking continuity.</strong> The motor and HAT use different pin orders. Use 3.3 V for encoder power. Connecting these cables one-to-one can put motor drive voltage on the encoder supply.</aside>
<section><div class="chart"><svg viewBox="0 0 624 318" role="img" aria-label="Schematic of six circuits between the HAT and motor. Electrical pin numbers are also in the table.">
<text x="16" y="23">PIM672</text><text x="16" y="44" class="sub">HAT port A or B</text>
<text x="608" y="23" text-anchor="end">FIT0483</text><text x="608" y="44" class="sub" text-anchor="end">Motor socket</text>"""
for h,(m,label,c) in enumerate(rows,1):
    y,z=36+h*42,36+m*42
    path=f'M193 {y} C286 {y} 338 {z} 431 {z}'
    page+=f'<path d="{path}" stroke="#fffdf9" stroke-width="10" fill="none"/><path d="{path}" stroke="#{c}" stroke-width="4" fill="none"/>'
    for cx,cy,pin in [(179,y,h),(445,z,m)]:
        page+=f'<circle cx="{cx}" cy="{cy}" r="14" fill="#{c}"/><text class="pin" x="{cx}" y="{cy+5}">{pin}</text>'
    page+=f'<text x="16" y="{y+5}" fill="#{c}">{label}</text><text x="608" text-anchor="end" y="{z+5}" fill="#{c}">{label}</text>'
page+='''</svg></div><small>Electrical pin numbers only. Colors help trace the diagram. Actual lead colors and the view from the wire side can differ. Crossings have no electrical junction.</small></section>
<h2>Identify pin 1 before splicing</h2>
<div class="probe"><div><strong>HAT end · D3</strong>Use the 1 mm JST-SH end of <a href="https://www.pololu.com/product/5541">Pololu 5541</a>. Pololu identifies black as 1 and red as 2 on this exact cable. Both are motor outputs. Black here is <b>not ground</b>. Confirm with a meter.</div>
<div><strong>FIT0483 end · D1</strong>Use its supplied lead. Look at the shaft-free encoder end, round magnet on the left, contacts in a vertical line on the right. Pin 1 is at the top, pin 6 at the bottom in <a href="https://raw.githubusercontent.com/Arduinolibrary/DFRobot_Micro_Metal_Gearmotor_with_Encoder/master/Interface.png">DFRobot’s view</a>. The wire side may be mirrored.</div></div>
<ol>
<li>Disconnect all power. Remove the HAT from the Pi. Use one pigtail at a time on the unpowered board. With the <a href="https://cdn.shopify.com/s/files/1/0174/1800/files/inventor_hat_mini_schematic.pdf?v=1681725885">PIM672 schematic, sheet 1</a> and the underside ± markings, check H1 and H2 against A+ and A− or B+ and B− on the four-way motor breakout. That breakout stays empty in operation.</li>
<li>Check H3 to the HAT’s 3V3 point and H6 to GND. Count H4 and H5 from the confirmed end. Label each wire. Unplug D3. Identify each loose motor lead by continuity to its terminal, then label it. Do not force meter probes into sockets. Stop on an ambiguous reading.</li>
<li>Route first. The model uses about 146–158 mm per conductor before slack. Allow for service and the actual bend radius. Reserve two 60–80 mm insulated D3 offcuts for the speaker. The 14 × 10 mm opening in tray 02 takes one plug at a time with the first bundle flattened along its top. If the plug binds, feed the bare leads through before joining them. Keep joints out of the opening.</li>
<li>Slide on suitably fitting D6 sleeves, stagger all joints and solder off the robot. Fit one D5 100 nF ceramic capacitor per motor across M1 and M6 only, close to the motor. Keep its legs short and insulated. Keep motor leads clear of the moving encoder disc. Give the harness strain relief.</li>
</ol>
<h2>Continuity log</h2><p>Unplug both ends of the finished harness. Test each HAT pin against <b>all six</b> motor contacts. Only the mapped contact should give sustained continuity. A capacitor may conduct momentarily. Test again while gently flexing the bundle. Each check below records one correct connection and five open ones. A completed harness has 6 matches and 30 open combinations.</p>
<table><thead><tr><th>HAT</th><th>Circuit</th><th>Motor</th><th>A · Left</th><th>B · Right</th></tr></thead><tbody>'''
for h,(m,label,c) in enumerate(rows,1):
    page+=f'<tr><td>{h}</td><td style="color:#{c}"><strong>{label}</strong></td><td>{m}</td>'
    for port in 'AB':
        page+=f'<td><label><input type="checkbox" data-port="{port}" aria-label="{port}, HAT {h} to motor {m}"></label></td>'
    page+='</tr>'
page+='''</tbody></table><br><div class="spread"><output id="tot" aria-live="polite">A 0/6 · B 0/6</output><button id="reset">Clear checks</button></div>
<small>Checks and measurements reset on reload. Print a copy to keep a record. The log records your meter observations only.</small>
<h2 id="stack">Rear wiring before the long prints</h2>
<div class="cols"><figure><img src="Preview/08%20-%20Audio.png" alt="Below the HAT, two dark risers lift the underside AUDIO connection above the silver USB blocks"><figcaption>The white speaker plug sits underneath the raised HAT. Two risers separate the controller from the Pi. The board shapes are estimates.</figcaption></figure>
<figure><img src="Preview/02%20-%20Rear.png" alt="The gold camera ribbon loops behind Postie. Two motor plugs enter the raised controller."><figcaption>Use the board print to find A and B. Put A on robot left and B on robot right, viewed from behind. Routing colors are illustrative.</figcaption></figure></div>
<h3>1 · Plug the speaker in before seating the HAT</h3>
<p>The <a href="https://cdn.shopify.com/s/files/1/0174/1800/products/inventor-hat-mini-3.jpg?v=1681472974">underside photo</a> shows J3 marked AUDIO. The modeled plug overlaps the Pi’s USB housing with no risers. Use two <a href="https://www.adafruit.com/product/4079">Adafruit 4079 risers</a> for 17 mm extra height. That leaves about 6.6 mm between the modeled USB housing face and plug, subject to real mating height. Try this unpowered on the bench first.</p>
<p>The <a href="https://www.adafruit.com/product/3923">3923 speaker</a> has 30 mm leads. The estimated route is 60 mm. If the supplied leads fall short, extend <strong>each</strong> by about 60 mm using two separate D3 offcuts. Keep the keyed plug, follow each original wire end to end, stagger the four splices and insulate separately. The two amplifier outputs go only to the speaker. Never connect either to ground. Start muted, then test quietly within the speaker’s 1 W rating.</p>
<p>Mate the two-pin PicoBlade plug with AUDIO before installing the HAT. Line up all 40 contacts and pin 1 at each connection. Seat each riser on the Pi, then seat the HAT straight down. Check both rows from each end. Support the raised board during insertion and isolate its cables from pulling forces. If it rocks, touches metal or catches the cable, remove power and leave audio out until a rigid support or different header has been validated.</p>
<h3>2 · Fit the camera and check connector access</h3>
<p>Connect the Pi end before fitting the HAT. Use E7, the 15-to-15 pin ribbon, between the camera and the Pi 3 B+ socket labeled CAMERA between HDMI and the AV jack. Follow <a href="https://www.raspberrypi.com/quickstart/raspberry-pi-camera-module-3/">Raspberry Pi’s instructions</a>. At the camera, metal contacts face the camera board. At the Pi, they face away from the retaining flap. Close both latches. Allow a smooth loop at the rear and avoid pinching or sharp folds. The virtual path is about 291 mm including slack. Adjust the loop for actual seating.</p>
<h3>3 · Use one power path</h3>
<p>Use E5 alone for the bench trial, feeding the Pi Micro-B input. Leave the HAT EXT PWR empty and its stock links intact. For the mobile trial, shut down, unplug E5 and connect the <a href="https://www.anker.com/products/a1653-usb-c-portable-charger-5000mah">A1653</a> side USB-C port through <a href="https://media.startech.com/cms/pdfs/usb2cub50cm_datasheet.pdf">B2</a> to that same Micro-B input. Use only 5 V. Remove the pack for charging. Secure the excess cable above the wheels. Inspect the actual molded plugs and side port before closing.</p>
<p>The <a href="https://www.raspberrypi.com/documentation/computers/raspberry-pi.html#power-supply">Pi 3 B+ recommendation</a> is 2.5 A. The bank advertises 5 V at 3 A on a single port. Cable and connector losses and real startup demand still need measurement. On the stock HAT, the motor rail shares Pi power. Use only the HAT 3.3 V pin for encoder power. The optional TI module stays disconnected during motion. It uses its own fixed 5 V, 1 A or greater supply for stationary playback with Pi power removed.</p>
<h3>4 · Record physical checks</h3>
<p>These boxes start empty. Use plates <a href="Plates/00%20-%20Fit%20tests.3mf">00</a> and <a href="Plates/10%20-%20Encoder%20test%20stand.3mf">10</a> for the first restrained test. Keep port B, speaker, camera and projector unplugged for the first powered A probe. Follow the <a href="Start%20here.html#test">test sequence</a>. Add devices one at a time, always with power removed between changes.</p>
<section class="proof">
<label><input class="gate" type="checkbox">A measured correctly with no shorts. Both ends were loose during the final continuity check.</label>
<label><input class="gate" type="checkbox">The two risers seat fully. J3 clears USB, the stack is stable and neither speaker wire is trapped.</label>
<label><input class="gate" type="checkbox">Camera latches close. The power plug fits, and excess lead length can stay clear of the wheels.</label>
<label><input class="gate" type="checkbox">On the secured stand, A starts, reports counts on A only and stops. Startup and loaded current, supply voltage and Pi power flags were checked.</label>
<label><input class="gate" type="checkbox">On the assembled stack, camera and speaker run separately. The stock HAT power input stays unused. B must pass its own checks before two-wheel motion.</label>
<output id="physical" aria-live="polite">0 of 5 observations recorded</output></section>
<p><a href="Checks/Wiring.txt">Modeled clearances</a> · <a href="Checks/Harness.csv">Blank meter record</a> · <a href="https://www.jst.com/wp-content/uploads/2021/01/eSH.pdf">SH dimensions, page 2</a></p>
<h2 id="cal">Measure the wheels</h2><p>Use the <a href="Start%20here.html#test">raised-wheel test</a> for each side. Mark the rim with ink and film each positive test pulse from start to rest. Add the angles of several pulses in the same direction, including complete turns and coast. Add the matching signed raw counts. Repeat for each wheel in its installed orientation. Discard runs with slip, reversal or errors.</p>
<p>Counts per turn = absolute count change × 360 ÷ degrees traveled. Rearward motion of the bottom tread indicates forward travel. The calculator combines this observation and raw counts to derive the two signs for each wheel.</p><div class="cols">'''
for i,side in enumerate(['A · Robot left','B · Robot right']):
    page+=f"""<fieldset><legend>{side}</legend>
<label>Bottom tread during positive test<select id="sign{i}"><option value="">Select motion</option><option value="1">Toward rear</option><option value="-1">Toward front</option></select></label>
<label>Sum of signed raw counts<input id="raw{i}" type="number" step="1"></label>
<label>Sum of degrees traveled<input id="deg{i}" type="number" min="0" step="any"></label><output id="result{i}">Awaiting readings</output></fieldset>"""
page+='''</div><h3>Calibrated command for raised wheels</h3>
<pre id="cmd">Complete both measurements first.</pre>
<p>Use this only with a secured chassis and both wheels clear. Confirm the signs with repeated observations. The page does no hardware I/O.</p>
<footer><a href="Start%20here.html">Assembly guide</a> · <a href="https://www.dfrobot.com/product-1433.html">Motor</a> · <a href="https://shop.pimoroni.com/products/inventor-hat-mini">HAT</a> · <a href="https://www.pololu.com/product/5541">Pigtail</a></footer>
<script>
const by=id=>document.getElementById(id);
function update(){
 by('physical').textContent=document.querySelectorAll('.gate:checked').length+' of 5 observations recorded';
 by('tot').textContent=['A','B'].map(p=>p+' '+document.querySelectorAll('[data-port="'+p+'"]:checked').length+'/6').join(' · ');
 let readings=[0,1].map(i=>{
   const m=Number(by('sign'+i).value),raw=by('raw'+i).valueAsNumber,d=by('deg'+i).valueAsNumber;
   const c=Math.round(Math.abs(raw)*360/d), e=m*Math.sign(raw);
   let ok=m&&Number.isSafeInteger(raw)&&raw!==0&&d>0&&c>=100&&c<=10000;
   by('result'+i).textContent=ok?c+' counts/turn · motor '+m+' · encoder '+e:'Enter valid measurements';
   return ok?[m,e,c]:null
 });
 const pair=i=>readings.map(r=>r[i]).join(' ');
 by('cmd').textContent=readings.every(Boolean)?'python drive.py forward --lifted --motor-signs '+pair(0)+' --encoder-signs '+pair(1)+' --cpr '+pair(2):'Complete both measurements first.';
}
document.addEventListener('input',update);by('reset').onclick=()=>{document.querySelectorAll('[data-port]').forEach(el=>el.checked=false);update()};update();
</script></html>'''
(root/'Wiring.html').write_text(page)
