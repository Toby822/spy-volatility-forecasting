// Exercise the real dashboard script with a minimal DOM. This is not a visual browser test.
const fs = require('fs');
const vm = require('vm');
const assert = require('node:assert/strict');
class Element {
  constructor() { this.value='';this.children=[];this.handlers={};this.attributes={}; }
  add(option) { if (!this.value) this.value=option.value; }
  append(...items) { this.children.push(...items); }
  replaceChildren(...items) { this.children=items; }
  setAttribute(name,value) { this.attributes[name]=String(value); }
  click() { this.handlers.click?.(); }
  remove() {}
  addEventListener(name,handler) { this.handlers[name]=handler; }
}
const elements = new Map();
let downloaded;
const location={pathname:"/dashboard.html",search:"",hash:""};
const events={};
const context = {location,URLSearchParams,history:{replaceState(a,b,url){location.hash=url.includes("#")?"#"+url.split("#")[1]:"";}},window:{addEventListener(n,f){events[n]=f;}},Blob:class { constructor(parts){this.parts=parts;} },URL:{createObjectURL(blob){downloaded=blob;return "blob:test";},revokeObjectURL(){}},setTimeout:()=>{},document:{body:new Element(),
  getElementById(name) { if (!elements.has(name)) elements.set(name,new Element());return elements.get(name); },
  createElement:()=>new Element(),createElementNS:()=>new Element(),
},Option:function(text,value) { this.value=value; }};
vm.createContext(context);
const html=fs.readFileSync('results/dashboard.html','utf8');
vm.runInContext(html.match(/<script>([\s\S]*?)<\/script>/)[1],context);
const get = name => elements.get(name);
assert.equal(get('count').textContent,'747');
get('export').handlers.click();
assert.equal(downloaded.parts.join('').split('\r\n').length,749);
assert(downloaded.parts.join('').includes('"GARCH(1,1)"'));
assert.equal(get('rmse').textContent,'7.53');
assert.equal(get('yearly').children.length,3);
assert.equal(get('worst').children.length,20);
assert.equal(get('scatter').children.filter(n=>n.children.length===1).length,747);
assert(get('bias').textContent.includes('747 origins'));
const expectedWorst=vm.runInContext('data.rows.slice().sort((a,b)=>Math.abs(b[data.models[0]]-b.actual)-Math.abs(a[data.models[0]]-a.actual))[0].Date',context);
assert.equal(get('worst').children[0].children[0].children[0].textContent,expectedWorst);
assert.equal(get('yearly').children.reduce((sum,tr)=>sum+Number(tr.children[1].textContent),0),747);
get('model').value='GARCH(1,1)';get('model').handlers.change();
assert(location.hash.includes('model=GARCH'));

assert.equal(get('rmse').textContent,'7.88');
get('model').value='Random forest + VIX';
get('sample').value='0';get('sample').handlers.change();
assert.equal(get('rmse').textContent,'7.10');
assert.equal(get('count').textContent,'150');
get('sample').value='4';get('sample').handlers.change();
assert.equal(get('rmse').textContent,'8.88');
assert.equal(get('count').textContent,'149');
get('sample').value='';get('sample').handlers.change();
get('from').value='2025-01-01';get('from').handlers.input();
assert.equal(get('yearly').children.length,1);
assert.equal(get('yearly').children[0].children[0].textContent,'2025');
get('to').value='2024-01-01';get('to').handlers.input();
assert.equal(get('count').textContent,'0');
assert.equal(get('export').disabled,true);
assert.equal(get('yearly').children.length,0);
assert.equal(get('series').children.length,0);
assert.equal(get('worst').children.length,0);
assert.equal(get('scatter').children.length,0);
get('reset').handlers.click();
assert.equal(get('count').textContent,'747');
assert.equal(get('metrics').children.length,5);
console.log('Dashboard DOM checks passed: models, dates, yearly totals, empty views and reset.');

location.hash='#model=HV5&sample=2&from=2024-01-01';events.hashchange();
assert.equal(get('model').value,'HV5');assert.equal(get('sample').value,'2');
assert.equal(get('from').value,'2024-01-01');
location.hash='#model=unknown&sample=9';events.hashchange();
assert.equal(get('model').value,'Random forest + VIX');assert.equal(get('sample').value,'');
console.log('Bookmark restore and invalid-choice fallback passed.');


