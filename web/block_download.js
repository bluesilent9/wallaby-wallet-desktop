'use strict';
let blockSnapshot='',blockSourceChoice='';
function chainBytes(n){return (Number(n||0)/1073741824).toLocaleString(undefined,{maximumFractionDigits:1})+' GiB';}
function cloneReview(c){
 const p=c.review;if(!p)return;
 const dialog=el('dialog',{'aria-label':'Review trusted blockchain clone'},el('h2',{},'Replace blockchain data from your trusted laptop'),el('p',{},'Source laptop: '+(p.source_name||'Paired source laptop')),el('p',{},'Source: block '+blockHeight(p.source_facts.height)+' · '+(p.source_facts.pruned?'Pruned node':'Full node')+(p.source_facts.syncing?' · Still downloading':'')),el('p',{},'This receiver: block '+blockHeight(p.receiver_height)),el('p',{},'Your wallets, private keys, settings and transaction records stay on this laptop. For a reindexed receiver, only its verified local wallet scan checkpoints are restored; all other wallet records are retained. Core stops briefly and restarts independently. Both laptops need enough time to finish; the receiver also needs space for a complete temporary copy.'),el('p',{class:'warning'},'This trusts the source laptop’s validated state. It is not an independent validation from genesis. Missing Extinct history must be received separately through wallet synchronisation. Internet peers on this receiver stay paused.'));
 const confirm=el('input',{type:'checkbox'}),start=button('Authorise trusted clone','',async()=>{dialog.close();dialog.remove();await api('peers/block-clone-start',{id:p.id,confirmed:true});blockSnapshot='';await loadBlockDownload();});start.disabled=true;confirm.addEventListener('change',()=>{start.disabled=!confirm.checked;});
 if(p.recovery_checkpoint)dialog.append(el('p',{},'Locally recorded pre-reindex checkpoint: block '+blockHeight(p.recovery_checkpoint.height)+'. The source must contain this exact validated chain checkpoint.'));
 if(p.history_requests?.length)dialog.append(el('p',{class:'warning'},'This replaces the paused recovery with the trusted clone and a separately verified transfer of the queued Extinct history. '+p.history_offers.reduce((n,o)=>n+o.addresses,0).toLocaleString()+' address(es), '+p.history_offers.reduce((n,o)=>n+o.transactions,0).toLocaleString()+' transaction record(s). Original signing wallets are retained; deletion still needs separate approval.'));
 dialog.append(el('label',{class:'clone-confirm'},confirm,'I trust this paired source laptop and approve replacing only this node’s blockchain data.'),el('div',{class:'actions'},button('Cancel','secondary',async()=>{dialog.close();dialog.remove();await api('peers/block-clone-cancel',{});}),start));
 dialog.addEventListener('cancel',()=>{dialog.remove();run(()=>api('peers/block-clone-cancel',{}));});document.body.append(dialog);dialog.showModal();
}
async function loadBlockDownload(){
 if(page!=='synchronisation'||!workspace?.protected?.viewer)return;
 const root=$('#block-download-controls');if(!root||document.activeElement?.closest('#block-download-controls select'))return;
 try{
  const s=await api('peers/block-status',{}),stamp=JSON.stringify(s);if(stamp===blockSnapshot&&root.children.length)return;blockSnapshot=stamp;
  const clone=s.clone||{},busy=!!(s.running||clone.running||clone.handoff_preparing);
  root.replaceChildren(el('h3',{},'Blockchain from another laptop'),el('p',{class:'hint'},'Use your paired direct SSH connection over the local network. Wallaby Dashboard carries connection signals; these transfers carry no bulk data through it.'));
  const select=el('select',{'aria-label':'Blockchain source Agent'});select.append(el('option',{value:''},'Choose a paired source laptop'));
  for(const p of s.pairs||[])select.append(el('option',{value:p.id},p.name));select.value=blockSourceChoice||s.source||'';select.addEventListener('change',()=>{blockSourceChoice=select.value;});select.disabled=busy;root.append(el('label',{},'Source laptop',select));
  const catchup=el('article',{class:'sync-operation'},el('h4',{},'Catch up using available blocks'),el('p',{},'Keep this laptop’s existing blockchain. Core validates incoming blocks. A source that is behind can be selected now; receiving waits for it to catch up. A pruned source must still retain the missing range.'));
  const prepare=button('1. Prepare — pause Internet peers','secondary',async()=>{await api('peers/block-prepare',{id:select.value});blockSnapshot='';await loadBlockDownload();});prepare.disabled=busy;
  const start=button('2. Start receiving blocks','',async()=>{await api('peers/block-start',{});blockSnapshot='';await loadBlockDownload();});start.disabled=!s.prepared||busy;
  const stop=button('Stop receiving','secondary',async()=>{await api('peers/block-stop',{});blockSnapshot='';await loadBlockDownload();});stop.disabled=!s.running;
  catchup.append(el('div',{class:'actions'},prepare,start,stop),el('p',{class:'hint'},'If This Node needs a full history replay, prepare here first, approve that recovery under Local history, then start receiving. Catch-up cannot retrieve blocks the source has already pruned.'));root.append(catchup);
  const cloning=el('article',{class:'sync-operation'},el('h4',{},'Clone a trusted laptop’s blockchain'),el('p',{},'Use a consistent copy of its blockchain state, including when both nodes are pruned. This avoids downloading the blockchain again. The source must contain this receiver’s current tip and enough retained blocks for its wallet history. A source behind this laptop cannot replace its newer chain.'));
  const review=button('Review trusted clone','secondary',async()=>{const c=await api('peers/block-clone-review',{id:select.value});cloneReview(c);});review.disabled=busy;
  if(clone.handoff_available){const handover=button(clone.handoff_ready?'Recovery paused — ready to clone':'Switch pending/running recovery to a trusted clone','secondary',async()=>{await api('peers/block-clone-handoff',{});blockSnapshot='';await loadBlockDownload();});handover.disabled=busy||clone.handoff_ready;cloning.append(el('p',{class:'warning'},'Pending history recovery detected. Pause it here before reviewing a clone. The same source must also provide verified complete Extinct history; a blockchain copy alone will not complete recovery.'),handover);}
  review.disabled=busy||clone.handoff_available&&!clone.handoff_ready;
  cloning.append(review,el('p',{class:'hint'},'Finish extinction on the source first. If receiving the Extinct wallet creates a recovery request, use Switch pending/running recovery here, then review the clone. The same source supplies the complete historical records and LOST labels before recovery can finish.'));
  if(clone.message)cloning.append(el('p',{role:'status'},clone.message));
  if(clone.running&&clone.total_bytes){const progress=el('progress',{max:clone.total_bytes,value:clone.received_bytes,'aria-label':'Blockchain clone progress'});cloning.append(progress,el('p',{},chainBytes(clone.received_bytes)+' / '+chainBytes(clone.total_bytes)+' · '+clone.stage));}root.append(cloning);
  root.append(el('p',{class:'hint'},'Trusted directly paired Agents serve approved receiving requests automatically while this protected workspace is open. No sender approval is needed. Remove a pairing in Peer Connections to revoke that device’s access.'));
  const status=el('section',{class:'sync-status',role:'status'});
  if(s.message)status.append(el('p',{},s.message));if(s.chain?.message)status.append(el('p',{},s.chain.message));
  if(s.chain?.current_height!==undefined)status.append(el('p',{},'This laptop: '+blockHeight(s.chain.current_height)+(s.chain.source_height!==undefined?' · Source: '+blockHeight(s.chain.source_height):'')+(s.chain.source_syncing?' · Source still downloading':'')));
  if(s.chain?.mode==='ssh_only'){const resume=button('Resume this node’s Internet peers','secondary',async()=>{await api('synchronisation/resume-network',{});blockSnapshot='';await loadBlockDownload();});resume.disabled=busy;status.append(el('p',{class:'warning'},'Internet peers paused. Stopping a transfer leaves them paused until you choose to resume.'),resume);}root.append(status);
 }catch(error){root.replaceChildren(el('h3',{},'Blockchain from another laptop'),el('p',{role:'alert'},error.message));}
}
setInterval(loadBlockDownload,2000);
window.loadBlockDownload=loadBlockDownload;
