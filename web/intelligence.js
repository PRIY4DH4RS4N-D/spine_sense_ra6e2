/* Observes MCU diagnostics; never produces hardware inference from UI animation. */
(()=>{
 const $=id=>document.getElementById(id),names=['Neutral posture','Forward flexion','Backward extension','Lateral flexion','Axial rotation'];
 const featureNames=['Mean flexion','Forward peak','Extension peak','Lateral peak','Axial speed RMS','Transverse speed RMS','Acceleration variation','Flexion variation','Lateral variation'];
 const units=['°','°','°','°','°/s','°/s','g','°','°'],scales=[60,90,60,60,90,90,.15,30,30];
 let info=null,lastState=null,region=0,lastSeq=null,lastClass=null,transitions=[];
 const zoom=document.createElement('div');zoom.className='ml-tree-tools';zoom.innerHTML='<label for="ml-tree-zoom">Tree zoom</label><input id="ml-tree-zoom" type="range" min="320" max="1500" step="10" value="1000" aria-label="Decision tree zoom"><button id="ml-tree-fit" type="button">Fit tree</button><span>Zoom to read rules; scroll to explore</span>';document.querySelector('.tree-scroll').before(zoom);
 const tree=$('ml-tree');tree.style.minWidth='0';$('ml-tree-zoom').oninput=e=>{tree.style.width=e.target.value+'px';tree.style.minWidth=e.target.value+'px';};$('ml-tree-fit').onclick=()=>{tree.style.width='100%';tree.style.minWidth='0';document.querySelector('.tree-scroll').scrollLeft=0;};
 const number=(v,n=1)=>Number.isFinite(v)?v.toFixed(n):'—';
 $('ml-features').innerHTML=featureNames.map((n,i)=>`<article class="feature-card"><span>${n}</span><strong id="feature-value${i}">—<small>${units[i]}</small></strong><div class="feature-track"><i id="feature-bar${i}"></i></div></article>`).join('');
 document.querySelectorAll('[data-feature-region]').forEach(b=>b.onclick=()=>{region=Number(b.dataset.featureRegion);document.querySelectorAll('[data-feature-region]').forEach(x=>x.classList.toggle('selected',x===b));if(lastState)render(lastState);});
 function drawTree(){
  const model=info.model,nodes=model.nodes,positions={},depths={};let leaves=0;
  function visit(i,depth){depths[i]=depth;const n=nodes[i];let x;if(n[0]<0)x=leaves++;else x=(visit(n[1],depth+1)+visit(n[2],depth+1))/2;positions[i]={x,y:depth};return x;}
  visit(0,0);for(const p of Object.values(positions)){p.x=42+p.x/Math.max(1,leaves-1)*916;p.y=36+p.y*82;}
  let edges='',boxes='';
  nodes.forEach((n,i)=>{const p=positions[i];if(n[0]>=0)for(const child of [n[1],n[2]]){const c=positions[child];edges+=`<path id="tree-edge-${i}-${child}" class="tree-edge" d="M${p.x} ${p.y+24} C${p.x} ${p.y+47},${c.x} ${c.y-35},${c.x} ${c.y-14}"/>`;}
   const label=n[0]<0?names[n[4]].replace(' posture','').replace(' flexion','').replace(' extension','').replace(' rotation',''):model.feature_names[n[0]].replace('upper_','U · ').replace('middle_','M · ').replace('lower_','L · ').replace('_rms_dps',' RMS').replace('_deg','').replace('_g','').replaceAll('_',' ');
   boxes+=`<g id="tree-node-${i}" tabindex="0" role="button" class="tree-node ${n[0]<0?'leaf':''}" transform="translate(${p.x-35},${p.y-14})"><title>${i}: ${n[0]<0?names[n[4]]:model.feature_names[n[0]]+' ≤ '+n[3]}</title><rect width="70" height="39" rx="7"/><text class="tree-id" x="7" y="10">${n[0]<0?'LEAF':'NODE'} ${i}</text><text x="7" y="22" textLength="56" lengthAdjust="spacingAndGlyphs">${label}</text>${n[0]>=0?`<text x="7" y="33">≤ ${number(n[3],2)}</text>`:''}</g>`;
  });$('ml-tree').innerHTML=edges+boxes;$('ml-hash').textContent=model.sha256.slice(0,16);
 }
 function evaluation(){
  $('ml-evaluation').innerHTML=['Decision Tree','Random Forest'].map(name=>{const test=info.evaluation[name].test,noise=info.stress.probes.extra_noise.models[name],shift=info.stress.probes.unmodelled_acceleration_and_offset.models[name];
   return `<article class="evaluation-card"><h3>${name} <span class="caption">${name==='Decision Tree'?'ON BOARD':'OFFLINE COMPARISON'}</span></h3><strong class="eval-score">${(test.accuracy*100).toFixed(2)}%</strong><p>Clean synthetic held-out accuracy · ${test.windows.toLocaleString()} windows<br>Macro F1 ${(test.macro_f1*100).toFixed(2)}% · session-separated split</p>${[['Clean synthetic',test.accuracy],['Added noise',noise.accuracy],['Acceleration + offset shift',shift.accuracy]].map(([label,v],i)=>`<div class="eval-row ${i?'stress':''}"><div><span>${label}</span><b>${(v*100).toFixed(1)}%</b></div><div class="eval-bar"><i style="width:${v*100}%"></i></div></div>`).join('')}</article>`;
  }).join('');
 }
 function render(s){
  lastState=s;const m=s.ml||{},v=s.v1||{},fresh=!!m.fresh,modelMatched=!!info&&info.model.sha256.slice(0,16)===m.model_hash,valid=fresh&&s.all_ready&&v.fresh&&v.calibration===2&&modelMatched&&m.raw_class>=0&&!m.quality_flags&&m.route_matches_export,stable=fresh?m.stable_class:-1;
  $('ml-origin').textContent=s.synthetic?'SYNTHETIC REPLAY':fresh?'RA6E2 · LIVE TRACE':'WAITING FOR MCU TRACE';
  document.querySelector('.ml-hero .eyebrow').textContent=s.synthetic?'HOST REFERENCE MOVEMENT':'CURRENT STABLE MOVEMENT';
  $('ml-class').textContent=!s.all_ready?'Waiting for sensors.':v.calibration===3?'Neutral calibration rejected.':v.calibration!==2?'Set your neutral.':!fresh?'Waiting for a window.':m.quality_flags?'Signal window rejected.':stable<0?'Building agreement.':names[stable];
  $('ml-explainer').textContent=v.calibration===3?'Sensor stillness validation failed. Rest the sensors securely and use Live > Set neutral. Live decisions wait for accepted calibration.':!fresh?'No live trace is animated without a current diagnostic packet.':m.quality_flags?'Input quality gate rejected the window. Inference and physical alerts wait for valid data.':`Raw tree: ${names[m.raw_class]||'unavailable'}. ${s.synthetic?'Host reference on synthetic data; firmware stability guards are not exercised.':'Three agreeing outputs adopt a new label. Isolated changes are held; four consecutive disagreements clear an old label.'}`;
  $('ml-vote').textContent='Raw leaf vote '+(fresh?(m.leaf_vote*100).toFixed(1)+'%':'—');$('ml-stability').textContent=s.synthetic?'Stability guard: board only':`Agreement ${fresh?m.streak:'—'} / 3`;$('ml-time').textContent='Compute '+(s.synthetic?'host replay / not timed':fresh?number(m.compute_us,0)+' µs':'—');
  document.querySelector('.ml-pulse-art').dataset.live=valid;
  $('ml-hardware-live').textContent=valid&&!s.synthetic&&Number.isFinite(m.compute_us)&&Number.isFinite(m.cycles)?`${(m.compute_us/1000).toFixed(3)} ms · ${m.cycles.toLocaleString()} cycles`:s.synthetic?'Synthetic replay':'Awaiting a valid board trace';
  $('ml-input-status').textContent=`${s.ready||0} / 3 IMUs`;$('ml-window-status').textContent=`${v.window_samples||0} / 100 samples`;$('ml-window-fill').style.width=(v.window_samples||0)+'%';$('ml-guard-status').textContent=s.synthetic?'Reference only; guard not exercised':!fresh?'Awaiting quality data':m.quality_flags?'Quality gate rejected':`${m.streak}/3 agreeing outputs`;$('ml-alert-status').textContent=v.configured?(v.alert?'Configured limit reached':number(v.non_neutral_s||0)+' s beyond neutral'):'User plan disabled';
  [['input',s.all_ready],['window',v.window_samples===100],['features',valid],['tree',valid],['guard',!s.synthetic&&valid&&stable>=0],['alert',v.configured&&v.fresh]].forEach(([id,on])=>$('ml-stage-'+id).classList.toggle('active',!!on));
  document.querySelectorAll('.tree-node.current,.tree-edge.current').forEach(x=>x.classList.remove('current'));
  if(valid&&m.path){m.path.forEach((id,i)=>{$('tree-node-'+id)?.classList.add('current');if(i)$(`tree-edge-${m.path[i-1]}-${id}`)?.classList.add('current');});}
  $('ml-route-status').textContent=!fresh?'NO CURRENT TRACE':m.quality_flags?'WINDOW REJECTED':m.route_matches_export?'ROUTE VERIFIED':'ROUTE MISMATCH';
  $('ml-route-detail').textContent=valid?`Packet ${m.sequence} · leaf ${m.leaf} · path ${m.path.join(' → ')} · ${m.source}`:fresh?'No route highlighted. The diagnostic vector is rejected or does not match the exported model.':'A stale route is cleared automatically. Waiting for the next board packet.';
  const quality=[['Three fresh sensors',s.all_ready],['Calibration accepted',v.fresh&&v.calibration===2],['Finite sensor values',fresh&&!(m.quality_flags&1)],['No sensor clipping',fresh&&!(m.quality_flags&6)],['Gravity signal available',fresh&&!(m.quality_flags&8)],['Exported tree route matches',valid]];
  $('ml-quality-list').innerHTML=quality.map(([title,good])=>`<div class="quality-check" data-good="${!!good}"><span>${title}</span><b>${s.synthetic?'REPLAY':good?'PASS':fresh?'WAIT / CHECK':'WAIT'}</b></div>`).join('');
  for(let i=0;i<9;i++){const value=valid?m.features[region*9+i]:null;$('feature-value'+i).innerHTML=(value===null?'—':number(value,i===6?4:2))+`<small>${units[i]}</small>`;$('feature-bar'+i).style.width=(value===null?0:Math.min(100,Math.abs(value)/scales[i]*100))+'%';}
  if(fresh&&m.sequence!==lastSeq){lastSeq=m.sequence;if(stable>=0&&stable!==lastClass){lastClass=stable;transitions.unshift({label:names[stable],at:new Date().toLocaleTimeString([],{hour:'2-digit',minute:'2-digit',second:'2-digit'})});transitions=transitions.slice(0,10);$('ml-journal').innerHTML=transitions.map(x=>`<div class="ml-event"><span>${x.label}</span><time>${x.at}</time></div>`).join('');}}
  window.dispatchEvent(new CustomEvent('spinesense-ml-trace',{detail:{valid,sequence:m.sequence,path:m.path,features:m.features,rawClass:m.raw_class,synthetic:s.synthetic,calibration:v.calibration}}));
 }
 fetch('model-info.json').then(r=>r.json()).then(data=>{info=data;drawTree();evaluation();if(lastState)render(lastState);}).catch(()=>{$('ml-route-detail').textContent='Model metadata unavailable; no decision path will be claimed.';});
 window.addEventListener('spinesense-state',e=>render(e.detail));
 window.spineMLLab={get model(){return info?.model;},get metadataReady(){return !!info;},get liveTrace(){return !!lastState?.ml?.fresh;},get trace(){return lastState?.ml;}};
})();
