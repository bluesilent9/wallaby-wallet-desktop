/* A Desktop-only draft workspace. Plaintext stays in the installed application. */
window.WallabyPrivateDraft=(()=>{
'use strict';

function indexById(rows,key=row=>row.id){
 const index=new Map();
 for(const row of rows||[]){
  const id=key(row);
  if(typeof id!=='string'||!id)continue;
  index.set(id,index.has(id)?null:row);
 }
 return index;
}

function readableName(value,identifiers){
 if(typeof value!=='string')return null;
 const label=value.trim();
 if(!label||identifiers.includes(label)||/^(?:0x)?[0-9a-f]{32,}(?::smsf)?$/i.test(label)||
    /^(?=.*\d)[A-Za-z\d_-]{32,}$/.test(label))return null;
 return label;
}

function catalog(family,quote){
 const users=indexById(family.users),ownership=indexById(family.ownership),inventory=indexById(family.inventory);
 const descriptors=indexById(family.descriptors?.wallets);
 const balances=indexById(family.balance_report?.balances?.wallets,row=>
  row.resource_id||(row.descriptor_id&&JSON.stringify(['descriptor',row.descriptor_id])));
 const resources=indexById((family.address_book?.entries||[]).filter(row=>
  ['descriptor','wallet','bitaroo'].includes(row.kind)&&!row.builder_preview));
 const wallets=[];
 for(const [id,row] of resources){
  // Duplicate routing IDs cannot identify an individual resource safely.
  if(!row)continue;
  const assigned=ownership.get(id),own=assigned?.kind===row.kind?assigned:null;
  const indexed=inventory.get(id),item=indexed?.kind===row.kind?indexed:null;
  const descriptor=row.kind==='descriptor'?descriptors.get(row.source):null;
  const balance=balances.get(id);
  const exchange=row.kind==='bitaroo',accountSource=exchange&&/^[0-9a-f]{32}(?::smsf)?$/.test(row.source)?row.source:null;
  const ownerId=exchange?(row.owner_id||accountSource?.split(':')[0]):
   own?.confirmed===true?own.owner_id:row.owner_id;
  const external=!exchange&&own?.confirmed===true&&own.external===true;
  const owner=external?null:users.get(ownerId);
  const identifiers=[id,ownerId,exchange||row.kind==='descriptor'?row.source:null];
  const smsf=exchange&&(row.smsf??own?.smsf??accountSource?.endsWith(':smsf'));
  const label=exchange?(smsf?'Bitaroo SMSF Exchange':'Bitaroo Exchange'):
   [own?.confirmed===true?own.dashboard_name||own.name:null,descriptor?.name,row.name,item?.name,balance?.name,
    row.kind==='wallet'?row.source:null].map(value=>readableName(value,identifiers)).find(Boolean);
  const address=row.status==='available'?row.addresses?.find(item=>item.address)?.address:null;
  wallets.push({id,kind:row.kind,name:label||'Wallet name unavailable',
   owner:owner?.name||(external?'Someone else / external':'Owner unavailable'),colour:owner?.colour||'neutral',
   btc:balance?.btc??null,aud:balance?.aud??null,address,can_send:row.kind==='descriptor',can_receive:!!address,
   preparationOwner:own?.confirmed===true&&!own.external?own.owner_id:null,
   watchOnly:row.watch_only===true||descriptor?.watch_only===true,
   has_vault:!!row.has_vault,disc_only:!!row.disc_only,multisig:row.multisig||[],
   catalogueIssue:label?null:'Name unavailable'});
 }
 const byLabel=new Map();
 for(const wallet of wallets){
  if(wallet.catalogueIssue)continue;
  const key=JSON.stringify([wallet.name.trim().toLowerCase(),wallet.owner.trim().toLowerCase()]);
  const matches=byLabel.get(key)||[];
  matches.push(wallet);
  byLabel.set(key,matches);
 }
 for(const matches of byLabel.values()){
  if(matches.length<2)continue;
  for(const wallet of matches)wallet.catalogueIssue='Multiple resources share this name and owner';
 }
 return {wallets,ambiguousResources:[...resources.values()].some(row=>!row),
  price:quote?.aud?{aud_per_btc:quote.aud,observed_utc:quote.utc}:null};
}

function page({el,show,discard,session,pending}){
 const outlet=el('div',{class:'desktop-builder-stage'});
 const root=el('section',{class:'persistent-builder',id:'desktop-transaction-draft'},outlet,pending.root);
 function paint(){
  outlet.replaceChildren(show({
   workspace:session.draft?{draft:session.draft,operations:[]}:null,
   start,save:draft=>{session.draft=draft;},cancel,refresh:paint
  }));
  queueMicrotask(()=>void pending.refresh());
 }
 async function start(draft){
  session.draft={...draft,template:draft.template||null};
  paint();
 }
 function cancel(){
  session.draft=null;
  discard();
  paint();
 }
 const active={root,kind:'transaction',get workspace(){return session.draft;}};
 window.WallabyWorkspace.active=active;
 const observer=new MutationObserver(()=>{
  if(root.isConnected)return;
  observer.disconnect();
  session.draft=null;
  discard();
  if(window.WallabyWorkspace.active===active)window.WallabyWorkspace.active=null;
 });
 observer.observe(document.body,{childList:true,subtree:true});
 queueMicrotask(paint);
 return root;
}

return {catalog,page};
})();