location.hash='#from=2023-01-03&to=2023-01-03';events.hashchange();
assert.equal(get('count').textContent,'1');
assert.equal(get('series').children.filter(node=>node.attributes.r==='4').length,2);
console.log('Single-origin charts keep visible markers for realised and predicted values.');

const constant=Array.from({length:22},(_,i)=>({Date:String(i),actual:10,model:13}));
assert.deepEqual(JSON.parse(JSON.stringify(vm.runInContext('rollingRmse',context)(constant,'model'))),[{Date:'20',rmse:3},{Date:'21',rmse:3}]);
assert.equal(vm.runInContext('rollingRmse(data.rows.slice(0,20),data.models[0]).length',context),0);
console.log('Rolling RMSE checks passed for complete windows and insufficient observations.');

get('export-metrics').handlers.click();
assert.equal(downloaded.parts.join('').split('\r\n').length,7);
assert(downloaded.parts.join('').includes('Selected origins'));
console.log('Model metric exports retain selection metadata and five model rows.');


const paired=vm.runInContext('pairedScores([{actual:10,a:12,b:13},{actual:10,a:8,b:7}],"a","b")',context);
assert.equal(paired.rmse,-1);assert.equal(paired.mae,-1);assert.equal(paired.wins,2);assert.equal(paired.ties,0);
get('benchmark').value=get('model').value;get('benchmark').handlers.change();assert(get('paired').textContent.includes('RMSE 0.00'));assert(get('paired').textContent.includes('1 ties'));
console.log('Paired comparisons align observations and distinguish ties from wins.');

vm.runInContext('drawResidual([{Date:"a",actual:10,m:12},{Date:"b",actual:10,m:8}],"m")',context);
const residualPoints=get('residual').children.filter(n=>n.attributes.r);
assert.equal(residualPoints.length,2);assert(Number(residualPoints[0].attributes.cy)<150);assert(Number(residualPoints[1].attributes.cy)>150);
vm.runInContext('drawResidual([],"m")',context);assert.equal(get('residual').children.length,0);
console.log('Signed-error charts put overprediction above zero and clear empty selections.');

get('reset').click();assert.equal(get('monthly').children.length,36);
assert.equal(get('monthly').children.reduce((n,tr)=>n+tr.children[1].textContent,0),747);
get('monthly').children[13].children[0].children[0].click();assert.equal(get('from').value,'2024-02-01');assert.equal(get('to').value,'2024-02-29');assert.equal(get('monthly').children.length,1);get('reset').click();
console.log('Monthly diagnostics conserve origin counts and handle leap-year drilldowns.');

vm.runInContext('inspectOrigin(data.rows[0].Date)',context);assert.equal(get('count').textContent,'11');
vm.runInContext('inspectOrigin(data.rows[100].Date)',context);assert.equal(get('count').textContent,'21');
get('sample').value='0';get('sample').handlers.change();vm.runInContext('inspectOrigin(data.rows[100].Date)',context);assert.equal(get('sample').value,'0');assert.equal(get('count').textContent,'5');get('sample').value='';get('reset').click();
console.log('Error-origin drilldowns include context and safely clip archive boundaries.');

get('export-rolling').click();const rollingCsv=downloaded.parts.join('');assert.equal(rollingCsv.split('\r\n').length,729);assert(rollingCsv.includes('"2023-01-03"'));
vm.runInContext('inspectOrigin(data.rows[0].Date)',context);assert.equal(get('export-rolling').disabled,true);get('reset').click();assert.equal(get('export-rolling').disabled,false);
console.log('Rolling-error CSV includes complete window boundaries and blocks short samples.');

const bands=vm.runInContext('realisedBands([9.99,10,20,30].map(actual=>({actual,m:actual+2})),"m")',context);
assert.deepEqual(Array.from(bands,r=>r.count),[1,1,1,1]);assert(bands.every(r=>r.rmse===2));
assert.equal(get('regimes').children.reduce((n,tr)=>n+tr.children[1].textContent,0),747);
console.log('Realised bands partition origins at exact boundaries without losing observations.');

