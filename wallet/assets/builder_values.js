/* Exact satoshi/pipe input conversion. Fee rates remain draft rates, not coin amounts. */
(function(root){'use strict';
const MAX_SATS=21000000n*100000000n;
function parseAmount(head,tail){
 head=String(head).trim()||'0';tail=String(tail).trim()||'0';
 if(!/^\d{1,8}(?:\.\d{1,2})?$/.test(head))throw Error('Enter the Bitcoin portion with no more than two decimal places.');
 if(!/^(?:\d{1,6}|\d{1,3},\d{3})$/.test(tail))throw Error('Enter 0–999,999 in the sats field.');
 const [whole,cents='']=head.split('.');const sats=BigInt(whole)*100000000n+BigInt(cents.padEnd(2,'0'))*1000000n+BigInt(tail.replace(',',''));
 if(BigInt(tail.replace(',',''))>999999n||sats>MAX_SATS)throw Error('The Bitcoin amount is outside the valid range.');
 return sats.toString();
}
function previewAmount(head,tail){
 try{return parseAmount(head,tail);}catch(error){
  if(/^\d{1,8}(?:\.\d{1,2})?$/.test(String(head).trim())&&/^(?:\d{1,6}|\d{1,3},\d{3})$/.test(String(tail).trim())){const [whole,cents='']=String(head).trim().split('.');const sats=BigInt(whole)*100000000n+BigInt(cents.padEnd(2,'0'))*1000000n+BigInt(String(tail).replace(',',''));if(sats>MAX_SATS)return String(MAX_SATS);}
  throw error;
 }
}
function audValue(sats,price){const m=String(price).match(/^(\d+)(?:\.(\d*))?(?:e([+-]?\d+))?$/i);if(!m)throw Error('Invalid BTC/AUD quote.');const scale=(m[2]||'').length-Number(m[3]||0);if(Math.abs(scale)>100)throw Error('Invalid BTC/AUD quote.');let n=BigInt(sats)*BigInt(m[1]+(m[2]||''))*100n,den=100000000n;if(scale>0)den*=10n**BigInt(scale);else n*=10n**BigInt(-scale);const cents=(n+den/2n)/den;return (cents/100n)+'.'+String(cents%100n).padStart(2,'0');}
function satsForAud(amount,price){
 const value=String(amount).match(/^(\d{1,12})(?:\.(\d{1,2}))?$/),rate=String(price).match(/^(\d{1,12})(?:\.(\d{1,12}))?$/);
 if(!value)throw Error('Enter a positive AUD amount with up to two decimal places.');
 if(!rate)throw Error('A BTC/AUD quote is unavailable.');
 const cents=BigInt(value[1]+(value[2]||'').padEnd(2,'0'));
 const quote=BigInt(rate[1]+(rate[2]||''));
 if(quote===0n)throw Error('A BTC/AUD quote is unavailable.');
 const numerator=cents*1000000n*10n**BigInt((rate[2]||'').length);
 const result=(numerator+quote/2n)/quote;
 if(result<=0n||result>MAX_SATS)throw Error('The converted amount is outside the valid Bitcoin range.');
 return result.toString();
}
// Display-only weighted acquisition rate; never alter retained lots or their costs.
function averageCostAud(cost,quantity){
 if(cost===null||cost===undefined||quantity===null||quantity===undefined)return null;
 try{const m=String(cost).match(/^(\d+)(?:\.(\d*))?(?:e([+-]?\d+))?$/i),sats=balanceSats(quantity);if(!m||sats<=0n)return null;const scale=(m[2]||'').length-Number(m[3]||0);if(Math.abs(scale)>100)return null;let n=BigInt(m[1]+(m[2]||''))*100000000n*100n,den=sats;if(scale>0)den*=10n**BigInt(scale);else n*=10n**BigInt(-scale);const cents=(n+den/2n)/den;return (cents/100n)+'.'+String(cents%100n).padStart(2,'0');}catch{return null;}
}
function parseFee(value){value=String(value).trim()||'0';if(!/^\d{1,12}(?:\.\d{1,8})?$/.test(value))throw Error('Enter a non-negative fee rate with up to eight decimal places.');let [a,b='']=value.split('.');a=BigInt(a).toString();b=b.replace(/0+$/,'');return a+(b?'.'+b:'');}
function positiveFee(rate){return BigInt(String(rate||'0').replace('.',''))>0n;}
function hasData(edge){return edge.max===true||BigInt(edge.amount_sats||'0')>0n||positiveFee(edge.fee_rate);}
function amountParts(value){const sats=BigInt(value||'0');return {head:(sats/100000000n)+'.'+String(sats/1000000n%100n).padStart(2,'0'),tail:(sats%1000000n).toLocaleString('en-AU')};}
function btcValue(value){const n=BigInt(value||'0'),sats=n<0n?-n:n;return (n<0n?'-':'')+(sats/100000000n)+'.'+String(sats%100000000n).padStart(8,'0');}
function balanceSats(value){const m=String(value).match(/^([+-]?)(\d+)(?:\.(\d*))?(?:e([+-]?\d+))?$/i);if(!m)throw Error('Balance unavailable');let digits=m[2]+(m[3]||''),shift=8+Number(m[4]||0)-(m[3]||'').length;if(Math.abs(shift)>100)throw Error('Balance unavailable');if(shift<0){const cut=-shift;if(/[^0]/.test(digits.slice(-cut)))throw Error('Balance below satoshi precision');digits=digits.slice(0,-cut)||'0';shift=0;}return BigInt(digits)*10n**BigInt(shift)*(m[1]==='-'?-1n:1n);}

function bitcoinPipe(value){
 const n=BigInt(value),sats=n<0n?-n:n;
 return (n<0n?'−':'')+'₿'+(sats/100000000n).toLocaleString('en-AU')+'.'+
  String(sats/1000000n%100n).padStart(2,'0')+' | '+(sats%1000000n).toLocaleString('en-AU')+' sats';
}
function walletProjection(id,balance,edges,estimate){
 const payments=edges.filter(e=>e.to!=='network-fee'&&(e.from===id||e.to===id));
 if(payments.some(e=>e.max&&estimate?.maximums?.[e.from]===undefined))return null;
 return projection(id,balance,payments.map(e=>e.max?{...e,amount_sats:estimate.maximums[e.from]}:e),
  estimate?.state==='ready'?estimate.wallet_fees_sats:null);
}
function projection(id,balance,edges,fees){let n=balanceSats(balance);for(const e of edges){const amount=BigInt(e.amount_sats||'0');if(e.from===id)n-=amount;if(e.to===id)n+=amount;}if(fees)n-=BigInt(fees[id]||'0');return n.toString();}
function feeReview(estimate,edges){
 const total=BigInt(estimate?.total_fee_sats||'0'),payments=(edges||[]).reduce((sum,e)=>sum+(e.to==='network-fee'?0n:BigInt(e.amount_sats||'0')),0n),rate=Number(estimate?.combined_rate||0),largeShare=payments>0n&&total*10n>=payments,highRate=Number.isFinite(rate)&&rate>=100;
 const units=payments>0n?(total*10000n+payments-1n)/payments:null,percent=units===null?null:String(units/100n)+'.'+String(units%100n).padStart(2,'0');
 return {required:largeShare||highRate,total_sats:total.toString(),payment_sats:payments.toString(),percent,rate,reason:largeShare&&highRate?'The fee is at least 10% of the payments and the rate is at least 100 sats/vB.':largeShare?'The fee is at least 10% of the payments.':highRate?'The fee rate is at least 100 sats/vB.':''};
}
// Shared routing for Transaction Builder and both Salary Builder diagrams.
function diagramEndpoint(a,b,width=290,height=178){const dx=b.x-a.x,dy=b.y-a.y,horizontal=Math.abs(dx)/width>=Math.abs(dy)/height;return horizontal?{x:a.x+(dx>=0?width:0),y:a.y+height/2,vx:dx>=0?1:-1,vy:0}:{x:a.x+width/2,y:a.y+(dy>=0?height:0),vx:0,vy:dy>=0?1:-1};}
// Order each card side by the opposite endpoint, never by payment insertion order.
function diagramRoutes(nodes,edges,width=290,height=178){
 const byId=new Map(nodes.map(n=>[n.id,n])),groups=new Map(),routes=[];
 for(const edge of edges){const from=byId.get(edge.from),to=byId.get(edge.to);if(!from||!to)continue;const a=diagramEndpoint(from,to,width,height),b=diagramEndpoint(to,from,width,height),route={edge,from,to,a,b};routes.push(route);
  for(const[node,point,opposite]of[[from,a,b],[to,b,a]]){const key=node.id+':'+point.vx+':'+point.vy;if(!groups.has(key))groups.set(key,[]);groups.get(key).push({point,coordinate:point.vx?opposite.y:opposite.x,tie:String(edge.id||edge.from+'>'+edge.to)});}}
 for(const group of groups.values()){group.sort((a,b)=>a.coordinate-b.coordinate||a.tie.localeCompare(b.tie));const count=group.length;group.forEach(({point},i)=>{const offset=(i-(count-1)/2)*Math.min(22,(point.vx?height-48:width-50)/Math.max(1,count-1));if(point.vx)point.y+=offset;else point.x+=offset;});}
 return routes;
}
function diagramPath(a,b){const distance=Math.hypot(b.x-a.x,b.y-a.y),bend=Math.min(150,Math.max(25,distance*.32));return 'M'+a.x+','+a.y+' C'+(a.x+a.vx*bend)+','+(a.y+a.vy*bend)+' '+(b.x+b.vx*bend)+','+(b.y+b.vy*bend)+' '+b.x+','+b.y;}
const api={satsForAud,diagramRoutes,averageCostAud,diagramEndpoint,diagramPath,audValue,previewAmount,feeReview,balanceSats,projection,walletProjection,bitcoinPipe,parseAmount,parseFee,positiveFee,hasData,amountParts,btcValue};root.WallabyBuilderValues=api;if(typeof module!=='undefined')module.exports=api;
})(typeof window==='undefined'?globalThis:window);
