'use strict';
const stage=document.querySelector('#stage'), viewport=document.querySelector('#viewport');
function resize(){
  const scale=Math.min(window.innerWidth/1440, 1.65);
  const usable=Math.max(0.63,scale);
  stage.style.transform='scale('+usable+')';
  viewport.style.width=(1440*usable)+'px';
  viewport.style.height=(900*usable)+'px';
}
resize();window.addEventListener('resize',resize);
const popup=document.querySelector('dialog');
if(popup){
  popup.showModal();
  popup.addEventListener('cancel',e=>{if(popup.dataset.close){e.preventDefault();location.assign(popup.dataset.close);}});
}
let changed=false,submitInProgress=false;
stage.addEventListener('input',()=>{if(stage.dataset.dirty==='1')changed=true;});
stage.addEventListener('submit',()=>{submitInProgress=true;});
window.addEventListener('beforeunload',e=>{if(changed&&!submitInProgress){e.preventDefault();e.returnValue='';}});
const search=stage.querySelector('[data-search]');
if(search){
  let pending;
  search.addEventListener('input',()=>{clearTimeout(pending);pending=setTimeout(()=>{stage.requestSubmit();},500);});
  if(new URLSearchParams(location.search).has('q')&&!popup){search.focus();search.setSelectionRange(search.value.length,search.value.length);}
}
stage.querySelectorAll('[data-filter]').forEach(el=>el.addEventListener('change',()=>stage.requestSubmit()));
const notice=document.querySelector('.toast');if(notice)setTimeout(()=>notice.remove(),4000);
const rateSelect=stage.querySelector('[data-days]');
if(rateSelect){
  const days=Object.fromEntries(rateSelect.dataset.days.split(',').map(pair=>pair.split(':')));
  const start=stage.elements.start, end=stage.elements.end;
  function suggestEnd(){
    if(!rateSelect.value||!start.value)return;
    const last=new Date(start.value+'T12:00:00Z');
    last.setUTCDate(last.getUTCDate()+Number(days[rateSelect.value])-1);
    if(Number.isFinite(last.getTime()))end.value=last.toISOString().slice(0,10);
  }
  rateSelect.addEventListener('change',suggestEnd);
  start.addEventListener('change',suggestEnd);
}

// These classes identify the original Figma layers that reflow on narrow screens.
// The same fields, row links, CSRF tokens and submit buttons serve both layouts.
const mobileLayers = {
  chrome: [362,367,394,452,454,459,552,554,559,586,644,646,651,806,929,932,1025],
  content: [377,469,569,661,944],
  heading: [380,472,572,664,947],
  intro: [381,473,573,665,948],
  stack: [378,379,383,387,390,398,470,471,475,480,494,570,571,575,579,582,590,662,663,667,770,945,946,950],
  panel: [384,398,475,481,494,576,590,668,770,951,962,973],
  subheading: [385,399,482,495,577,591,771,953,964,974],
  note: [393,493,585,781,958,969,1000],
  actions: [395,505,587],
  primary: [382,396,474,506,574,588,666,780,949],
  sort: [483],
  detail: [497,500,777],
  badge: [503,775,954,965],
  month: [669],
  weekdays: [674],
  calendar: [668],
  ratesRow: [952,959,963,970],
  price: [957,968],
  compare: [975],
  listings: [481],
};
for (const [role, layers] of Object.entries(mobileLayers)) {
  for (const id of layers) {
    const layer = stage.querySelector('[data-node="' + id + '"]');
    if (layer) layer.classList.add('m-' + role);
  }
}

for (const heading of stage.querySelectorAll('.m-heading, .m-subheading')) {
  heading.setAttribute('role', 'heading');
  heading.setAttribute('aria-level', heading.classList.contains('m-heading') ? '1' : '2');
}
for (const sortLink of stage.querySelectorAll('.m-sort a')) {
  sortLink.setAttribute('aria-label', sortLink.textContent + ' бойынша сұрыптау');
}
