// Offline motion pass. Run from this folder with Node, @napi-rs/canvas and ffmpeg.
const {createCanvas,loadImage}=require('@napi-rs/canvas');
const {once}=require('node:events');
const {spawn}=require('node:child_process');
const {sin,cos,PI,exp}=Math, clamp=x=>Math.min(1,Math.max(0,x)),smooth=x=>clamp(x)**2*(3-2*clamp(x));
const W=1600,H=900,fps=24;
const screen=createCanvas(W,H), out=screen.getContext('2d'), panel=createCanvas(W,H), c=panel.getContext('2d');
let seed=811;
const random=()=>((seed=Math.imul(seed,1664525)+1013904223>>>0)/4294967296);
const seeds=Array.from({length:160},()=>[random(),random(),random(),random()]);
function light(x,y,r,color,alpha,stretch=1) {
  if(alpha<=0)return;
  c.save();c.translate(x,y);c.scale(r,r*stretch);
  const g=c.createRadialGradient(0,0,0,0,0,1);
  g.addColorStop(0,color);g.addColorStop(.42,color+'75');g.addColorStop(1,color+'00');
  c.fillStyle=g;c.globalAlpha=clamp(alpha);c.fillRect(-1,-1,2,2);c.restore();
}
function stroke(x,y,u,v,color,width,opacity){
  c.globalAlpha=clamp(opacity);c.strokeStyle=color;c.lineWidth=width;
  c.beginPath();c.moveTo(x,y);c.lineTo(u,v);c.stroke();c.globalAlpha=1;
}
function ember(x,y,s,a){
  light(x,y,13*s,'#fd5220',a*.6);
  light(x,y,4*s,'#ff920f',a);
  stroke(x,y,x+.5*s,y-1.7*s,'#fff6aa',s,a);
}
function fire(t,x,y,s){
  const flicker=sin(19*t)+.6*cos(35*t)+.45*sin(7*t);
  light(x,y,410*s,'#ff6c16',.12+.027*flicker);
  light(x,y-15*s,130*s,'#ff7221',.28+.075*flicker);
  for(let i=0;i<15;i++){
    const [a,b,d]=seeds[i], h=s*(30+115*b)*(1+.24*sin(9*t+i)+.16*cos(17*t+i));
    const m=x+(a-.5)*130*s, n=y-20*d*s, lean=16*s*sin(10*t+6*a);
    c.beginPath(); c.moveTo(m-14*s,n);
    c.bezierCurveTo(m-20*s+lean,n-.55*h,m+14*s-lean,n-.5*h,m+20*s+lean,n-h);
    c.bezierCurveTo(m+6*s+lean,n-h*.45,m+24*s,n-h*.25,m+9*s,n);
    c.fillStyle=b>.56?'#ff6118':'#ffcc55';c.globalAlpha=.33+.12*sin(14*t+i);c.fill();c.globalAlpha=1;
  }
  seeds.slice(0,64).forEach(([a,b,d,f])=>{
    const life=(a+t*(.24+b*.35))%1;
    ember(x+s*((d-.5)*168+sin(t*4+a*36)*life*26+life*64),y-life*s*(180+340*f),s*(.6+b*1.7),sin(life*PI)*(.7+.29*sin(t*13+d*21)));
  });
}
function vapor(t,x,y,k,breath){
  for(let i=0;i<25;i++){
    let [r,b]=seeds[i],p=(t*.39+i/25)%1;
    let a=breath?Math.max(0,sin((t-p/.39)*1.7))**3:1;
    light(x+k*(p*(breath?104:18)+12*sin(r+6*p+t)*p),y-k*p*(breath?50:110)+b*7,
      k*(3+p*26),'#d3ebff',.105*sin(PI*p)*a,1.55);
  }
}
function breeze(t,strong){
  seeds.slice(0,16).forEach(([a,b,d,f])=>{
    const p=(a+t*(.067+.053*d))%1;
    c.save(); c.translate(1330-p*1480,110+b*520+48*sin(p*9+7*f));
    c.rotate(4*p+sin(t*4+f*12)); c.scale(.3+f,.25+.7*Math.abs(cos(t*3+b*46)));
    c.fillStyle=strong?'#e7ae45':'#aac6ec'; c.globalAlpha=.26+.4*d;
    c.beginPath();c.ellipse(0,0,3+5*d,1.7,0,0,PI*2);c.fill();c.restore();
  });
}
// Branches grow along the central vein, then secondary and tertiary dendrites advance.
const ice=[];
function branch(x,y,angle,length,start,depth){
  const dx=length*cos(angle),dy=length*sin(angle),time=length*.014;
  ice.push([x,y,dx,dy,start,time,depth]);
  if(!depth)return;
  for(let j=1;j<8;j++){
    const u=(j+random()*.5)/9;
    for(const dir of [-1,1]) if(random()>.19)
      branch(x+u*dx,y+u*dy,angle+dir*(.89+random()*.18),length*(.14+random()*.22)*(1.2-u*.8),start+u*time,depth-1);
  }
}
for(let i=0;i<43;i++){
  const p=i/43;
  const x=344+p*473,y=540-p*271-29*sin(PI*p);
  for(let s of [-1,1])branch(x,y,-.56+s*(.68+.5*random()),(24+random()*98)*sin(.25+2.7*p),p*3.3+.2*random(),2);
}
function frost(t){
  for(const [x,y,dx,dy,start,duration,depth] of ice){
    if(t<start)continue;
    const p=clamp((t-start)/duration);
    stroke(x,y,x+p*dx,y+p*dy,'#cffaff',.47+depth*.49,.55+.18*(1-p));
  }
  for (const [p,b,d] of seeds){
    const x=344+p*473,y=540-p*271-29*sin(PI*p);
    const a=clamp((t-3.3*p-.5)*2);
    light(x,y,14+30*d,'#b9eaff',a*.055);
    const sparkle=a*Math.max(0,sin(t*3+p*27))**16;
    if(sparkle>.1)light(x+b*26,y-18*d,5*d+2,'#ffffff',sparkle*.84);
  }
}
function shot(id,t,start,duration,opacity){
  const u=clamp((t-start)/duration),v=smooth(u);
  const [img,sy,sh,z,ax,ay]=[
    [village,1,660,1.14-.13*v,.54,.56],
    [village,667,660,1.23-.21*v,.12+.75*v,.34],
    [field,1,660,1.01+.21*v,.29,.42],
    [field,666,660,1.15-.14*v,.48,.57],
    [flower,1,938,1.03+.43*v,.53,.54]
  ][id];
  c.save();c.setTransform(W/1182*z,0,0,H/665*z,W*(1-z)*ax,H*(1-z)*ay);
  c.drawImage(img,3,sy,img.width-6,sh,0,0,1182,665);
  c.globalCompositeOperation='screen';
  if(id===0){
    fire(t,660,576,1);vapor(t,854,407,1,false);
    for(let x=310;x<1050;x+=33)light(x,93-0.00063*(x-620)**2,23,'#ffc13a',.19+.12*sin(4*t+x));
    for(let i=0;i<8;i++){const p=(i/8+t*2.1)%1;light(884-p*11,380+p*48,3,'#ffdf92',.6,1.6)}
  }
  if(id===1||id===2){
    for(const [a,b,d] of seeds.slice(0,26)){
      const x=((a+t*.023)%1)*1600-200;
      if(id===2 && x<700)continue;
      light(x,(id===1?436:254)+b*55,142+d*188,'#a1cbf6',.043,.066);
    }
    for(const [a,b,d] of seeds.slice(0,45)){
      const x=id===1?a*920:816+355*a;
      light(x,(id===1?403:236)+b*17,5+10*d,'#ffb24c',.23+.19*cos(t*4+a*184));
    }
  }
  if(id===2){fire(t,625,520,.4);vapor(t,475,194,1,true)}
  if(id===3){
    light(489,405,452,'#ff7721',.12+.036*sin(t*11)+.015*sin(t*24));
    vapor(t,543,442,.64,true);
  }
  c.globalCompositeOperation='source-over';
  if(id===1||id===2)breeze(t,id===2);
  if(id===1){
    // A small flock flies home above the roofline.
    for (let i=0;i<6;i++){
      const x=1160-(t-start)*198-42*i, y=195+Math.abs(i-2)*19+21*sin(1.4*t+.6*i);
      const beat=8*sin(t*8+i*2);
      c.beginPath();c.moveTo(x-10,y+beat);c.quadraticCurveTo(x-4,y-4,x,y);
      c.quadraticCurveTo(x+5,y-4,x+10,y+beat);c.lineWidth=2;c.strokeStyle="#15213db0";c.stroke();
    }
  }
  if(id===4){
    c.save();
    c.beginPath();
    c.moveTo(336,594);
    c.bezierCurveTo(367,428,404,409,463,405);
    c.bezierCurveTo(495,285,540,346,576,302);
    c.bezierCurveTo(619,245,654,304,700,255);
    c.bezierCurveTo(756,266,778,242,825,297);
    c.bezierCurveTo(695,353,789,445,672,424);
    c.bezierCurveTo(591,450,670,540,540,504);
    c.closePath();
    c.clip();
    frost(t-23.95);
    c.restore();
    light(872,399,120,'#fff2a2',.43*exp(-((t-32.25)**2)/.26));
  }
  c.restore();
  out.globalAlpha=opacity;out.drawImage(panel,0,0);out.globalAlpha=1;
}
let village,field,flower;
(async()=>{
  [village,field,flower]=await Promise.all(['village','field','mustard'].map(f=>loadImage(f+'.png')));
  const enc=spawn('ffmpeg',['-loglevel','error','-y','-f','rawvideo','-pix_fmt','rgba','-s',W+'x'+H,'-r','24','-i','-','-an','-c:v','libx264','-pix_fmt','yuv420p','-crf','17','-preset','veryfast','-movflags','+faststart','/tmp/halku-picture.mp4'],{stdio:['pipe','inherit','inherit']});
  const cuts=[0,6.68,11.63,18.78,23.14,33.5];
  for(let frame=0;frame<33.5*fps;frame++){
    const t=frame/fps;
    for(let i=0;i<5;i++){
      if(t>=cuts[i] && t<cuts[i+1]+.7)shot(i,t,cuts[i],cuts[i+1]-cuts[i],i?smooth((t-cuts[i])/.68):1);
    }
    if(t>4.9&&t<12.7){
      const p=(t-4.9)/7.8;
      const x=660-378*sin(PI*p*2)+99*sin(PI*p*4),y=558-419*sin(PI*p)+60*sin(PI*p*2.3);
      out.save();out.scale(W/1182,H/665);out.translate(x,y);out.rotate(t*5);
      const a=smooth(p*5)*smooth((1-p)*5);
      const g=out.createRadialGradient(0,0,0,0,0,44);
      g.addColorStop(0,'#ffffa3');g.addColorStop(.14,'#ff941acf');g.addColorStop(1,'#ff6e0000');
      out.globalCompositeOperation='screen';out.globalAlpha=a;out.fillStyle=g;out.fillRect(-44,-44,88,88);
      out.fillStyle='#fffbc8';out.beginPath();out.ellipse(0,0,3+2*sin(t*11),8,0,0,7);out.fill();out.restore();
    }
    out.fillStyle='#091c33';out.globalAlpha=1-smooth(t/.55)*smooth((33.5-t)/.8);out.fillRect(0,0,W,H);out.globalAlpha=1;
    if(!enc.stdin.write(Buffer.from(screen.data()))) await once(enc.stdin,'drain');
  }
  enc.stdin.end();
  process.exitCode=(await once(enc,'exit'))[0];
})().catch(error=>{console.error(error);process.exitCode=1});
