const fs=require('fs'),esbuild=require('esbuild'),read=x=>fs.readFileSync(x,'utf8');
const code=esbuild.buildSync({entryPoints:['Source/inspect.js'],bundle:true,minify:true,write:false,nodePaths:process.env.NODE_PATH?.split(':')||[]}).outputFiles[0].text;
const parts=JSON.parse(read('Checks/print_parts.json')),plates=read('Checks/plate_results.csv').trim().split(/\r?\n/).slice(1).map(s=>s.split(','));
fs.writeFileSync('View assembly.html',read('Source/inspect.html').replace('__INFO__',()=>JSON.stringify({parts,plates,devices:JSON.parse(read('Checks/devices.json'))})).replace('__MESH__',()=>fs.readFileSync('Preview/Explorer.glb').toString('base64')).replace('__CODE__',()=>('/*'+read('Source/Three-LICENSE.txt')+'*/\n'+code.replace(/<\/script/ig,'<\\/script'))))
