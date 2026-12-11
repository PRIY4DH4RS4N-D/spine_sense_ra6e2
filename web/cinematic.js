/* A ten-second product film rendered in 3D; independent of live measurements. */
import * as THREE from 'three';
import {createVertebra,boneMaterial} from './bone-mesh.js';
const intro=document.getElementById('intro'),host=document.createElement('div');host.className='cinema-webgl';host.setAttribute('aria-hidden','true');intro.prepend(host);
const scene=new THREE.Scene();scene.background=new THREE.Color('#051b18');scene.fog=new THREE.FogExp2('#051b18',.65);
const camera=new THREE.PerspectiveCamera(31,1,.005,5);let renderer;
try{renderer=new THREE.WebGLRenderer({antialias:true,powerPreference:'high-performance'});renderer.setPixelRatio(Math.min(devicePixelRatio,1.35));renderer.outputColorSpace=THREE.SRGBColorSpace;renderer.toneMapping=THREE.ACESFilmicToneMapping;renderer.toneMappingExposure=1.1;renderer.shadowMap.enabled=true;renderer.shadowMap.type=THREE.PCFSoftShadowMap;host.append(renderer.domElement);intro.dataset.renderer='webgl';}catch{intro.dataset.renderer='unavailable';}
scene.add(new THREE.HemisphereLight(0xb8d8c3,0x071610,1.6));
for(const [p,c,power]of [[[.35,.65,.4],0xffecd2,4.2],[[-.28,.3,-.3],0x6cd9b4,3.6],[[.2,.1,-.2],0xc7e8ff,1.8]]){const l=new THREE.DirectionalLight(c,power);l.position.set(...p);if(p[0]>.3){l.castShadow=true;l.shadow.mapSize.set(1024,1024);l.shadow.camera.left=-.2;l.shadow.camera.right=.2;l.shadow.camera.top=.6;l.shadow.camera.bottom=-.1;l.shadow.camera.near=.01;l.shadow.camera.far=2;l.shadow.bias=-.0001;}scene.add(l);}
const root=new THREE.Group();scene.add(root);const material=boneMaterial(),discMaterial=new THREE.MeshPhysicalMaterial({color:0x78a798,roughness:.3,clearcoat:.7,metalness:.08}),bones=[],discs=[];
for(let i=0;i<29;i++){
 const y=i/28*.44,z=.022*Math.sin(i/28*Math.PI*2),size=i<9?.012:i<21?.010:.008;
 const g=createVertebra(size,material);g.userData.base=new THREE.Vector3(0,y,z);g.position.copy(g.userData.base);root.add(g);bones.push(g);
 if(i<28){const d=new THREE.Mesh(new THREE.CylinderGeometry(size*.83,size*.85,.0038,28),discMaterial);d.position.set(0,y+.0076,z);root.add(d);discs.push(d);}
}
const anchors=[4,14,21].map((j,i)=>{const g=new THREE.Group(),color=[0x9edb9c,0xd3b7e4,0xffb081][i];const glow=new THREE.Mesh(new THREE.SphereGeometry(.004,18,12),new THREE.MeshStandardMaterial({color,emissive:color,emissiveIntensity:1.4}));g.add(glow);const ring=new THREE.Mesh(new THREE.TorusGeometry(.0105,.00045,8,42),new THREE.MeshBasicMaterial({color,transparent:true,opacity:.6}));g.add(ring);g.position.copy(bones[j].position).add(new THREE.Vector3(0,0,.025));root.add(g);return g;});
const scan=new THREE.Mesh(new THREE.TorusGeometry(.065,.00055,8,70),new THREE.MeshBasicMaterial({color:0xa5eab3,transparent:true,opacity:.6}));scan.rotation.x=Math.PI/2;root.add(scan);
const floor=new THREE.Mesh(new THREE.CircleGeometry(.55,64),new THREE.MeshStandardMaterial({color:0x073b2c,roughness:.3,metalness:.34}));floor.rotation.x=-Math.PI/2;floor.position.y=-.03;floor.receiveShadow=true;scene.add(floor);
const dustPositions=[];for(let i=0;i<160;i++)dustPositions.push(Math.sin(i*41.47)*.5,(i*1.618%1)*.8-.1,Math.cos(i*15.82)*.4);
const dust=new THREE.Points(new THREE.BufferGeometry().setAttribute('position',new THREE.Float32BufferAttribute(dustPositions,3)),new THREE.PointsMaterial({color:0xcce7c4,size:.00065,transparent:true,opacity:.28}));scene.add(dust);
const smooth=x=>{x=Math.max(0,Math.min(1,x));return x*x*(3-2*x);};let last=0,frames=0;
let renderWidth=0,renderHeight=0;
function resize(){const w=host.clientWidth,h=host.clientHeight;if(!w||!h)return false;
 if(w!==renderWidth||h!==renderHeight){renderer.setSize(w,h,false);camera.aspect=w/h;camera.updateProjectionMatrix();renderWidth=w;renderHeight=h;}
 return true;
}
function render(t){requestAnimationFrame(render);if(!renderer||intro.hidden||document.hidden||t-last<30)return;last=t;
 if(!resize())return;
 const u=Math.min(1,(window.SpineIntro?.elapsedMs||0)/10000),reduced=matchMedia('(prefers-reduced-motion:reduce)').matches,wide=innerWidth>760,opening=smooth(u/.23),assembly=smooth((u-.22)/.33),ending=smooth((u-.72)/.28);
 root.position.x=wide?.10:0;root.rotation.y=reduced?-.45:-1.3+opening*.85+assembly*.9+ending*.2;root.rotation.z=reduced?0:Math.sin(u*Math.PI)*-.04;
 bones.forEach((g,i)=>{g.position.copy(g.userData.base);const amount=reduced?0:(1-assembly)*smooth((u-.13)/.13);g.position.x+=Math.sin(i*2.4)*amount*.024;g.position.y+=(i-14)*amount*.0015;g.rotation.z=(1-assembly)*amount*Math.sin(i)*.17;});
 discs.forEach((d,i)=>{d.visible=reduced||u>.18;d.position.copy(bones[i].position).lerp(bones[i+1].position,.5);});
 const pull=reduced?1:smooth((u-.10)/.65),distance=(wide?.145:.19)+(wide?.73:.91)*pull;
 camera.position.set((wide?.12:.015)+.06*(1-pull),.23+.06*(1-pull),distance);camera.lookAt(wide?.09:0,wide?.235:.30,0);
 scan.position.y=.44*(reduced?.5:(u*1.7)%1);scan.material.opacity=reduced?0:.55*Math.sin(Math.min(1,u/.1)*Math.PI/2)*(1-ending);
 anchors.forEach((g,i)=>{const k=reduced?1:smooth((u-.44-i*.07)/.1);g.scale.setScalar(k);});dust.rotation.y=t*.000012;
 renderer.render(scene,camera);frames++;
}requestAnimationFrame(render);
window.spineCinema={get webgl(){return !!renderer;},get frames(){return frames;},get cameraPosition(){return camera.position.toArray();},boneCount:29,measuredData:false};
