/* Animation follows a verified packet path. It never invents classifications. */
(()=>{
 const $=id=>document.getElementById(id),ns='http://www.w3.org/2000/svg',tree=$('ml-tree');let packet=null,run=null,lastSequence=null,motion=true,speed=1,runs=0,selected=null;
 const controls=document.createElement('div');controls.className='tree-motion-controls';controls.innerHTML='<label><input id="tree-motion-enabled" type="checkbox" checked> Signal motion</label><label>Speed <select id="tree-motion-speed"><option value="0.65">Slow</option><option value="1" selected>Normal</option><option value="1.8">Fast</option></select></label><button id="tree-replay-route" disabled>Replay received route</button>';
 document.querySelector('.tree-scroll').before(controls);
 const readout=document.createElement('div');readout.className='tree-step-readout';readout.innerHTML='<span id="tree-step-label">AWAITING VERIFIED PACKET</span><strong id="tree-step-rule">A real decision, step by step.</strong><small id="tree-step-detail">Choose a node to inspect its rule. Motion follows received data.</small>';document.querySelector('.tree-scroll').after(readout);
 $('tree-motion-enabled').onchange=e=>{motion=e.target.checked;tree.classList.toggle('motion-off',!motion);if(!motion)stop();};$('tree-motion-speed').onchange=e=>speed=Number(e.target.value);$('tree-replay-route').onclick=()=>{if(packet)begin(packet,true);};
 function stop(){run=null;tree.querySelectorAll('.tree-particle,.tree-arrival').forEach(x=>x.remove());tree.querySelectorAll('.visiting').forEach(x=>x.classList.remove('visiting'));}
 function inspect(index,p=packet){
  const model=window.spineMLLab?.model;if(!model||!p)return;const n=model.nodes[index],leaf=n[0]<0,threshold=Math.fround(n[3]);
  $('tree-step-label').textContent=(p.synthetic?'SYNTHETIC REFERENCE':'MCU PACKET')+' '+p.sequence+' / '+(leaf?'LEAF ':'NODE ')+index;
  $('tree-step-rule').textContent=leaf?['Neutral posture','Forward flexion','Backward extension','Lateral flexion','Axial rotation'][n[4]]:model.feature_names[n[0]].replaceAll('_',' ');
  $('tree-step-detail').textContent=leaf?'Reached class '+n[4]+'. This is a movement label, not a diagnosis.':`Feature ${p.features[n[0]].toFixed(3)} ${p.features[n[0]]<=threshold?'<= ':'> '}${threshold.toFixed(3)} threshold; next node ${p.features[n[0]]<=threshold?n[1]:n[2]}.`;
 }
 function begin(p,replay=false){
  stop();if(!motion||matchMedia('(prefers-reduced-motion:reduce)').matches){inspect(p.path[p.path.length-1],p);return;}
  const edges=[];for(let i=1;i<p.path.length;i++){const edge=$('tree-edge-'+p.path[i-1]+'-'+p.path[i]);if(edge)edges.push(edge);}
  if(!edges.length)return;const dot=document.createElementNS(ns,'circle');dot.setAttribute('r','4');dot.setAttribute('class','tree-particle');tree.append(dot);
  run={p,edges,dot,start:performance.now(),duration:(replay?1800:440)/speed,step:-1};runs++;
 }
 window.addEventListener('spinesense-ml-trace',e=>{
  const p=e.detail;if(!p.valid){packet=null;lastSequence=null;stop();$('tree-replay-route').disabled=true;$('tree-step-label').textContent='NO CURRENT VERIFIED TRACE';$('tree-step-rule').textContent=p.calibration===3?'Neutral calibration rejected.':'Waiting for a valid decision.';$('tree-step-detail').textContent='The signal animation pauses when calibration, sensor freshness or route checks fail.';return;}
  packet=p;$('tree-replay-route').disabled=false;if(p.sequence!==lastSequence){lastSequence=p.sequence;begin(p);}
 });
 tree.addEventListener('click',e=>{const node=e.target.closest('.tree-node');if(!node||!packet)return;tree.querySelectorAll('.inspected').forEach(x=>x.classList.remove('inspected'));node.classList.add('inspected');selected=Number(node.id.replace('tree-node-',''));inspect(selected);});
 tree.addEventListener('keydown',e=>{if(e.key==='Enter'||e.key===' '){e.preventDefault();e.target.closest('.tree-node')?.dispatchEvent(new MouseEvent('click',{bubbles:true}));}});
 function frame(t){requestAnimationFrame(frame);if(!run||document.hidden||tree.closest('.tab-panel').offsetParent===null)return;const r=run,u=Math.min(1,Math.max(0,(t-r.start)/r.duration)),at=Math.min(r.edges.length-1,Math.floor(u*r.edges.length)),local=u===1?1:u*r.edges.length-at,edge=r.edges[at],point=edge.getPointAtLength(edge.getTotalLength()*local);r.dot.setAttribute('cx',point.x);r.dot.setAttribute('cy',point.y);
  if(at!==r.step){tree.querySelectorAll('.visiting').forEach(x=>x.classList.remove('visiting'));$('tree-node-'+r.p.path[at])?.classList.add('visiting');r.step=at;if(selected===null)inspect(r.p.path[at],r.p);}
  if(u===1){const leaf=$('tree-node-'+r.p.path[r.p.path.length-1]);leaf?.classList.add('visiting');if(selected===null)inspect(r.p.path[r.p.path.length-1],r.p);r.dot.remove();run=null;}
 }requestAnimationFrame(frame);
 window.spineTreeMotion={get running(){return !!run;},get runs(){return runs;},get packetSequence(){return packet?.sequence;},get enabled(){return motion;}};
})()
