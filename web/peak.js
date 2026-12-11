(()=>{
 const $=id=>document.getElementById(id),intro=$('intro');let start=0,raf=0,lastDuration=0,timer=0;
 const phases=[['01 / SENSE','Three points of awareness. A new view of movement.'],['02 / CONNECT','Upper. Middle. Lower. One connected perspective.'],['03 / UNDERSTAND','A live spine. An open view into on-board intelligence.'],['04 / MOVE','Your reference. Your settings. Your movement studio.']];
 let played=false;
 function finish(){if(intro.hidden)return;lastDuration=performance.now()-start;intro.hidden=true;cancelAnimationFrame(raf);clearTimeout(timer);document.body.classList.remove('studio-reveal');requestAnimationFrame(()=>document.body.classList.add('studio-reveal'));}
 function frame(now){if(intro.hidden)return;const elapsed=Math.max(0,now-start),phase=Math.min(3,Math.floor(elapsed/2500));intro.dataset.phase=phase;intro.classList.toggle('cinema-exit',elapsed>9200);$('intro-phase').textContent=phases[phase][0];$('intro-copy').textContent=phases[phase][1];$('intro-progress').style.width=Math.min(100,elapsed/100)+'%';$('intro-remaining').textContent=Math.max(0,Math.ceil((10000-elapsed)/1000))+' s';if(elapsed>=10000)finish();else raf=requestAnimationFrame(frame);}
 function play(){cancelAnimationFrame(raf);clearTimeout(timer);intro.classList.remove('cinema-exit');intro.hidden=false;start=performance.now();intro.dataset.phase=0;$('intro-progress').style.width='0';timer=setTimeout(finish,10000);raf=requestAnimationFrame(frame);}
 $('skip-intro').onclick=finish;$('intro-next').onclick=finish;document.addEventListener('keydown',e=>{if(e.key==='Escape')finish();});
 window.SpineIntro={play,finish,playOnEntry(){if(!played){played=true;play();}},get durationMs(){return lastDuration;},get elapsedMs(){return intro.hidden?lastDuration:Math.max(0,performance.now()-start);},get active(){return !intro.hidden;}};
 const theme=localStorage.getItem('spinesense.theme5')||'ocean';document.body.dataset.theme=theme;
 const chooser=document.createElement('div');chooser.className='theme-control';chooser.setAttribute('aria-label','Color palette');chooser.innerHTML='<span class="caption">PALETTE</span>'+['ocean','forest','plum','wine'].map(t=>`<button data-theme="${t}" class="${theme===t?'selected':''}">${t[0].toUpperCase()+t.slice(1)}</button>`).join('');document.querySelector('#tab-settings .section-intro').after(chooser);
 chooser.querySelectorAll('button').forEach(b=>b.onclick=()=>{document.body.dataset.theme=b.dataset.theme;localStorage.setItem('spinesense.theme5',b.dataset.theme);chooser.querySelectorAll('button').forEach(x=>x.classList.toggle('selected',x===b));});
 $('anatomy-open-spine').onclick=()=>document.querySelector('[data-tab=live]').click();
})();
