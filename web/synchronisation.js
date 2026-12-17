'use strict';
let transferSignature='',transferSuccess=false,syncView='wallets';
window.updateTransfer=function(t){
 if(!t)return;
 const enabled=!!(workspace?.connected||t.rows?.length||t.recovery?.running);
 document.querySelector('[data-page="synchronisation"]').disabled=!workspace?.protected?.viewer;

 // Requests never open a browser or change the user's page.
 if(document.activeElement?.closest('#transfer-content form, #transfer-content input, #transfer-content select'))return;
 const signature=JSON.stringify(t);if(signature===transferSignature)return;transferSignature=signature;
 renderSync(t);
};
function transferCommand(title,command){return el('section',{},el('strong',{},title),el('pre',{class:'policy-code'},command),button('Copy command','secondary',async()=>{await navigator.clipboard.writeText(command);notify({message:'Command copied.'});}));}
async function selectSyncRoute(choice){
 await api('synchronisation/route',choice);
 // Preserve a locally acknowledged choice while the next read-only status poll is busy.
 const t=workspace.transfer||{},wallet=(t.wallets||[]).find(w=>(w.receive||[]).some(r=>r.id===choice.id));
 const options=wallet?.receive||[];
 for(const r of [...(t.rows||[]),...options]){
  if(r.id===choice.id){r.selected=choice.selected;r.watch_only=choice.watch_only||r.watch_only_locked;}
  else if(options.some(o=>o.id===r.id))r.selected=false;
 }
 transferSignature='';
}
function checkBox(label,checked,disabled,onChange){const input=el('input',{type:'checkbox','aria-label':label});input.checked=checked;input.disabled=disabled;input.addEventListener('change',()=>{input.blur();run(()=>onChange(input.checked));});return input;}
const syncOfferMessages={peer_changed:'Wallaby Dashboard must renew this stale connection request. Your direct pairing is retained.',secure_pairing_required:'Waiting for Wallaby Dashboard to observe the paired connection.',peer_offline:'The advertised source is offline.',permissions_pending:'Waiting for the current receive permission to reach Wallaby Dashboard.',discovery_pending:'The directly connected Agent is preparing its wallet preview and will retry automatically.',review_paused:'Wallaby Dashboard has paused this transfer review.',history_recovery:'Finish the existing wallet history recovery before another transfer.',local_outcome:'A previous transfer outcome needs review in Wallaby Dashboard.',earlier_operation:'An earlier transfer must be reconciled first.',preview_changed:'Wallaby Dashboard must prepare a new review of the changed wallet.',preview_expired:'Wallaby Dashboard must renew the expired wallet review.',invalid_pair:'Wallaby Dashboard must repair the incomplete paired request.',disabled:'Receiving is disabled for this wallet.',ready:'Waiting for the directly connected Agent to finish its verified transfer offer.'};
const syncPeerChoices=new Map();
function renderSync(t){
 if(embeddedDesktop&&new URLSearchParams(location.search).has('history')){
  const panel=$('#transfer-content');
  if(panel)panel.replaceChildren(el('h2',{},'Local History'),t.recovery?recoveryCard(t.recovery,!!t.clone_running):el('p',{},'Waiting for local history status…'));
  return;
 }

 const target=$('#transfer-content'),root=el('div',{'data-sync-panel':'wallets'}),rows=t.rows||[],list=el('section',{class:'server-card result-card',id:'sync-wallet-table'},el('h3',{},'Wallet synchronisation'),el('p',{class:'hint'},'Directly paired Agents compare their wallets automatically. Grey rows are advisory discoveries; green rows have a directly verified source ready to sync. Red rows are denied and stay listed. Select wallets to review on Authorise. Wallets from the same Agent share one approval; the source responds automatically.'));
 const table=el('table',{class:'transfer-history sync-queue'}),body=el('tbody');table.append(el('colgroup',{},...['wallet','signer','source','watch','select','actions'].map(name=>el('col',{class:'sync-column-'+name}))));
 table.append(el('thead',{},el('tr',{},...['Wallet Name','Signer','Receive from','Watch Only','Select','Status / Actions'].map(x=>el('th',{},x)))));
 const wallets=[...(t.wallets||[])].sort((a,b)=>a.wallet_name.localeCompare(b.wallet_name,undefined,{sensitivity:'base'})||a.policy_id.localeCompare(b.policy_id));
 const chosenIds=new Set();
 for(const w of wallets){
  const tr=el('tr',{'data-wallet':w.policy_id,class:w.denied?'sync-denied':w.availability==='ready'?'sync-enabled':'sync-advisory'}),actions=el('td'),menus={},chosen={};
  for(const direction of ['send','receive']){
   const options=(w[direction]||[]).filter(r=>r.direct_ready&&r.state==='pending'&&!(direction==='receive'&&w.denied));
   const key=w.policy_id+'|'+direction,previous=syncPeerChoices.get(key),current=options.find(r=>r.selected)||options.find(r=>r.id===previous)||options[0];
   const select=el('select',{'aria-label':(direction==='send'?'Send to ':'Receive from ')+w.wallet_name});
   const notices=(w.offers||[]).filter(o=>o.direction===direction&&o.peer);
   if(!options.length)select.append(el('option',{value:''},notices.length?notices.map(o=>o.peer.hostname).join(', '):(w.denied?'Source availability not reported':'No Agent Detected')));
   for(const r of options)select.append(el('option',{value:r.id},direction==='send'?r.receiver:r.sender));
   select.title=options.length?'Choose the source Agent':w.server_hint?'Wallaby Dashboard reports this source online. Establish a direct Agent connection to verify availability.':notices.length?notices.map(o=>o.peer.hostname+': '+(syncOfferMessages[o.status]||'Waiting for an authorised transfer request.')).join(' · '):(w.denied?'Source availability not reported':'No Agent Detected');select.disabled=!!t.busy||w.denied||!options.length;select.classList.toggle('no-agent',!options.length&&!notices.length);select.classList.toggle('waiting-route',!options.length&&!!notices.length);
   if(current){select.value=current.id;chosen[direction]=current;syncPeerChoices.set(key,current.id);}
   select.addEventListener('change',()=>{const target=options.find(r=>r.id===select.value);if(!target)return;select.blur();syncPeerChoices.set(key,target.id);run(async()=>{await selectSyncRoute({id:target.id,selected:!!current?.selected,watch_only:target.watch_only});transferSignature='';});});menus[direction]=select;
  }
  const active=chosen.receive||chosen.send,checks=el('td'),watchCell=el('td');
  for(const direction of ['send','receive']){
   const r=chosen[direction];if(!r)continue;chosenIds.add(r.id);
   if(direction==='send')continue;
   const select=checkBox((direction==='send'?'Send ':'Receive ')+w.wallet_name,!!r.selected,!!t.busy,selected=>selectSyncRoute({id:r.id,selected,watch_only:r.watch_only}));
   checks.append(select);
   const watch=checkBox('Watch only '+direction+' '+w.wallet_name,!!r.watch_only,!!t.busy||r.watch_only_locked,watch_only=>selectSyncRoute({id:r.id,selected:!!r.selected,watch_only}));watchCell.append(watch);

  }
  if(!active){const watch=checkBox('Watch only '+w.wallet_name,!!w.local_wallets?.length&&!w.local_private,true,()=>{});watchCell.append(watch);}
  if(w.denied){actions.append(button('Enable receiving','secondary',async()=>{await api('authorise/enable-sync',{id:w.policy_id});transferSignature='';}));}
  else if(w.deny_id){const deny=button('Deny receiving','secondary',async()=>{await api('authorise/disable-sync',{id:w.deny_id});transferSignature='';});deny.disabled=!!t.busy;actions.append(deny);}
  for(const r of [...(w.send||[]),...(w.receive||[])].filter(r=>r.state!=='pending')){actions.append(el('p',{},r.state==='recovery_required'?'Received — history recovery required':r.state));const inspect=button('Inspect previous transfer','secondary',async()=>{await api('synchronisation/review',{id:r.id});transferSignature='';});inspect.disabled=!!t.busy;actions.append(inspect);}
  const nameCell=el('td',{},el('div',{class:'sync-wallet-name'},window.syncWalletIcons?.({...w.traits,smsf:/smsf/i.test(w.wallet_name),multisig:!!w.traits?.multisig||!!w.multisig,disc:active?.source_storage?active.source_storage==='disc':!!w.traits?.disc}),el('strong',{},w.wallet_name)),...(w.local_wallets||[]).filter(name=>name!==w.wallet_name).map(name=>el('small',{},name)));

  const signer=el('td',{class:'sync-signer'});if(w.multisig||w.traits?.multisig){const names=[...(w.signers||[]).map(s=>s.label||s.account),chosen.receive?.signer_label].filter(Boolean);for(const name of [...new Set(names)])signer.append(el('span',{},name));if(!names.length)signer.append('—');}else signer.append(w.traits?.extinct||w.multisig===undefined&&!w.receive?.length&&!w.offers?.length&&!w.local_wallets?.length?'—':'Single Signature Wallet');
  const sourceCell=el('td');
  if(w.availability==='advisory'){const names=[...new Set((w.offers||[]).filter(o=>o.direction==='receive').map(o=>o.peer?.hostname).filter(Boolean))];sourceCell.append(el('span',{title:w.server_hint?'Wallaby Dashboard reports this source online. Establish a direct Agent connection to verify availability.':'The direct source is preparing a verified wallet offer.'},names.join(', ')||'No Agent Detected'));}
  else sourceCell.append(w.receive?.length||w.offers?.length||w.denied?menus.receive:el('span',{},'—'));
  tr.append(nameCell,signer,sourceCell,watchCell,checks,actions);body.append(tr);
 }
 table.append(body);list.append(el('div',{class:'sync-table-scroll'},table));
 if(!wallets.length)list.append(el('p',{},'No wallets awaiting synchronisation.'));
 if(t.offer_server_support===false)list.append(el('p',{role:'status'},'Update Wallaby Dashboard to receive discovered wallet offers. Denied receiving wallets remain listed.'));
 if(rows.some(r=>r.selected&&r.direction==='receive'))list.append(el('p',{role:'status'},'Receiving selections are ready to review on Authorise.'));root.replaceChildren(list);
 if(t.clone_running)root.append(el('p',{role:'status'},'Trusted blockchain cloning is active. View progress in Blockchain. Wallet transfers pause until Core restarts and checks finish.'));
 if(t.success_until>Date.now()/1000)root.append(el('section',{class:'transfer-success',role:'status'},'Success!'));
 if(t.error)root.append(el('p',{class:'warning',role:'alert'},t.error));

 const walletPanel=root;
 const blockPanel=el('section',{'data-sync-panel':'blockchain',id:'block-download-controls',class:'server-card result-card'}),historyPanel=el('section',{'data-sync-panel':'history',class:'sync-history'});
 if(t.recovery)historyPanel.append(recoveryCard(t.recovery,!!t.clone_running));else historyPanel.append(el('p',{},'Local Core history status is not available yet.'));
 const navigation=el('nav',{class:'sync-navigation','aria-label':'Synchronisation operations'}),panels={wallets:walletPanel,blockchain:blockPanel};if(!embeddedDesktop)panels.history=historyPanel;
 for(const [key,title]of [['wallets','Wallets'],['blockchain','Blockchain'],['history','Local history']]){if(!panels[key])continue;const item=button(title,'secondary',()=>{syncView=key;for(const [name,panel]of Object.entries(panels))panel.hidden=name!==key;for(const b of navigation.children)b.setAttribute('aria-pressed',String(b===item));});item.setAttribute('aria-pressed',String(syncView===key));navigation.append(item);}
 for(const [key,panel]of Object.entries(panels))panel.hidden=syncView!==key;
 target.replaceChildren(el('p',{class:'hint sync-intro'},'Wallets transfers wallet data. Blockchain receives blocks or a trusted clone. '+(embeddedDesktop?'Local history is in the Bitcoin Core card on Connections.':'Local history checks and repairs this node’s wallet history.')+''),navigation,walletPanel,blockPanel,embeddedDesktop?null:historyPanel);window.loadBlockDownload?.();
}
function renderWallet(t){
 const p=t.proposal,receive=p.direction==='receive',setup=t.setup,box=el('section',{class:'server-card result-card'},el('h3',{},receive?'Receiving wallet details':'Sending wallet details'),el('p',{},'Wallet: '+(t.details?.public_wallet?.wallet_name||p.public_wallet.wallet_name)),el('p',{class:'hint'},'Wallet names are labels. The signed preview and public descriptors are checked against the authenticated direct Agent connection.'));

 if(t.initial_preview?.preview?.generated_at)box.append(el('p',{class:'hint'},'Signed public snapshot: '+new Date(t.initial_preview.preview.generated_at*1000).toISOString().replace('T',' ').replace('.000Z',' UTC')+'. This is a review snapshot. Both Agents recheck live wallet details before transfer; changed wallet data requires a new review.'));
 if(t.preview_error)box.append(el('p',{class:'warning'},t.preview_error));
 const group=(t.rows||[]).find(r=>r.id===t.id);if(group?.restoration_requested)box.append(el('p',{class:'warning'},'Original-role restoration: the receiver checks its locally recorded private-key assignment. All current and historical policies must match. Other signers are neither required nor copied.'));if(group?.restoration_requested&&receive){box.append(el('h3',{},'Your recorded original wallet accounts'));for(const role of t.original_assignments||[])box.append(el('p',{},role.wallet_name+' · '+(role.had_private?'Original private signer':'Original watch-only copy')));if(!t.original_assignments?.length)box.append(el('p',{class:'warning'},'Original local role evidence is unavailable. Wallaby Dashboard cannot provide this authority; receiving restoration is blocked.'));}if(group?.restoring_extinct&&!t.busy)box.append(el('p',{class:'warning'},'This restores an extinct wallet to active status. Only a verified direct SSH transfer from its active original can complete it.'),button('Deny restoration','secondary',async()=>{const result=await api('authorise/deny-lifecycle',{id:t.id});notify({message:result.message});transferSignature='';}),button('Cancel request','secondary',async()=>{const result=await api('authorise/cancel-lifecycle',{id:t.id});notify({message:result.message});transferSignature='';}));if(group?.extinct_group){box.append(el('p',{class:'hint'},'Extinct history is copied from the trusted paired Agent and checked against the local chain. Existing history and LOST information are retained. This accepts the source’s stored history; it does not perform a new historical scan. Previously unknown retired history can be imported after this direct transfer approval. Addresses still owned by an active local wallet must first be retired here. Conflicting labels stop the update.'),el('h3',{},'Retired wallets inside this Extinct archive'));for(const c of group.extinct_children||[])box.append(el('article',{class:'public-fact'},el('strong',{},c.name),el('p',{},c.addresses.length+' address(es) · '+pipe(c.amount_sats)),...c.addresses.map(a=>el('code',{},a))));}
 const descriptors=t.details?.public_wallet?.descriptors||p.public_wallet.descriptors,details=el('details',{},el('summary',{},'Public descriptors ('+descriptors.length+')'));
 for(const d of descriptors)details.append(el('pre',{class:'policy-code'},d.desc),el('p',{},'History timestamp: '+d.timestamp+(d.internal?' · Change branch':' · Receiving branch')));box.append(details);
 if(t.preview_proof?.preview_hash)box.append(el('p',{class:'hint'},'The signed wallet preview is verified against the paired Agent identity before transfer.'));
 else box.append(el('p',{class:'warning'},'Waiting for a signed wallet preview from the paired Agent.'));
 if(t.details){
  box.append(el('h3',{},receive?'Funded outputs in the sender’s signed preview':'Funded outputs verified by your local Core'));
  const table=el('table',{class:'transfer-history'},el('thead',{},el('tr',{},...['Address / output','Amount','Time received (UTC)','Block height'].map(x=>el('th',{},x))))),body=el('tbody');
  for(const r of t.details.funded_outputs)body.append(el('tr',{},el('td',{},r.address,el('small',{},r.txid+':'+r.vout)),el('td',{},pipe(r.amount_sats)),el('td',{},r.time_received?new Date(r.time_received*1000).toISOString():'Unknown'),el('td',{},r.blockheight===null||r.blockheight===undefined?'Unconfirmed':blockHeight(r.blockheight))));table.append(body);box.append(table);
  const labels=t.details.address_labels||[];if(labels.length){const section=el('details',{},el('summary',{},'Addresses and labels ('+labels.length+')'));for(const row of labels)section.append(el('div',{class:'node-address'},el('code',{},row.address),el('span',{},row.label||'No label')));box.append(section);}
  if(!t.details.funded_outputs.length)box.append(el('p',{},'No current funded outputs.'));
  for(const v of t.details.vaults||[])box.append(el('section',{class:'proof'},el('h3',{},'Vault · block '+blockHeight(v.height)),el('p',{},'Address: '+v.address),el('pre',{class:'policy-code'},v.descriptor),el('p',{},'Public key derivation is checked against this wallet. The height condition and monitoring data accompany either transfer mode.')));
 }
 if(t.route)box.append(el('h3',{},'Direct connection route'),el('p',{},t.route.message));
 if(receive&&setup&&!setup.relay)box.append(el('p',{class:'warning'},'This older transfer needs a current direct-sync request. Pair and connect both Agents in Peer Connections, then select Receive again.'));
 return box;
}
let syncApprovalReview=null;
window.reviewReceiveApproval=async function(id,current=()=>true){
 let r;try{r=await api('synchronisation/review-receive',{id});}catch(error){if(!current())return;$('#approval-review').replaceChildren(el('section',{class:'server-card result-card'},el('h2',{},'Receiving review is not ready'),el('p',{class:'warning',role:'alert'},error.message),button('Review receiving again','secondary',()=>window.reviewReceiveApproval(id))));throw error;}
 if(!current())return;
 syncApprovalReview=r;
 const box=el('section',{class:'server-card result-card','data-receive-review':id},el('h2',{},'Receive '+r.wallets.length+' wallet'+(r.wallets.length===1?'':'s')+' from '+r.source));
 for(const t of r.wallets){const row=t.rows.find(x=>x.id===t.id);box.append(el('p',{},row?.watch_only?'Watch-only wallet':'Wallet with private signing keys'),renderWallet(t));}
 const approve=button('Authorise selected wallets','',async()=>{
  let result;try{result=await api('synchronisation/approve-receive',{id,token:r.token});}catch(error){r.error=error.message;window.updateSyncApprovalStatus?.(workspace.transfer);throw error;}
  r.started=true;approve.disabled=true;notify({message:result.error||'Receiving approved. The source Agent sends the selected wallets automatically.'});
  window.updateSyncApprovalStatus?.(result);
 });
 box.append(approve,el('div',{'data-receive-status':'true',role:'status'}));$('#approval-review').replaceChildren(box);
 window.updateSyncApprovalStatus?.(workspace.transfer);
};
window.updateSyncApprovalStatus=function(t){
 const box=document.querySelector('[data-receive-review]');if(!box)return;
 const status=box.querySelector('[data-receive-status]'),approve=[...box.querySelectorAll('button')].find(b=>b.textContent==='Authorise selected wallets');
 if(approve)approve.disabled=!!t.busy||!!syncApprovalReview?.started;
 status.replaceChildren();
 if(t.error||syncApprovalReview?.error)status.append(el('p',{class:'warning',role:'alert'},t.error||syncApprovalReview.error));
 if(!t.busy&&syncApprovalReview?.started)status.append(button('Review receiving again','secondary',()=>window.reviewReceiveApproval(syncApprovalReview.id)));
 if(t.busy){status.append(el('p',{},t.sending?'Sending wallets…':'Receiving approved wallets…'));
  if(t.relay_progress)status.append(el('p',{},'Received '+t.relay_progress.received_bytes.toLocaleString()+' bytes'));
  if(t.chain_sync?.message)status.append(el('p',{},t.chain_sync.message));
  if(!t.sending)status.append(button('Cancel receiving','secondary',async()=>{const result=await api('synchronisation/end-receiving',{});syncApprovalReview=null;$('#approval-review').replaceChildren();notify({message:result.message||'Receiving cancelled.'});}));
 }
};
function recoveryCard(r,blocked=false){
 const box=el('section',{class:'server-card result-card node-recovery '+r.colour},el('h3',{},'This Node'));
 box.append(el('p',{class:'hint'},'To replace a pending or running Extinct history download with a trusted local clone, open Blockchain and choose Switch pending/running recovery to a trusted clone. Pending jobs stay in place until the source history is verified.'));
 for(const [title,colour]of [['Synchronised','green'],['Requires Rescan','amber'],['Requires Blockchain Download','red'],['Paused for trusted clone','amber']])box.append(el('p',{class:'recovery-status '+(r.status===title?colour+' active':'inactive')},el('span',{class:'dot '+(r.status===title?colour:'muted')}),title));
 box.append(el('p',{role:'status'},r.message));if(r.blocks!==undefined)box.append(el('p',{},'Blocks: '+blockHeight(r.blocks)+' / '+blockHeight(r.headers)));if(r.job?.message)box.append(el('p',{},r.job.message));
 const refresh=button('↻','secondary recovery-refresh',async()=>{const plan=await api('synchronisation/recovery-plan',{}),dialog=el('dialog',{'aria-label':'Authorise local history recovery'},el('h2',{},'Recover this node’s history'),el('p',{},plan.message));dialog.append(el('p',{},plan.pruning?.pruned?'Pruning stays enabled at your existing setting and storage limit.':'This node’s existing pruning setting remains unchanged.'));dialog.append(el('p',{},'Only your local approval can start this. Wallaby Dashboard cannot start a rescan or restart Core.'),el('div',{class:'actions'},button('Cancel','secondary',()=>{dialog.close();dialog.remove();}),button('Authorise','',async()=>{dialog.close();dialog.remove();await api('synchronisation/recovery-start',{id:plan.id});transferSignature='';})));document.body.append(dialog);dialog.showModal();});
 refresh.setAttribute('aria-label','Recover node history');refresh.title='Review and authorise rescan or blockchain recovery';refresh.disabled=blocked||!r.can_refresh||r.running||r.status==='Synchronised';box.append(refresh);return box;
}