get('export-analysis').click();const analysis=JSON.parse(downloaded.parts.join(''));
assert.equal(analysis.origins,747);assert.equal(analysis.rows.length,747);assert.equal(analysis.metrics.length,5);assert.match(analysis.source.sha256,/^[a-f0-9]{64}$/);
assert.equal(analysis.rows[0].Date,'2023-01-03');assert.equal(analysis.view.sample,'all');
get('from').value='2030-01-01';get('from').handlers.input();assert.equal(get('export-analysis').disabled,true);get('reset').click();
console.log('Analysis JSON preserves source attribution, full-precision predictions and view context.');

get('error-direction').value='under';get('error-direction').handlers.change();assert.equal(get('rmse').textContent,'7.53');
assert(vm.runInContext('currentWorst.every(r=>r[id("model").value]<r.actual)',context));
get('export-errors').click();assert.equal(downloaded.parts.join('').split('\r\n').length,22);assert(downloaded.parts.join('').includes('"under"'));
assert.equal(vm.runInContext('rankedErrors([{Date:"x",actual:10,m:10}],"m","under").length',context),0);
console.log('Directional error lists exclude exact ties and preserve full-sample metrics.');


const restorePayload=JSON.parse(JSON.stringify(vm.runInContext('analysisPayload()',context)));restorePayload.view.sample='0';
vm.runInContext('restoreAnalysis',context)(restorePayload);assert.equal(get('count').textContent,'150');
assert.throws(()=>vm.runInContext('restoreAnalysis',context)({...restorePayload,source:{sha256:'wrong'}}));assert.equal(get('sample').value,'0');
assert.throws(()=>vm.runInContext('restoreAnalysis',context)({...restorePayload,view:{...restorePayload.view,from:'2025-02-30'}}));
get('sample').value='';get('sample').handlers.change();
console.log('Analysis restore validates source identity and dates before changing any view settings.');

const offsets=vm.runInContext('offsetComparisons("","",data.models[0],data.models[2])',context);assert.deepEqual(Array.from(offsets,r=>r.count),[150,150,149,149,149]);assert(Math.abs(offsets[0].rmse-7.10)<0.005);
get('from').value='2023-01-04';get('from').handlers.input();const shifted=vm.runInContext('offsetComparisons(id("from").value,"",data.models[0],data.models[2])',context);assert.deepEqual(Array.from(shifted,r=>r.count),[149,150,149,149,149]);
get('offsets').children[4].children[0].children[0].click();assert.equal(get('sample').value,'4');get('sample').value='';get('reset').click();
console.log('Offset diagnostics retain the original sampling anchor after date filtering.');

const losses=vm.runInContext('pairedLossRows([{Date:"a",actual:10,m:12,b:13},{Date:"b",actual:10,m:13,b:12}],"m","b")',context);assert.deepEqual(Array.from(losses,r=>r.difference),[-5,5]);assert.deepEqual(Array.from(losses,r=>r.cumulative),[-5,0]);
get('benchmark').value=get('model').value;get('benchmark').handlers.change();assert(vm.runInContext('pairedLossRows(selectedRows,id("model").value,id("benchmark").value).every(row=>row.difference===0)',context));
console.log('Paired-loss contributions conserve cumulative differences and use a clear sign convention.');

const distribution=vm.runInContext('errorDistribution([10,12,15,20,30].map(m=>({actual:10,m})),"m")',context);assert.deepEqual(Array.from(distribution.bands,row=>row.count),[1,1,1,1,1]);assert.equal(distribution.p50,5);assert.equal(distribution.p90,20);assert.equal(distribution.maximum,20);
assert.equal(get('error-distribution').children.reduce((n,tr)=>n+tr.children[1].textContent,0),747);
console.log('Error distribution partitions boundary values and uses declared nearest-rank percentiles.');

