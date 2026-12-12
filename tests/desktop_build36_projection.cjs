const assert=require('node:assert/strict');
const V=require('../wallet/assets/builder_values.js');
const legs=[
 {from:'wallet',to:'other',amount_sats:'4206895'},
 {from:'wallet',to:'wallet',amount_sats:'5000000'},
 {from:'wallet',to:'network-fee',fee_rate:'2'},
];
const waiting=V.walletProjection('wallet','1.24516685',legs,null);
assert.equal(waiting,'120309790');
assert.equal(V.bitcoinPipe(waiting),'₿1.20 | 309,790 sats');
const fees={state:'ready',available:{wallet:20000000},changes:{wallet:9689785},wallet_fees_sats:{wallet:51}};
assert.equal(V.walletProjection('wallet','1.24516685',legs,fees),'120309739');
assert.equal(V.walletProjection('wallet','1.24516685',legs,null),waiting);
assert.equal(V.walletProjection('wallet','1.24516685',[...legs,{from:'other',to:'wallet',amount_sats:'2222'}],fees),'120311961');
assert.equal(V.walletProjection('wallet','1.24516685',[{from:'wallet',to:'other',max:true}],null),null);
assert.equal(V.walletProjection('wallet','1.24516685',[{from:'wallet',to:'other',max:true}],{...fees,maximums:{wallet:100000000}}),'24516634');
assert.equal(V.bitcoinPipe('510'),'₿0.00 | 510 sats');
console.log('Wallet-wide projection passed amount, same-wallet movement, fee allocation, maximum, and delayed-refresh checks.');
