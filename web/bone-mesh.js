/* Procedural anatomical illustration. Geometry is not a patient scan. */
import * as THREE from 'three';
let surface;
export function boneSurface(){
 if(surface)return surface;
 const c=document.createElement('canvas');c.width=c.height=256;const x=c.getContext('2d'),im=x.createImageData(256,256);let seed=7251;
 const rnd=()=>{seed=(Math.imul(seed,1664525)+1013904223)>>>0;return seed/4294967296;};
 for(let i=0;i<im.data.length;i+=4){const v=209+rnd()*32-(rnd()>.968?35:0);im.data[i]=v;im.data[i+1]=v*.968;im.data[i+2]=v*.87;im.data[i+3]=255;}
 x.putImageData(im,0,0);surface=new THREE.CanvasTexture(c);surface.wrapS=surface.wrapT=THREE.RepeatWrapping;surface.colorSpace=THREE.SRGBColorSpace;return surface;
}
export function boneMaterial(){return new THREE.MeshPhysicalMaterial({color:0xf5e6cd,map:boneSurface(),bumpMap:boneSurface(),bumpScale:.000085,roughness:.68,metalness:0,clearcoat:.12,clearcoatRoughness:.65});}
const outline=new THREE.Shape();outline.moveTo(-.9,.2);outline.bezierCurveTo(-1.05,.92,-.46,1.08,0,1.0);outline.bezierCurveTo(.72,1.05,1.12,.68,.95,.12);outline.bezierCurveTo(.87,-.6,.46,-.78,0,-.67);outline.bezierCurveTo(-.5,-.79,-1.03,-.52,-.9,.2);
const bodyGeometry=new THREE.ExtrudeGeometry(outline,{depth:.65,bevelEnabled:true,bevelSegments:3,steps:1,bevelSize:.09,bevelThickness:.07,curveSegments:18});bodyGeometry.translate(0,0,-.325);bodyGeometry.rotateX(Math.PI/2);
const sphere=new THREE.SphereGeometry(1,20,14),Y=new THREE.Vector3(0,1,0);
function lobe(group,material,scale,position){const m=new THREE.Mesh(sphere,material);m.scale.set(...scale);m.position.set(...position);m.castShadow=m.receiveShadow=true;group.add(m);return m;}
export function createVertebra(size,material=boneMaterial()){
 const group=new THREE.Group();const body=new THREE.Mesh(bodyGeometry,material);body.scale.set(size,size,size*.77);body.castShadow=body.receiveShadow=true;group.add(body);
 const arch=new THREE.Mesh(new THREE.TorusGeometry(size*.68,size*.17,9,28,Math.PI*1.63),material);arch.rotation.x=Math.PI/2;arch.rotation.z=-Math.PI*.315;arch.position.z=-size*.88;group.add(arch);arch.castShadow=true;
 for(const side of[-1,1]){
  lobe(group,material,[size*.24,size*.28,size*.58],[side*size*.56,0,-size*.63]);
  const p=lobe(group,material,[size*.89,size*.145,size*.23],[side*size*1.16,-size*.09,-size*.9]);p.rotation.y=side*.18;p.rotation.z=side*.08;
  const facet=lobe(group,material,[size*.25,size*.38,size*.24],[side*size*.58,size*.27,-size*1.02]);facet.rotation.x=-.27;
 }
 const spinous=lobe(group,material,[size*.20,size*.20,size*.85],[0,-size*.19,-size*1.63]);spinous.rotation.x=-.20;
 const endplate=new THREE.Mesh(new THREE.CylinderGeometry(size*.79,size*.79,size*.04,28),material);endplate.scale.z=.76;endplate.position.set(0,size*.37,size*.10);group.add(endplate);
 return group;
}
export function orientAlong(group,a,b){group.quaternion.setFromUnitVectors(Y,b.clone().sub(a).normalize());}
