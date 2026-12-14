// Export the local test application as 24-bit Windows BMPs for TI's microSD reader.
const {chromium}=require("playwright-core"),fs=require("fs"),url=require("url"),path=require("path");
(async()=>{
const b=await chromium.launch({executablePath:'/Applications/Google Chrome.app/Contents/MacOS/Google Chrome'});
try{
const p=await b.newPage();await p.goto(url.pathToFileURL(path.resolve("Controls/Project.html")).href);
const dir="Controls/SD/";fs.mkdirSync(dir,{recursive:true});
let names=[],conf=[];
for(let n=1;n<=4;n++){
 const bytes=await p.evaluate(index=>{card(index);const data=g.getImageData(0,0,640,360).data;let s="";for(let y=359;y>=0;y--)for(let x=0;x<640;x++){
 const k=4*(640*y+x);s+=String.fromCharCode(data[k+2],data[k+1],data[k]);}return btoa(s)},n-1)
 const raw=Buffer.from(bytes,'base64');if(raw.length!==691200)throw Error("unexpected resolution");
 const h=Buffer.alloc(54);h.write("BM");for(const [offset,value] of [[2,raw.length+54],[10,54],[14,40],[18,640],[22,360],[34,raw.length]])h.writeUInt32LE(value,offset);
 h.writeUInt16LE(1,26);h.writeUInt16LE(24,28);
 const name="img"+n+".bmp";names.push(name);fs.writeFileSync(dir+name,Buffer.concat([h,raw]));
 conf.push("rgb_fill 0,0,0","image "+n+",0,0","delay 4000")
}
fs.writeFileSync(dir+"conf.txt",["boot_up_mode 2","number_of_sdcard_images 4","image_names "+names.join(","),"sequence_repeat 1","number_of_sequence 12",...conf,""].join("\r\n"));
}finally{await b.close()}
})().catch(e=>{console.error(e);process.exitCode=1})