'use strict';
const fs=require('node:fs');
const assert=require('node:assert/strict');
const vm=require('node:vm');
const family={user:{id:'fixture'},node_ready:true};
let response;
const ctx={
 getFamily:()=>family,
 sessionIdentity:()=> 'fixture-session',
 setNodeReadiness:ready=>{family.node_ready=ready;},
 api:async()=>{if(response instanceof Error)throw response;return {json:async()=>response};},
 loadFamily:async()=>{family.node_ready=true;}
};
const fixture={window:{addEventListener(){},dispatchEvent(){}},document:{addEventListener(){}},Event:class {}};
const path=require('node:path').join(__dirname,'../wallet/assets/desktop.js');
const source=fs.readFileSync(path,'utf8');
vm.runInNewContext(source.replace('return {profileScope:','return {setFixture:context=>{c=context;state.server=true;nextCapabilityCheck=0;},refreshServerNodeState,profileScope:'),fixture);
const desktop=fixture.window.WallabyDesktop;
async function step(connected,ready,inventory=0){
 response={version:1,node_connected:connected,node_ready_for_builders:ready,clients_inventory_version:inventory};
 desktop.setFixture(ctx);
 await desktop.refreshServerNodeState();
 assert.equal(!desktop.lock('ownership',family,null),connected);
 assert.equal(!desktop.lock('builder',family,null),connected&&ready);
 assert.equal(!desktop.lock('walletbuilder',family,null),connected&&ready);
 assert.equal(!desktop.lock('setup',family,null),connected&&ready);
 assert.equal(family.node_ready,connected&&ready);
 assert.equal(desktop.clientInventory(),inventory);
}
(async()=>{
 await step(false,false);
 await step(true,false,1);
 await step(true,true,1);
 await step(false,false);
 await step(true,true,1);
 response=Error('status request failed');
 desktop.setFixture(ctx);await desktop.refreshServerNodeState();
 assert.ok(desktop.lock('builder',family,null));
 console.log('Verified offline, connected but syncing, ready, disconnected, reconnected, and status error.');
})().catch(error=>{console.error(error);process.exitCode=1;});
