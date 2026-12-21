const MESI={gennaio:0,febbraio:1,marzo:2,aprile:3,maggio:4,giugno:5,luglio:6,agosto:7,settembre:8,ottobre:9,novembre:10,dicembre:11};
let DATI=[], CLASSI={}, LIMITE=60, profilo=JSON.parse(localStorage.getItem("profilo")||'["L-11","LM-36"]');

function norm(s){s=s.toUpperCase().replace(/[\s\-\u2010-\u2015]+/g,"");
  if(s.startsWith("LMG"))return"LMG/01";
  const m=s.match(/^(LM|L)(.*)$/); if(!m)return null;
  let r=m[2]; if(/^\d+$/.test(r))r=String(+r); return r?`${m[1]}-${r}`:null;}
function scadDate(t){const m=(t||"").match(/(\d{1,2})\s+([a-zà]+)\s+(\d{4})/i);
  return m&&MESI[m[2].toLowerCase()]!==undefined?new Date(+m[3],MESI[m[2].toLowerCase()],+m[1],23,59):null;}
function verdetto(b){ if(b.classi.length) return b.classi.some(c=>profilo.includes(c))?"idoneo":"non_idoneo"; return "forse"; }
const ETICHETTA={idoneo:"Idoneo",forse:"Forse",non_idoneo:"Non idoneo"};

function salva(){localStorage.setItem("profilo",JSON.stringify(profilo));render();}
function aggiungi(c){ if(c&&!profilo.includes(c))profilo.push(c); document.getElementById("cercaClasse").value=""; salva(); picklist();}
const nome=c=>CLASSI[c]||"";
function picklist(){
  const q=document.getElementById("cercaClasse").value.toLowerCase().trim();
  const el=document.getElementById("picklist");
  const voci=Object.keys(CLASSI).filter(c=>!profilo.includes(c)&&(!q||(c+" "+CLASSI[c]).toLowerCase().includes(q)));
  el.style.display=(voci.length&&document.activeElement===document.getElementById("cercaClasse"))?"block":"none";
  el.innerHTML=voci.map(c=>`<button type="button" data-c="${c}"><b>${c}</b> ${CLASSI[c]}</button>`).join("");
}
document.getElementById("picklist").addEventListener("click",e=>{const b=e.target.closest("button");if(b)aggiungi(b.dataset.c);});
const inp=document.getElementById("cercaClasse");
inp.addEventListener("input",picklist);inp.addEventListener("focus",picklist);inp.addEventListener("blur",picklist);
document.getElementById("picklist").addEventListener("mousedown",e=>e.preventDefault());
function rimuovi(c){profilo=profilo.filter(x=>x!==c);salva();}

const RANGO={idoneo:0,forse:1,non_idoneo:2};
function confronta(ordine){
  const sc=(a,b)=>(a.s||1e15)-(b.s||1e15);                       // senza scadenza in fondo
  const pub=(a,b)=>(b.b.pubblicato||"").localeCompare(a.b.pubblicato||"");
  if(ordine==="scadenza")return(a,b)=>sc(a,b)||pub(a,b);
  if(ordine==="pubblicazione")return(a,b)=>pub(a,b)||sc(a,b);
  return(a,b)=>RANGO[a.v]-RANGO[b.v]||sc(a,b);
}
function render(){
  picklist();
  document.getElementById("chips").innerHTML=profilo.map(c=>`<span class="chip" title="${nome(c)}"><b>${c}</b> ${nome(c)}<button onclick="rimuovi('${c}')" title="rimuovi">×</button></span>`).join("")||"<i>nessuna classe</i>";
  const q=document.getElementById("q").value.toLowerCase(), now=new Date();
  const ok={idoneo:fIdoneo.checked,forse:fForse.checked,non_idoneo:fNo.checked};
  const rows=DATI.map(b=>({b,v:verdetto(b),s:scadDate(b.scadenza)}))
    .filter(r=>ok[r.v]&&!(fScad.checked&&r.s&&r.s<now)&&(!q||(r.b.titolo+" "+r.b.ente).toLowerCase().includes(q)))
    .sort(confronta(document.getElementById("ordine").value));
  const tot=rows.length;
  document.getElementById("lista").innerHTML=rows.slice(0,LIMITE).map(({b,v})=>`
   <div class="box b ${v}"><span class="tag ${v}">${ETICHETTA[v]}</span>
    <a href="${b.url}" target="_blank" rel="noopener"><b>${b.titolo||b.id}</b></a>
    <div class="meta">${b.ente} · scadenza: ${b.scadenza||"n/d"} · pubblicato: ${b.pubblicato}<br>
    Classi richieste: ${b.classi.length?b.classi.map(c=>`<span title="${nome(c)}">${c}${nome(c)?" ("+nome(c)+")":""}</span>`).join(", "):(b.testo_ok?"non indicate nel testo":"testo non disponibile")}</div></div>`).join("")||"<p>Nessun bando con questi filtri.</p>";
  document.getElementById("lista").insertAdjacentHTML("beforeend",tot>LIMITE?`<button id="altri" onclick="LIMITE+=60;render()">Mostra altri (${tot-LIMITE} rimanenti)</button>`:"");
}
["fIdoneo","fForse","fNo","fScad","ordine","q"].forEach(id=>document.getElementById(id).addEventListener("input",()=>{LIMITE=60;render();}));
let ultimoCaricamento=0;
function intestazione(d,errore){
  const el=document.getElementById("agg");
  el.textContent=errore?`${DATI.length?DATI.length+" concorsi · ":""}non aggiornato (offline?) `:`${DATI.length} concorsi · aggiornato ${new Date(d.aggiornato).toLocaleString("it-IT")} `;
  const b=document.createElement("button");b.id="refresh";b.textContent="↻ Aggiorna";b.onclick=()=>caricaDati(true);el.appendChild(b);
}
async function caricaDati(manuale){
  const b=document.getElementById("refresh"); if(b){b.disabled=true;b.textContent="Aggiorno…";}
  try{
    const d=await fetch("data/bandi.json",{cache:"no-store"}).then(r=>{if(!r.ok)throw 0;return r.json();});
    DATI=d.bandi; ultimoCaricamento=Date.now(); intestazione(d,false); render();
  }catch(e){ intestazione(null,true); if(manuale)document.getElementById("agg").append(" — riprova più tardi"); }
}
fetch("data/classi.json",{cache:"no-store"}).then(r=>r.json()).then(c=>{CLASSI=c;}).catch(()=>{}).then(()=>caricaDati(false));
// quando l'app torna in primo piano e i dati hanno più di un'ora, li rilegge
document.addEventListener("visibilitychange",()=>{
  if(document.visibilityState==="visible"&&ultimoCaricamento&&Date.now()-ultimoCaricamento>3600e3)caricaDati(false);
});
if("serviceWorker" in navigator)window.addEventListener("load",()=>navigator.serviceWorker.register("sw.js").catch(()=>{}));
