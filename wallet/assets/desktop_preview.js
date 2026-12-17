/* Account-wide data refresh and local-only diagram estimates. */
window.WallabyDesktopPreview=(()=>{
'use strict';
const FEE='network-fee';
const amount=value=>Number(value).toLocaleString()+' sats';

function describe(result,{source,name=()=>''}={}){
 if(!result)return 'Checking provisional funding…';
 const common={
  empty:'Enter a payment or fee contribution.',
  payment_needed:'Add a payment to estimate its network fee.',
  checking:'Checking fresh funding data…',
  unsupported:'Provisional amounts are unavailable on this Wallaby Dashboard version.',
  stale:'Funding data expired. Checking for a fresh snapshot…',
  unavailable:'Provisional funding data is unavailable.',
  change_unavailable:'The wallet’s change policy is unavailable for this estimate.',
  oversize:'The estimated transaction exceeds the standard size limit.',
  invalid:result.message||'This payment could not be estimated.'
 };
 const wallet=source||result.wallet;
 const available=result.available?.[wallet];
 const summary=[];
 if(result.state==='insufficient')
  summary.push('Insufficient funds for '+name(result.wallet)+' · at least '+amount(result.shortfall_sats)+' short');
 else if(result.state==='dust_change')
  summary.push('Change would be below the standard minimum for '+name(result.wallet));
 else if(result.state==='payment_dust')summary.push('A payment would be below the standard minimum');
 else if(result.state==='fee_needed')summary.push('Add a network fee contribution');
 else if(common[result.state])summary.push(common[result.state]);
 if(available!==undefined)summary.push(amount(available)+' available');
 if(result.locked?.[wallet])summary.push(amount(result.locked[wallet])+' locked');
 if(result.maximums?.[wallet]!==undefined)summary.push('Maximum '+amount(result.maximums[wallet]));
 if(result.fee_sats!==undefined&&result.state!=='fee_needed')
  summary.push('Fee '+amount(result.fee_sats)+(result.vbytes?' · '+result.vbytes+' vB':''));
 const change=wallet?result.changes?.[wallet]:Object.values(result.changes||{}).reduce((a,b)=>a+b,0);
 if(change!==undefined&&result.changes)summary.push((result.state==='fee_needed'?'Change before fee ':'Change ')+amount(change));
 if(!wallet&&result.maximums){
  for(const [id,value] of Object.entries(result.maximums))summary.push(name(id)+' maximum '+amount(value));
 }
 return (result.valid_ms?'Provisional estimate · ':'')+summary.join(' · ');
}

function controller({page,api,wallet,read,commit,refreshEditor}){
 let timer,expires,sequence=0,active=false;
 function payload(edges){
  const receivers={};
  return {edges:edges.filter(WallabyBuilderValues.hasData).map(row=>{
   if(row.to!==FEE)receivers[row.to]=wallet({id:row.to}).address||null;
   return {from:row.from,to:row.to,amount_sats:row.amount_sats||'0',fee_rate:row.fee_rate||'0',max:!!row.max};
  }),receivers};
 }
 async function calculate(edges){
  const body=payload(edges);
  if(!body.edges.length)return {state:'empty'};
  try{return await api('calculate',body);}
  catch(error){return {state:'invalid',message:error.message};}
 }
 async function update(){
  if(!active||!page.isConnected)return;
  const index=++sequence;
  const result=await calculate(read());
  if(index!==sequence||!page.isConnected)return;
  clearTimeout(expires);
  commit(result);
  if(result.valid_ms)
   expires=setTimeout(()=>{
    if(!page.isConnected)return;
    commit({state:'stale'});refreshEditor();
   },result.valid_ms);
 }
 async function tick(){
  if(!active||!page.isConnected){stop();return;}
  let state;
  try{({state}=await api('refresh'));}
  catch{state='unavailable';}
  if(!active||!page.isConnected)return;
  void update();refreshEditor();
  timer=setTimeout(tick,state==='checking'?3000:state==='unsupported'?8000:12000);
 }
 function start(){
  if(active||!page.isConnected)return;
  active=true;
  void tick();
 }
 function stop(){
  active=false;
  sequence++;
  clearTimeout(timer);
  clearTimeout(expires);
 }
 return {start,stop,update,calculate};
}

return {controller,describe,amount};
})();
