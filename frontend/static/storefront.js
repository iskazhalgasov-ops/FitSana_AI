'use strict';
const plans=document.getElementById('plans'),status=document.getElementById('update-status');
let previous=null,busy=false;
function element(tag,cls,text){const el=document.createElement(tag);el.className=cls;el.textContent=text;return el;}
function draw(rates){
 const fragment=document.createDocumentFragment();
 if(!rates.length)fragment.append(element('p','empty','Тарифтер жақында жарияланады.'));
 for(const r of rates){
  const card=element('article','plan','');card.dataset.rateId=r.id;
  card.append(element('span','plan-label',r.coaching?`Жаттықтырушымен ${r.coaching} сабақ`:'Өз бетінше жаттығу'),element('h3','',r.name),element('p','description',r.description));
  const price=element('p','price',Number(r.price).toLocaleString('ru-RU')+' ');price.append(element('span','','₸'));card.append(price,element('p','duration',`${r.days} күндік абонемент`));
  const foot=element('div','plan-foot','Рәсімдеу үшін клуб әкімшісіне жүгініңіз ');foot.append(element('span','','↗'));card.append(foot);fragment.append(card);
 }
 plans.replaceChildren(fragment);
}
async function refresh(manual=false){
 if(busy||document.hidden)return;busy=true;
 try{const response=await fetch('/api/rates',{cache:'no-store'});if(!response.ok)throw Error('unavailable');const rates=await response.json(),current=JSON.stringify(rates);
  if(current!==previous){draw(rates);if(previous!==null)status.textContent='Тарифтер жаңартылды · '+new Date().toLocaleTimeString('kk-KZ');previous=current;}
  if(manual)status.textContent='Тарифтер өзекті · '+new Date().toLocaleTimeString('kk-KZ');
 }catch{status.textContent='Жаңарту қолжетімсіз. Соңғы көрсетілген тарифтер сақталды. Қайта жаңартыңыз.';}finally{busy=false;}
}
document.getElementById('refresh').addEventListener('click',()=>refresh(true));
window.addEventListener('focus',()=>refresh());document.addEventListener('visibilitychange',()=>refresh());
setInterval(()=>refresh(),5000);refresh();
if(!location.hash&&document.body.dataset.page==='ai')document.getElementById('assistant').scrollIntoView();
if(!location.hash&&document.body.dataset.page==='rates')document.getElementById('rates').scrollIntoView();
