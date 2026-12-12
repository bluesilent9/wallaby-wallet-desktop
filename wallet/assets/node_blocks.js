/* AGPL-3.0. Adapted from Mempool's blockchain-blocks.component.ts and
 * component template; copyright 2019-2026 Mempool contributors.
 * Angular StateService/CacheService are replaced by Wallaby node snapshots.
 * Corresponding source and original component: /source.zip. */
(function(root){'use strict';
// Compact display only; the node's full rate remains in data and the hover text.
function displayRate(value){const fees=typeof module!=='undefined'&&module.exports?require('./fees.js'):root.WallabyFees;return fees.displayRate(value);}
function blockStyle(block,index,width=125){
 const padding=.24*width,offset=width+padding;
 // Upstream getStyleForBlock's weight-driven fill and placement.
 const free=100-(Number(block.weight||0)/4000000)*100;
 return {left:offset*index+'px',background:`linear-gradient(var(--secondary) ${Math.max(0,free)}%,var(--mainnet-alt) ${Math.max(0,free)}%,var(--primary) 100%)`};
}
function volumeGeometry(weight){
 const fraction=weight===null||weight===undefined?null:Math.max(0,Math.min(1,Number(weight)/4000000));
 const y=164-120*(fraction||0),back=y-24;
 return {fraction,front:`28,${y} 148,${y} 148,164 28,164`,side:`8,${back} 28,${y} 28,164 8,140`,top:`8,${back} 128,${back} 148,${y} 28,${y}`};
}
const art='/assets/mempool-render/';
const atlases={red:[11,10],green:[11,10],well:[8,1],drain:[11,1],floor:[1,1]};
function spriteFrame(node,kind,frame){
 if(node.dataset.sprite===kind+':'+frame)return;
 const [columns,rows]=atlases[kind],column=frame%columns,row=Math.floor(frame/columns);
 node.dataset.sprite=kind+':'+frame;
 node.style.backgroundImage='url('+art+kind+'.webp)';
 node.style.backgroundSize=(100*columns)+'% '+(100*rows)+'%';
 node.style.backgroundPosition=(columns>1?column*100/(columns-1):0)+'% '+(rows>1?row*100/(rows-1):0)+'%';
}
function level(weight){
 const fraction=volumeGeometry(weight).fraction;
 return Number.isFinite(fraction)?Math.round(fraction*100):0;
}
function volume(el,weight,pending){
 const fill=level(weight),node=el('div',{class:'block-volume','aria-hidden':'true','data-fill':fill,
  style:'--bubble-travel:-'+Math.round(fill*.78)+'px;--surface-y:'+(67.4-fill*.458)+'%'});
 const frame=el('div',{class:'cube-frame'});
 spriteFrame(frame,pending?'red':'green',fill);
 node.append(frame);
 if(pending?fill>=15:fill>=20)node.append(el('i',{class:'cube-bubble'}));
 if(fill>0&&fill<100)node.append(el('i',{class:'cube-ripple'}));
 if(pending)node.append(el('i',{class:'cube-foam'}));
 return node;
}
const DRAIN_MS=500;
function riseDuration(previous,weight){
 const from=volumeGeometry(previous).fraction||0,to=volumeGeometry(weight).fraction||0;
 return 2000*Math.abs(to-from);
}
function playFrames(cube,duration,delay,draw,done){
 const sequence=(cube._frames||0)+1;cube._frames=sequence;
 const start=performance.now()+delay;
 function update(now){
  if(!cube.isConnected||cube._frames!==sequence)return;
  const elapsed=Math.max(0,Math.min(duration,now-start));
  draw(elapsed);
  if(elapsed<duration)requestAnimationFrame(update);else done?.();
 }
 draw(0);
 requestAnimationFrame(update);
}
function riseFrame(panel,frame,elapsed,duration,from,to,projected=true){
 const progress=duration?Math.min(1,elapsed/duration):1;
 const fill=progress===1?to:Math.round(from+(to-from)*progress);
 const fromFloor=projected&&from===0&&to>0;
 spriteFrame(frame,fromFloor&&fill>0&&fill<8&&progress<1?'well':projected?'red':'green',
  fromFloor&&fill>0&&fill<8&&progress<1?fill-1:fill);
 const foam=panel.querySelector('.cube-foam');
 if(foam){
  const aeration=fromFloor&&progress<1?Math.max(0,Math.min(elapsed/55,(280-elapsed)/160,1)):0;
  foam.style.opacity=String(aeration);
  if(aeration>0)foam.style.top=(67.4-fill*.458)+'%';
 }
}
function playTransfer(cube,el,previous,weight,settle){
 const panel=cube.querySelector('.block-volume'),frame=panel.querySelector('.cube-frame');
 const floor=el('div',{class:'cube-frame cube-floor-splash'});
 const oldLevel=level(previous),newLevel=level(weight),rise=settle?riseDuration(0,weight):0;
 spriteFrame(floor,'floor',0);panel.prepend(floor);
 panel.classList.add('cube-draining','cube-refilling');
 playFrames(cube,DRAIN_MS+rise,0,elapsed=>{
  if(elapsed<DRAIN_MS){
   const drain=elapsed/DRAIN_MS;
   spriteFrame(frame,'drain',Math.min(10,Math.floor(drain*11)));
   frame.style.transform='translateY('+Math.max(0,drain-.37)*46+'px) scaleY('+Math.max(.024,oldLevel/100)+')';
   frame.style.opacity=oldLevel?String(Math.min(1,(1-drain)*2)):'0';
  }else if(settle){
   if(floor.isConnected){
    floor.remove();panel.classList.remove('cube-draining');
    frame.style.transform='';frame.style.opacity='';
   }
   riseFrame(panel,frame,elapsed-DRAIN_MS,rise,0,newLevel);
  }
 },()=>{
  panel.classList.remove('cube-refilling');
  if(!settle)frame.remove();
 });
}
function fillTo(cube,previous,weight,delay){
 const panel=cube.querySelector('.block-volume'),frame=panel.querySelector('.cube-frame');
 const target=level(weight),start=level(previous);
 if(!frame||start===target)return;
 const duration=riseDuration(previous,weight);
 panel.classList.add('cube-refilling');
 playFrames(cube,duration,delay,elapsed=>riseFrame(panel,frame,elapsed,duration,start,target,cube.classList.contains('projected-block')),
  ()=>panel.classList.remove('cube-refilling'));
}
function markerIndex(blocks,height){return blocks.findIndex(b=>b.height===height);}
function confirmations(data,state){
 const known=state.tracked;if(!known||known.status!=='confirmed')return 0;
 if(Number.isSafeInteger(known.confirmations)&&known.confirmations>0)return known.confirmations;
 const tip=Number(data.recent_blocks?.[0]?.height),height=Number(known.block_height);return Number.isSafeInteger(tip)&&Number.isSafeInteger(height)?Math.max(0,tip-height+1):0;
}
function transactionNotFound(data){
 if(data?.available!==false||data.kind!=='transaction')return false;
 if(data.status==='not_found')return true;
 // Server 53's explorer relays the exact Bitcoin Core diagnostic from
 // each queried node. Unlike the no-txindex diagnostic, this means the
 // node looked for both mempool and blockchain evidence.
 const detail=String(data.message||'').split('getrawtransaction unavailable from connected nodes. ')[1];
 return !!detail&&detail.split('; ').every(row=>/^[^:\n;]+: No such mempool or blockchain transaction(?:\. Use gettransaction for wallet transactions\.)?\.?$/i.test(row));
}
function confirmationClock(el,data,state){
 const entered=(state.input||'').trim().toLowerCase();
 if(!/^[0-9a-f]{64}$/.test(entered))return null;
 const count=state.tracked?.txid===entered?confirmations(data,state):0;
 const missing=!data.network_error&&!state.broadcast?.lookupPending&&
  state.explorer?.query?.toLowerCase()===entered&&transactionNotFound(state.explorer);
 const unconfirmed=state.tracked?.txid===entered&&state.tracked.status==='mempool';
 const label=count>0||unconfirmed?count.toLocaleString('en-AU')+' Confirmation'+(count===1?'':'s'):
  missing?'Transaction not found':state.tracking||state.broadcast?.lookupPending&&state.broadcast.txid===entered?'Checking transaction…':'Transaction status unavailable';
 const tone=count>=6?'green':count>=3?'amber':count>0?'red':unconfirmed?'unconfirmed':missing?'missing':'empty';
 const face=el('div',{class:'confirmation-clock clock-'+tone,role:'img',tabindex:0,'aria-label':label,'data-confirmations':count,style:'--confirmation-sweep:'+Math.min(6,count)*60+'deg'});
 const make=(tag,attrs)=>{if(typeof document==='undefined')return el(tag,attrs);const n=document.createElementNS('http://www.w3.org/2000/svg',tag);for(const[k,v]of Object.entries(attrs))n.setAttribute(k,v);return n;};
 const ticks=make('svg',{viewBox:'0 0 100 100','aria-hidden':'true',class:'confirmation-ticks'});ticks.append(make('circle',{cx:50,cy:50,r:48,fill:'none'}));
 for(let i=0;i<12;i++){const a=i*Math.PI/6;ticks.append(make('path',{d:'M'+(50+42*Math.sin(a))+','+(50-42*Math.cos(a))+'L'+(50+47*Math.sin(a))+','+(50-47*Math.cos(a))}));}face.append(ticks);
 face.append(el('span',{class:'confirmation-tip',role:'tooltip'},label));return face;
}
function view({el,button,data,state,changed,initialMotion=true}){
 const section=el('section',{class:'node-block-panel','aria-label':'Pending and mined blocks'});
 const empty=data.mempool_transactions===0;
 const waiting=(fault)=>data.initial_wait&&!fault?'LOADING':'UNAVAILABLE';
 const pending=Array.from({length:3},(_,i)=>data.projected_blocks?.[i]||
  {placeholder:empty?'EMPTY':waiting(data.projection_error||data.network_error),weight:empty?0:null});
 const mined=Array.from({length:3},(_,i)=>data.recent_blocks?.[i]||
  {placeholder:waiting(data.block_error||data.network_error),weight:null});
 const top=el('div',{class:'node-block-title'},el('h2',{},'Your node’s block view'));
 const content=el('div',{class:'node-block-track'}),future=el('div',{class:'node-block-half pending-blocks'}),past=el('div',{class:'node-block-half mined-blocks'});
 const create=(b,i,isPending)=>{
  if(b.placeholder){
   const loading=b.placeholder==='LOADING',overlay=loading||b.placeholder==='UNAVAILABLE';
   const cube=el('div',{class:'bitcoin-block '+(isPending?'projected-block':'mined-block'),
    'data-placeholder':b.placeholder,'data-block-height':isPending?'pending-'+i:'missing-'+i},
    overlay?el('span',{class:'node-block-main '+(loading?'node-block-loading':'node-block-unavailable')},b.placeholder):
    el('strong',{class:'node-block-number'},b.placeholder));
   if(overlay){
    if(isPending&&state.mode!=='size')cube.append(el('span',{class:'node-block-rate-unit loading-spacer','aria-hidden':'true'}));
    cube.append(el('span',{class:'transaction-count loading-spacer','aria-hidden':'true'}),
      el('span',{class:'time-difference loading-spacer','aria-hidden':'true'}));
   }
   cube._cardSnapshot=JSON.stringify([b,i,isPending]);
   cube.append(volume(el,0,isPending));
   return cube;
  }
  const rate=b.median_rate,known=state.tracked,marked=known&&(isPending?(known.status==='mempool')&&i===0:known.status==='confirmed'&&known.block_height===b.height&&(!known.block_hash||known.block_hash===b.hash));
  const cube=el('div',{class:'bitcoin-block '+(isPending?'projected-block':'mined-block'),'data-block-height':isPending?'pending-'+i:b.height,'data-weight':b.weight??'',tabindex:0},el('strong',{class:'node-block-number'},isPending?'Next '+(i+1):Number(b.height).toLocaleString('en-AU')),el('span',{class:'node-block-main'},state.mode==='size'?(b.vsize?Math.round(b.vsize/1000)+' kvB':b.size?Math.round(b.size/1000)+' kB':'Size unavailable'):isPending?el('span',{class:'node-block-rate'},displayRate(rate)):new Date(b.timestamp*1000).toLocaleTimeString('en-AU',{hour:'2-digit',minute:'2-digit',hour12:false})),isPending&&state.mode!=='size'?el('span',{class:'node-block-rate-unit'},'sats/vB'):null,el('span',{class:'transaction-count'},b.tx_count!==null&&b.tx_count!==undefined?Number(b.tx_count).toLocaleString('en-AU')+' transactions':''),el('span',{class:'time-difference'},isPending?'~'+b.estimated_minutes+' minutes':new Date(b.timestamp*1000).toLocaleDateString('en-AU')));
  cube._cardSnapshot=JSON.stringify([b,i,isPending,state.mode,marked?known.txid:null]);
  cube.append(volume(el,b.weight,isPending));
  if(marked)cube.append(el('span',{class:'node-track-marker',title:known.txid,role:'img','aria-label':'Tracked transaction'},
    el('span',{class:'marker-prism','aria-hidden':'true'})));
  cube.title=isPending?'Estimated rate: '+(rate??'unavailable')+' sats/vB. Projected from ancestor packages in the local mempool; confirmation timing is uncertain.':b.hash;
  return cube;
 };
 future.append(el('div',{class:'block-half-label'},'PENDING · ESTIMATED'),...pending.map((b,i)=>create(b,i,true)));
 past.append(el('div',{class:'block-half-label'},'MINED LOCAL TIME'),...mined.map((b,i)=>create(b,i,false)));
 const mode=button(state.mode==='size'?'Show time / fees':'Show sizes','outline',()=>{state.mode=state.mode==='size'?'fees':'size';changed();});
 const centre=el('div',{class:'node-block-divider'},el('div',{class:'block-controls'},confirmationClock(el,data,state),mode));content.append(future,centre,past);section.append(top,content);
 if(state.tracked?.status==='mempool')section.append(el('p',{class:'subtle'},'Tracked transaction is in the local mempool. The marker indicates the next block; inclusion in that block is not guaranteed.'));
 if(!(data.projected_blocks||[]).length&&!data.projection_error&&!data.network_error)section.append(el('p',{class:'subtle'},data.loading?(data.projection_progress?'Reading local mempool: '+Number(data.projection_progress.received).toLocaleString()+' of '+Number(data.projection_progress.total).toLocaleString()+' transactions…':'Waiting for the local mempool…'):data.initial_wait?'Waiting for usable node data…':empty?'The local mempool is empty.':'Mempool projection unavailable. Select Refresh estimates to retry.'));
 if(data.projection_error)section.append(el('p',{class:'subtle'},data.projection_error));
 if(initialMotion)initialGreen(section.querySelectorAll('.mined-block[data-weight]'),state);
 section._blockSnapshot=snapshot(data,state);section._blockData=data;
 return section;
}
function initialGreen(cubes,state){
 const real=[...cubes].filter(n=>n.dataset.weight!==undefined&&n.dataset.weight!==''&&Number.isFinite(Number(n.dataset.weight)));
 if(state.initialMinedLoaded||!real.length)return;
 state.initialMinedLoaded=true;
 if(typeof requestAnimationFrame==='function'&&
    !(typeof matchMedia==='function'&&matchMedia('(prefers-reduced-motion: reduce),(update:slow)').matches))
  for(const cube of real)fillTo(cube,0,Number(cube.dataset.weight),0);
}
function snapshot(data,state){return JSON.stringify([data.projected_blocks,data.recent_blocks,data.source,data.loading,data.projection_error,data.mempool_transactions,state.mode,state.tracked,state.input,state.tracking,!!state.broadcast?.lookupPending,state.explorer?.query,transactionNotFound(state.explorer),data.projection_progress,data.initial_wait,data.block_error,data.network_error]);}
function place(parent,node,before){if(node===before)return;if(typeof parent.moveBefore==='function'&&node.isConnected&&parent.isConnected)parent.moveBefore(node,before);else parent.insertBefore(node,before);}
function syncTree(old,fresh,preserve){
 if(old===preserve)return;
 for(const a of [...old.attributes])if(!fresh.hasAttribute(a.name))old.removeAttribute(a.name);
 for(const a of [...fresh.attributes])if(old.getAttribute(a.name)!==a.value)old.setAttribute(a.name,a.value);
 const candidates=[...old.childNodes],used=new Set();
 for(const [i,next]of [...fresh.childNodes].entries()){
  const key=n=>n.nodeType===1?n.nodeName+':'+(n.getAttribute('class')||''):'#text';let prior=candidates.find(n=>!used.has(n)&&key(n)===key(next));
  if(!prior)prior=next.cloneNode(true);else if(next.nodeType===3){if(prior.textContent!==next.textContent)prior.textContent=next.textContent;}else syncTree(prior,next,preserve);
  used.add(prior);if(old.childNodes[i]!==prior)place(old,prior,old.childNodes[i]||null);
 }
 for(const child of [...old.childNodes])if(!used.has(child))child.remove();
}
function update(section,options){
 let {data,state}=options;
 // A partial or failed snapshot cannot erase the last known block display.
 if(data.mempool_transactions!==0&&!data.projected_blocks?.length&&section._blockData?.projected_blocks?.length)data={...data,projected_blocks:section._blockData.projected_blocks};
 if(section._blockData?.recent_blocks?.length){const recent=new Map((data.recent_blocks||[]).map(b=>[b.height,b]));for(const b of section._blockData.recent_blocks)if(!recent.has(b.height))recent.set(b.height,b);data={...data,recent_blocks:[...recent.values()].sort((a,b)=>b.height-a.height).slice(0,3)};}
 if(section._blockSnapshot===snapshot(data,state))return section;
 const fresh=view({...options,data,initialMotion:false}),track=section.querySelector('.node-block-track'),nextTrack=fresh.querySelector('.node-block-track'),future=track.querySelector('.pending-blocks'),past=track.querySelector('.mined-blocks');
 const old=[...track.querySelectorAll('.bitcoin-block')],rects=new Map(old.map(n=>[n,n.getBoundingClientRect()])),weights=new Map(old.map(n=>[n,Number(n.dataset.weight)])),pending=old.filter(n=>n.classList.contains('projected-block')),mined=old.filter(n=>n.classList.contains('mined-block'));
 const transitions=new Map();
 const newCards=[...nextTrack.querySelectorAll('.bitcoin-block')],nextMined=newCards.filter(n=>n.classList.contains('mined-block')),tip=Number(mined[0]?.dataset.blockHeight),nextTip=Number(nextMined[0]?.dataset.blockHeight),advance=nextTip>tip?Math.min(3,nextTip-tip):0,used=new Set(),futureCards=[],pastCards=[];
 for(const next of newCards){
  const projected=next.classList.contains('projected-block'),index=Number(next.dataset.blockHeight?.replace('pending-',''));let prior=projected?pending[index+advance]:mined.find(n=>n.dataset.blockHeight===next.dataset.blockHeight&&n.title===next.title);
  if(!prior&&advance===1&&next===nextMined[0]&&pending[0]&&!pending[0].dataset.placeholder){
   prior=pending[0];
   transitions.set(prior,prior.querySelector('.cube-frame').cloneNode(true));
  }
  if(!prior&&!projected&&!advance){
   const i=nextMined.indexOf(next);
   if(mined[i]?.dataset.placeholder)prior=mined[i];
  }
  if(prior&&used.has(prior))prior=null;
  if(prior){
   used.add(prior);
   if(prior._cardSnapshot!==next._cardSnapshot){
    const preserve=!projected&&!transitions.has(prior)&&prior.dataset.weight===next.dataset.weight
      ?prior.querySelector('.block-volume.cube-refilling'):null;
    if(!preserve)prior._frames=(prior._frames||0)+1;
    for(const a of prior.getAnimations?.()||[])a.cancel();
    syncTree(prior,next,preserve);
    prior._cardSnapshot=next._cardSnapshot;
   }
  }
  (projected?futureCards:pastCards).push(prior||next);
 }
 const motion=typeof matchMedia==='function'&&!matchMedia('(prefers-reduced-motion: reduce),(update:slow)').matches&&typeof section.animate==='function',exiting=old.filter(n=>!used.has(n)&&!n.dataset.placeholder);
 if(motion&&advance&&exiting.length){
  const layer=options.el('div',{class:'node-block-half block-exit-layer','aria-hidden':'true'}),bounds=section.getBoundingClientRect();
  section.append(layer);
  for(const cube of exiting){
   const r=rects.get(cube);
   cube.removeAttribute('tabindex');cube.inert=true;cube.querySelector('.node-track-marker')?.remove();
   cube.style.position='absolute';cube.style.left=(r.left-bounds.left+section.scrollLeft)+'px';
   cube.style.top=(r.top-bounds.top)+'px';place(layer,cube,null);
   if(cube.classList.contains('projected-block'))
    playTransfer(cube,options.el,weights.get(cube),0,false);
   const animation=cube.animate([{transform:'translateX(0)',opacity:1},{transform:'translateX(152px)',opacity:0}],
    {duration:660,easing:'ease-in',fill:'forwards'});
   animation.onfinish=()=>{cube.remove();if(!layer.children.length)layer.remove();};
  }
 }
 // Place survivors directly between connected parents. Never detach or clear
 // the track, cubes, their SVG faces, or their transaction markers on refresh.
 for(const [parent,cards]of [[future,futureCards],[past,pastCards]])for(const [i,cube]of cards.entries())if(parent.children[i+1]!==cube)place(parent,cube,parent.children[i+1]||null);
 for(const [parent,cards]of [[future,futureCards],[past,pastCards]])for(const cube of [...parent.querySelectorAll('.bitcoin-block')])if(!cards.includes(cube))cube.remove();
 syncTree(section.querySelector('.node-block-title'),fresh.querySelector('.node-block-title'));
 const clock=track.querySelector('.confirmation-clock'),nextClock=nextTrack.querySelector('.confirmation-clock');
 if(clock&&nextClock)syncTree(clock,nextClock);
 else if(clock)clock.remove();
 else if(nextClock)track.querySelector('.block-controls').prepend(nextClock);
 const mode=track.querySelector('.block-controls .button');
 mode.textContent=nextTrack.querySelector('.block-controls .button').textContent;
 const notes=[...section.children].filter(n=>n!==track&&!n.classList.contains('node-block-title')&&!n.classList.contains('block-exit-layer'));for(const n of notes)n.remove();for(const n of [...fresh.children])if(!n.classList.contains('node-block-track')&&!n.classList.contains('node-block-title'))section.append(n);
 if(motion)for(const cube of [...futureCards,...pastCards]){
  const before=rects.get(cube),after=cube.getBoundingClientRect(),projected=cube.classList.contains('projected-block');
  if(before){
   const dx=before.left-after.left,dy=before.top-after.top;
   if(Math.abs(dx)+Math.abs(dy)>1)cube.animate([{transform:`translate(${dx}px,${dy}px)`},{transform:'translate(0,0)'}],
    {duration:projected?DRAIN_MS:660,easing:'cubic-bezier(.2,.7,.2,1)'});
  }else cube.animate([{transform:'translateX(-100px)',opacity:0},{transform:'translateX(0)',opacity:1}],{duration:projected?DRAIN_MS:660,easing:'ease-out'});
  const weight=Number(cube.dataset.weight),previous=weights.get(cube)||0;
  if(projected&&advance&&before)playTransfer(cube,options.el,previous,weight,true);
  else if(projected&&weight!==previous&&!cube.querySelector('.cube-draining'))fillTo(cube,previous,weight,advance?DRAIN_MS:0);
  const lastRed=transitions.get(cube);
  if(lastRed){
   lastRed.classList.add('cube-mined-transition');cube.querySelector('.block-volume').append(lastRed);
   const fade=lastRed.animate([{opacity:1},{opacity:0}],{duration:430,fill:'forwards'});
   fade.onfinish=()=>lastRed.remove();
  }
 }
 initialGreen(pastCards,state);
 section._blockSnapshot=snapshot(data,state);section._blockData=data;
 return section;
}
const api={view,update,blockStyle,markerIndex,displayRate,volumeGeometry,confirmations,confirmationClock,transactionNotFound,riseDuration};if(typeof module!=='undefined'&&module.exports)module.exports=api;else root.WallabyNodeBlocks=api;
})(typeof globalThis!=='undefined'?globalThis:this);