const groups=vm.runInContext('diagnosticGroups(selectedRows,id("model").value)',context);assert.equal(groups.length,43);
for(const kind of ['forecast year','forecast month','realised band'])assert.equal(groups.filter(row=>row.kind===kind).reduce((n,row)=>n+row.count,0),747);
get('export-diagnostics').click();assert.equal(downloaded.parts.join('').split('\r\n').length,45);assert(downloaded.parts.join('').includes('Retrospective grouping'));
console.log('Grouped diagnostic exports conserve each population independently and label retrospective grouping.');

location.hash='';events.hashchange();
assert(get('view-summary').textContent.includes('747 selected origins'));
let printCalls=0;context.window.print=()=>{printCalls++;};
get('print-view').handlers.click();assert.equal(printCalls,1);
get('sample').value='4';get('sample').handlers.change();
assert(get('view-summary').textContent.includes('149 selected origins'));
assert(get('view-summary').textContent.includes('offset 4'));
get('error-direction').value='under';get('error-direction').handlers.change();
assert(get('view-summary').textContent.includes('Underprediction only'));
get('from').value='2099-01-01';get('from').handlers.input();
assert(get('view-summary').textContent.includes('0 selected origins'));
console.log('Printable reports retain selected models, dates, sample and error-list context, including empty views.');


location.hash='';events.hashchange();assert.equal(get('origins').children.length,25);get('origins-last').handlers.click();assert.equal(get('origins').children.length,22);assert(get('origins-status').textContent.includes('726–747'));assert.equal(get('origins-next').disabled,true);
get('sample').value='0';get('sample').handlers.change();assert.equal(get('origins').children.length,25);assert(get('origins-status').textContent.includes('of 150'));assert.equal(get('origins-first').disabled,true);
get('from').value='2099-01-01';get('from').handlers.input();assert.equal(get('origins').children.length,0);assert.equal(get('origins-next').disabled,true);location.hash='';events.hashchange();
console.log('Forecast-origin pages cover all selected rows and reset safely on filters and empty samples.');

const bandsFn=vm.runInContext('predictionBands',context),predictionGroups=bandsFn([0,10,20,30,40].map(value=>({actual:10,m:value})),'m');
assert.deepEqual(Array.from(predictionGroups,row=>row.count),[1,1,1,2]);assert.equal(predictionGroups[3].bias,25);assert.equal(bandsFn([],'m')[0].rmse,null);
assert.equal(vm.runInContext('predictionBands(selectedRows,id("model").value).reduce((n,r)=>n+r.count,0)',context),747);
get('export-calibration').handlers.click();assert(downloaded.parts.join('').includes('Source SHA-256'));
console.log('Prediction-band diagnostics partition exact boundaries and retain signed calibration bias.');

const pairedRollingFn=vm.runInContext('pairedRolling',context),pairedWindows=pairedRollingFn(Array.from({length:22},(_,i)=>({Date:String(i),actual:10,a:12,b:13})),'a','b');
assert.equal(pairedWindows.length,2);assert.equal(pairedWindows[0].rmse,2);assert.equal(pairedWindows[0].comparison,3);assert.equal(pairedWindows[0].delta,-1);
get('benchmark').value=get('model').value;get('benchmark').handlers.change();assert.equal(vm.runInContext('pairedRolling(selectedRows,id("model").value,id("benchmark").value).every(row=>row.delta===0)',context),true);
get('export-rolling').click();assert(downloaded.parts.join('').includes('Comparison RMSE'));assert.equal(get('rolling').children.filter(n=>n.attributes.points).length,2);
console.log('Rolling comparisons align both models on identical complete windows and retain signed differences.');

const correlation=vm.runInContext('errorCorrelation',context),correlationRows=[1,2,3].map(x=>({actual:0,a:x,b:2*x,c:-x,k:1}));assert.equal(correlation(correlationRows,'a','b'),1);assert.equal(correlation(correlationRows,'a','c'),-1);assert.equal(correlation(correlationRows,'a','k'),null);assert.equal(correlation(correlationRows.slice(0,1),'a','b'),null);assert.equal(correlation(correlationRows,'a','b'),correlation(correlationRows,'b','a'));
get('export-correlations').click();assert.equal(downloaded.parts.join('').split('\r\n').length,27);
console.log('Error correlations align models, preserve symmetry and leave constant or undersized samples undefined.');

