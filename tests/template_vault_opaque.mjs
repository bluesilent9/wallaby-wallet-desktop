/* Test-only driver for the installed OPAQUE implementation. */
import {createInterface} from 'node:readline';
import * as opaque from './opaque.mjs';
await opaque.ready;
const operations={
 setup:()=>opaque.server.createSetup(),
 regStart:p=>opaque.client.startRegistration(p),
 regReply:p=>opaque.server.createRegistrationResponse(p),
 regFinish:p=>opaque.client.finishRegistration(p),
 loginStart:p=>opaque.client.startLogin(p),
 loginReply:p=>opaque.server.startLogin(p),
 loginFinish:p=>opaque.client.finishLogin(p),
 check:p=>opaque.server.finishLogin(p),
};
for await(const line of createInterface({input:process.stdin})){
 try{const {action,value}=JSON.parse(line);console.log(JSON.stringify({value:operations[action](value)??null}));}
 catch{console.log(JSON.stringify({error:'OPAQUE proof rejected'}));}
}
