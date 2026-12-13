"""Slice from STL with the stock P2S 0.4 mm profiles and save editable projects without toolpaths."""
import json,subprocess,sys,os,zipfile,csv,math,shutil
from pathlib import Path
from xml.etree import ElementTree as ET
t=Path(os.environ['T']);root=Path(__file__).resolve().parents[1]
parts=json.loads((root/'Checks/print_parts.json').read_text())
plates=['Fit tests','Body','Pi tray and battery drawer','Bezel hearts and rims','Collar and camera hardware','Optical head','Mittens and trim','Eye trim and travel pupil','Flexible tyres','Module deck and camera cover','Encoder test stand']
results=[]
def call(k,paths,outdir):
    outdir.mkdir(exist_ok=True,parents=True)
    app=t/'bscli'
    mat='tpu' if k==8 else 'pla'
    proc='tyre' if k==8 else 'shell' if k==1 else 'support' if k in (5,) else 'plain'
    a=[str(app),'--datadir',str(t/'config'),'--orient','0','--arrange','1','--load-settings',str(t/'machine.json')+';'+str(t/(proc+'.json')),'--load-filaments',str(t/(mat+'.json')),'--outputdir',str(outdir)]
    a+=['--export-3mf','project.3mf']
    r=subprocess.run(a+[str(f) for f in paths],text=True,stdout=subprocess.PIPE,stderr=subprocess.STDOUT)
    (outdir/'log.txt').write_text(r.stdout)
    if r.returncode:
        print('Error',k,r.returncode,r.stdout[-420:]);raise RuntimeError(str(outdir))
    with zipfile.ZipFile(outdir/'project.3mf') as z:
        assert not any(q.endswith('.gcode') for q in z.namelist())
        settings=json.loads(z.read('Metadata/project_settings.config'))
        assert settings['printer_model']=='Bambu Lab P2S'
        assert settings['curr_bed_type']=='Textured PEI Plate'
        assert 'P2S' in settings['machine_end_gcode']
        assert settings['nozzle_diameter'][0]=='0.4'
        assert settings['filament_type'][0]==('TPU' if k==8 else 'PLA')
        assert str(settings['enable_support'])==('1' if k in (1,5) else '0')
        n=len([file for file in z.namelist() if file.startswith('3D/Objects/') and file.endswith('model')])
        assert n==len(paths),(n,len(paths))
for k,title in enumerate(plates):
    files=sorted(root/'STL'/(n+'.stl') for n,r in parts.items() if r['plate']==k)
    dest=root/'Plates'/('%02d - %s.3mf'%(k,title))
    w=t/('plate%d'%k)
    if str(k) in sys.argv or len(sys.argv)==1 or not dest.exists():
        print('Project',k,title,flush=True)
        call(k,files,w)
        # Re-open the delivered 3MF as a project without injecting any new profiles.
        out=w/'verify';out.mkdir(exist_ok=True)
        a=[str(t/'bscli'),'--datadir',str(t/'config'),'--orient','0','--arrange','0','--slice','0','--outputdir',str(out),str(w/'project.3mf')]
        r=subprocess.run(a,text=True,stdout=subprocess.PIPE,stderr=subprocess.STDOUT)
        (out/'log.txt').write_text(r.stdout)
        if r.returncode: print(r.stdout[-620:]);raise RuntimeError(str(out))
        res=json.loads((out/'result.json').read_text())
        assert res['return_code']==0 and len(res['sliced_plates'])==1
        p=res['sliced_plates'][0]
        assert len(p['objects'])==len(files)
        for o in p['objects']:
            b=o['bbox'];assert min(b['x'],b['y'])>=0 and b['width']+b['x']<=256 and b['depth']+b['y']<=256 and b['height']<=256
        row=[k,title,'TPU' if k==8 else 'PLA',len(files),'auto' if k in (1,5) else 'off',round(p['filaments'][0]['total_used_g'],2),round(p['main_predication']/60,1),str(p.get('warning_message',''))]
        print('VERIFIED',row,flush=True)
        (w/'stats.json').write_text(json.dumps(row))
        shutil.copy2(w/'project.3mf',dest)
    results.append(json.loads((w/'stats.json').read_text()))
with open(root/'Checks/plate_results.csv','w') as f:
    w=csv.writer(f);w.writerow(['Plate','Name','Material','Objects','Supports','Filament g','Model minutes','Bambu warning']);w.writerows(results)