const winsFn=vm.runInContext('modelWins',context),tieWins=winsFn([{actual:10,a:9,b:11,c:15},{actual:10,a:10,b:11,c:12}],['a','b','c']);assert.equal(tieWins[0].sole,1);assert.equal(tieWins[0].shared,1);assert.equal(tieWins[0].credit,1.5);assert.equal(tieWins[1].credit,.5);assert.equal(tieWins[2].credit,0);assert.equal(winsFn([],['a'])[0].share,null);
assert(Math.abs(vm.runInContext('modelWins(selectedRows,data.models).reduce((n,r)=>n+r.credit,0)',context)-747)<1e-9);
console.log('Historical model wins handle exact ties and conserve one fractional credit per origin.');

const periodFn=vm.runInContext('periodComparison',context),periodRows=[{Date:'2024-01-01',actual:10,a:12,b:13},{Date:'2024-01-02',actual:10,a:12,b:13}];const periods=periodFn(periodRows,'2024-01-02','a','b');assert.equal(periods[0].count,1);assert.equal(periods[1].count,1);assert.equal(periods[0].delta,-1);assert.equal(periodFn(periodRows,'2023-01-01','a','b')[0].rmse,null);
get('period-split').value='2024-01-01';get('period-split').handlers.input();assert.equal(get('periods').children.reduce((n,r)=>n+Number(r.children[1].textContent),0),747);get('period-split').value='';get('period-split').handlers.input();assert.equal(get('export-periods').disabled,true);
console.log('Origin-period comparisons partition the selection exactly at an inclusive boundary without refitting.');

location.hash='';events.hashchange();get('sample').value='4';get('sample').handlers.change();get('benchmark').value='Random forest';get('benchmark').handlers.change();vm.runInContext('update()',context);get('undo-view').click();assert.equal(get('sample').value,'4');assert.equal(get('benchmark').value,'GARCH(1,1)');assert.equal(get('undo-view').disabled,true);
get('from').value='2024-01-01';get('from').handlers.input();get('reset').click();get('undo-view').click();assert.equal(get('from').value,'2024-01-01');assert.equal(get('sample').value,'4');location.hash='';events.hashchange();
console.log('One-step view undo restores models, dates and anchored samples without changing saved forecasts.');

const beforeFocus=get('count').textContent;get('analysis-focus').value='errors';get('analysis-focus').handlers.change();assert.equal(get('analysis-overview-0').hidden,true);assert.equal(get('analysis-errors-0').hidden,false);assert.equal(get('count').textContent,beforeFocus);
get('analysis-focus').value='origins';get('analysis-focus').handlers.change();assert.equal(get('analysis-origins-0').hidden,false);assert.equal(get('analysis-errors-0').hidden,true);
get('analysis-focus').value='all';get('analysis-focus').handlers.change();assert.equal(get('analysis-overview-0').hidden,false);
console.log('Analysis focus changes only panel visibility while preserving selected data and full report availability.');


get('reset').click();get('sample').value='';get('sample').handlers.change();
const inspected=vm.runInContext('selectedRows[0]',context);get('inspect-date').value=inspected.Date;get('inspect-date').handlers.input();
assert.equal(get('inspected-models').children.length,5);assert.equal(get('inspect-previous').disabled,true);
get('inspect-next').click();assert.equal(get('inspect-date').value,vm.runInContext('selectedRows[1].Date',context));get('export-origin').click();assert(downloaded.parts.join('').includes('Source SHA-256'));
get('inspect-date').value='2000-01-01';get('inspect-date').handlers.input();assert.equal(get('inspected-models').children.length,0);assert.equal(get('export-origin').disabled,true);
console.log('Origin inspection follows the active sample and exports source context.');

get('reset').click();get('rolling-window').value='5';get('rolling-window').handlers.change();get('export-rolling').click();assert(downloaded.parts.join('').includes('"5"'));assert.equal(vm.runInContext('pairedRolling(selectedRows,data.models[0],data.models[1],5).length',context),743);
const small=[{Date:'a',actual:1,m:3},{Date:'b',actual:3,m:7},{Date:'c',actual:5,m:11}];
assert.equal(vm.runInContext('rollingRmse',context)(small,'m',2)[0].rmse,Math.sqrt(10));
get('rolling-window').value='63';get('rolling-window').handlers.change();get('from').value='2025-12-01';get('from').handlers.input();assert.equal(get('export-rolling').disabled,true);get('reset').click();get('rolling-window').value='21';get('rolling-window').handlers.change();
console.log('Selectable rolling windows align endpoints and reject insufficient selected samples.');

