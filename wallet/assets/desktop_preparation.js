/* Installed Desktop-only transaction review. Remote data is rendered as text. */
window.WallabyDesktopPreparation=(()=>{
'use strict';

function reason(d,wallet,account){
 if(!d.loaded)return 'Wait for the wallet catalogue to load.';
 const payments=d.edges.filter(e=>e.to!=='network-fee'&&(e.max||BigInt(e.amount_sats||'0')>0n));
 if(!payments.length)return 'Add at least one fixed Bitcoin payment.';
 if(payments.length>32||payments.some(e=>e.max))return 'Desktop preparation supports up to 32 fixed payments. Send Maximum is unavailable.';
 const [first]=payments,source=wallet({id:first.from});
 if(source.kind!=='descriptor'||source.preparationOwner!==account||source.has_vault||source.disc_only||
    source.multisig?.length||source.watchOnly||source.catalogueIssue||payments.some(e=>e.from!==first.from))
  return 'This server version supports one confirmed wallet owned by your account. Update Wallaby Dashboard for multiple funding wallets and owners.';
 if(payments.some(e=>{const destination=wallet({id:e.to});return destination.kind==='unavailable'||
    destination.catalogueIssue||destination.has_vault||destination.multisig?.length||e.to===first.from;}))
  return 'Review the destinations. Vault, multisig, unresolved and same-wallet payments are unavailable.';
 if(d.edges.some(e=>e.to==='network-fee'&&Number(e.fee_rate)>0&&e.from!==first.from))
  return 'Use the same source wallet for the payment and fee.';
 return '';
}

function dialog(c,d,wallet){
 const {el,button,preparation}=c;
 const node=el('dialog',{class:'desktop-payment-dialog','aria-labelledby':'desktop-payment-heading'});
 const status=el('p',{role:'status','aria-live':'polite',class:'subtle'});
 const content=el('div',{class:'desktop-payment-content'});
 const close=button('Back to diagram','outline',()=>node.close());
 const title=el('h2',{id:'desktop-payment-heading'},'Review Bitcoin payment');
 const recipientList=rows=>el('ul',{},rows.map(p=>el('li',{},el('strong',{},p.sats.toLocaleString()+' sats'),el('code',{},p.address))));
 let state,busy=false;
 const execute=async task=>{
  if(busy)return;
  busy=true;content.inert=true;close.disabled=true;status.textContent='Checking…';
  try{await task();status.textContent='';}
  catch(error){status.textContent=error.message;}
  finally{busy=false;content.inert=false;close.disabled=false;}
 };
 const action=(label,kind,callback)=>button(label,kind,()=>execute(callback));
 const currentEdges=d.edges.filter(e=>e.to!=='network-fee'&&BigInt(e.amount_sats||'0')>0n);
 const source=wallet({id:currentEdges[0].from});
 const proposed=currentEdges.map(edge=>{
  const recipient=wallet({id:edge.to});
  const address=el('input',{type:'text',maxLength:90,spellcheck:false,autocomplete:'off',required:true});
  return {edge,recipient,address};
 });
 const fee=el('input',{type:'text',inputMode:'numeric',maxLength:7,autocomplete:'off',required:true});
 const summary=()=>[
  el('p',{},'Sending wallet ',el('strong',{},source.name)),
  recipientList(state.payments),el('p',{},'Exact network fee ',el('strong',{},state.fee_sats.toLocaleString()+' sats'))
 ];
 function submitReview(){
  content.replaceChildren(el('p',{},'Confirm the exact recipients, amounts and total fee below.'),
   ...summary(),el('p',{},'Preparing shares the sending wallet ID, destination scripts, fixed amounts, exact fee and a random request ID with Wallaby Dashboard. Wallaby Dashboard will select the inputs and propose change. The signing device verifies those facts independently.'),
   action('Prepare provisional transaction','primary',async()=>{
    node.dataset.pinned='true';
    state=await preparation('submit',{id:state.id,confirmed:true});showProposal();
   }));
 }
 function showProposal(){
  const messages={
   prepared:state.declined?'Signing was declined or could not be completed. Cancel this payment before retrying.':
    'This proposal uses the payment you reviewed. Further diagram edits do not change it. The signing device checks the exact inputs, change and fee against its own Bitcoin Core.',
   awaiting_signature:'Waiting for independent approval on the signing device. Compare the actual transaction there.',
   signed:'The signature and final transaction bytes match this proposal. The transaction has not been broadcast.',
   cancelled:'This proposal has been cancelled on Wallaby Dashboard. If a request is already visible on the signing device, dismiss it there.'
  };
  if(['signed','cancelled'].includes(state.state))node.dataset.pinned='false';
  content.replaceChildren(el('h3',{},state.state==='signed'?'Signature verified':'Provisional transaction'),
   el('p',{},messages[state.state]), ...summary(),
   el('p',{},'Inputs selected by Wallaby Dashboard ',String(state.input_count)),
   state.change?el('div',{},el('p',{},'Proposed change to the sending wallet'),recipientList([state.change])):el('p',{},'No change output.'),
   el('p',{class:'subtle'},'Review the exact payment on the signing device before approving.'));
  const controls=el('div',{class:'family-actions'});
  if(state.state==='prepared'&&state.signers.length){
   const chooser=el('select',{'aria-label':'Signing device'},state.signers.map(s=>el('option',{value:s.node_id},s.hostname)));
   if(state.selected)chooser.value=state.selected[0];
   chooser.disabled=!!state.selected;
   controls.append(chooser,action(state.can_retry_sign?'Retry request to the same signer':'Request local signing review','primary',async()=>{
    const selected=state.signers.find(s=>s.node_id===chooser.value);
    if(!selected)throw Error('Select an eligible signing device.');
    state=await preparation('sign',{id:state.id,node_id:selected.node_id,signer_id:selected.signer_id,confirmed:true});
    showProposal();
   }));
  }else if(state.state==='prepared'&&!state.declined){
   content.append(el('p',{role:'status'},'No eligible Desktop signing device is available for this wallet.'));
  }
  if(['prepared','awaiting_signature'].includes(state.state)){
   controls.append(action('Check signing status','outline',async()=>{state=await preparation('status',{id:state.id});showProposal();}),
    action('Cancel proposal','outline',async()=>{state=await preparation('cancel',{id:state.id,confirmed:true});showProposal();}));
  }
  content.append(controls);
 }
 content.append(el('p',{},'Enter each recipient address from your own payment instructions. Choose the exact total network fee in satoshis. The diagram’s fee rate is a planning preference.'),
  el('p',{},'Sending wallet ',el('strong',{},source.name)),
  ...proposed.map(({edge,recipient,address})=>el('label',{},recipient.name+' · '+Number(edge.amount_sats).toLocaleString()+' sats',address)),
  el('label',{},'Exact total network fee in sats',fee),
  action('Review disclosure','primary',async()=>{
   if(!/^\d{1,7}$/.test(fee.value.trim()))throw Error('Enter a whole number of satoshis for the exact network fee.');
   state=await preparation('review',{source:source.id,payments:proposed.map(({edge,address})=>({
    address:address.value.trim(),amount_sats:Number(edge.amount_sats)
   })),fee_sats:Number(fee.value)});
   submitReview();
  }));
 node.addEventListener('cancel',event=>{if(busy)event.preventDefault();});
 node.append(title,content,status,close);
 return node;
}
return {reason,dialog};
})();
