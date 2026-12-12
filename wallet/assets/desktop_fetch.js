/* All executable content is installed locally. Only JSON crosses the SSH API. */
(()=>{'use strict';const original=window.fetch.bind(window);
window.fetch=(input,options)=>{if(typeof input==='string'&&input.startsWith('/api/'))input='/wallet-api/'+input.slice(5);return original(input,options);};
})();