get('export').click();assert(downloaded.parts.join('').includes('Source SHA-256'));assert(downloaded.parts.join('').includes(vm.runInContext('data.source.sha256',context)));get('export-metrics').click();assert(downloaded.parts.join('').includes(vm.runInContext('data.source.sha256',context)));console.log('Selection and metric CSV retain the source fingerprint.');

const biasResult=vm.runInContext('biasComponents',context)([{actual:1,m:2},{actual:1,m:4}],'m');assert.equal(biasResult.bias,2);assert.equal(biasResult.squaredBias,4);assert.equal(biasResult.variance,1);assert.equal(biasResult.mse,5);assert.equal(vm.runInContext('biasComponents',context)([],'m').mse,null);
for(const modelName of vm.runInContext('data.models',context)){const v=vm.runInContext('biasComponents',context)(vm.runInContext('selectedRows',context),modelName);assert(Math.abs(v.squaredBias+v.variance-v.mse)<1e-9);}get('export-bias').click();assert(downloaded.parts.join('').includes('Population error variance'));console.log('Bias decomposition conserves MSE and distinguishes empty samples.');

get('origins-size').value='100';get('origins-size').handlers.change();assert.equal(get('origins').children.length,100);get('origins-last').click();assert.equal(get('origins').children.length,47);get('origins-order').value='error';get('origins-order').handlers.change();assert.equal(get('origins').children.length,100);
const ordered=vm.runInContext('orderedOrigins()',context);assert(ordered.every((row,i)=>!i||Math.abs(ordered[i-1][get('model').value]-ordered[i-1].actual)>=Math.abs(row[get('model').value]-row.actual)));assert.equal(get('count').textContent,'747');get('origins-size').value='25';get('origins-order').value='date';get('origins-order').handlers.change();console.log('Forecast table pages and error ordering cover the full selection without changing metrics.');

const tol=vm.runInContext('toleranceStats',context)([{actual:3,m:1},{actual:3,m:5},{actual:3,m:0},{actual:3,m:6}],'m',2);assert.equal(tol.within,2);assert.equal(tol.under,1);assert.equal(tol.over,1);assert.equal(tol.share,.5);get('error-tolerance').value='-1';get('error-tolerance').handlers.input();assert.equal(get('export-tolerance').disabled,true);get('error-tolerance').value='0';get('error-tolerance').handlers.input();get('export-tolerance').click();assert(downloaded.parts.join('').includes('Tolerance inclusive'));console.log('Tolerance statistics partition errors at exact inclusive boundaries.');

const spreads=vm.runInContext('disagreementRows',context)([{Date:'b',a:2,b:4,actual:100},{Date:'a',a:2,b:4,actual:1},{Date:'c',a:1,b:9,actual:2}],['a','b']);assert.equal(spreads[0].Date,'c');assert.equal(spreads[1].Date,'a');assert.equal(spreads[0].spread,8);get('disagreements').children[0].children[0].children[0].click();assert.equal(get('inspected-models').children.length,5);get('export-disagreement').click();assert.equal(downloaded.parts.join('').split('\r\n').length,749);console.log('Prediction disagreement ranks all selected origins independently of future targets.');

get('model').value='Random forest + VIX';get('benchmark').value='GARCH(1,1)';get('model').handlers.change();get('series-comparison').value='show';get('series-comparison').handlers.change();assert.equal(get('series').children.filter(n=>n.attributes.points).length,3);assert.equal(get('series-comparison-label').hidden,false);get('benchmark').value=get('model').value;get('benchmark').handlers.change();assert.equal(get('series').children.filter(n=>n.attributes.points).length,2);assert.equal(get('series-comparison-label').hidden,true);console.log('Optional comparison curve shares the axis and avoids duplicate identical model lines.');
