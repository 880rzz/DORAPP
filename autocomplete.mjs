const fold = value => String(value ?? "").normalize("NFD").replace(/\p{M}/gu,"").toLocaleLowerCase("hu").trim();
const sort = new Intl.Collator("hu",{sensitivity:"base"});
let sequence=0;
function loadStyles(){
  if(document.querySelector("link[data-dor-typeahead]"))return;
  const css=document.createElement("link");
  css.rel="stylesheet"; css.href=new URL("./autocomplete.css?v=2",import.meta.url);
  css.dataset.dorTypeahead=""; document.head.append(css);
}
export function attachSuggestions(input, candidates, {min=1,onChoose,aliases,matchPhone=false}={}){
  if(!input || input.dataset.dorTypeahead)return;
  loadStyles();
  input.dataset.dorTypeahead="true";
  if(!input.hasAttribute("aria-label")&&!input.hasAttribute("aria-labelledby")&&input.labels?.length)
    input.setAttribute("aria-label",[...input.labels].map(label=>label.textContent.trim()).join(" "));
  const anchor=document.createElement("span"),list=document.createElement("span");
  anchor.className="dor-typeahead"; list.className="dor-typeahead-list";
  list.id="dor-typeahead-list-"+(++sequence); list.hidden=true; list.setAttribute("role","listbox");
  list.setAttribute("aria-label","Gépelés közbeni javaslatok");
  input.before(anchor); anchor.append(input,list);
  input.setAttribute("role","combobox"); input.setAttribute("aria-autocomplete","list");
  input.setAttribute("aria-expanded","false"); input.setAttribute("aria-controls",list.id);
  let rows=[],active=-1,ticket=0,composing=false,committing=false;
  function close(){
    ticket++; active=-1; rows=[]; list.hidden=true; list.replaceChildren();
    input.setAttribute("aria-expanded","false"); input.removeAttribute("aria-activedescendant");
  }
  function highlight(i){
    active=i;
    [...list.children].forEach((el,k)=>el.setAttribute("aria-selected",String(k===i)));
    if(i<0){input.removeAttribute("aria-activedescendant");return;}
    input.setAttribute("aria-activedescendant",list.children[i].id);
    list.children[i].scrollIntoView({block:"nearest"});
  }
  function choose(i){
    const row=rows[i]; if(!row)return;
    close(); committing=true;
    input.value=row.label;
    if(onChoose)onChoose(row);
    else input.dispatchEvent(new Event("input",{bubbles:true}));
    committing=false;
  }
  async function show(allowEmpty=false){
    close();
    if(input.disabled||composing||committing)return;
    const q=fold(input.value), version=ticket;
    if(!allowEmpty&&q.length<min)return;
    let options;
    try{options=await candidates(q);}catch{return;}
    if(version!==ticket||document.activeElement!==input||input.disabled)return;
    const unique=new Map();
    for(const entry of options||[]){
      const row=typeof entry==="string"?{label:entry}:entry;
      if(typeof row?.label!=="string"||!row.label.trim())continue;
      const label=fold(row.label), alt=fold((aliases?.(row.label)||[]).join(" ")+" "+(row.hint||""));
      const ph=matchPhone&&/^[+()0-9. /-]+$/.test(q)&&q.replace(/\D/g,"").length>=3 &&
        row.label.replace(/\D/g,"").includes(q.replace(/\D/g,""));
      const tokens=q.split(/\s+/).filter(Boolean);
      if(q&&!ph&&!tokens.every(t=>label.includes(t)||alt.includes(t)))continue;
      const key=row.value??label;
      const rank=label===q?0:label.startsWith(q)?1:label.includes(q)?2:3;
      if(!unique.has(key)||unique.get(key).rank>rank)unique.set(key,{...row,rank});
    }
    rows=[...unique.values()].sort((a,b)=>a.rank-b.rank||a.label.length-b.label.length||sort.compare(a.label,b.label)).slice(0,8);
    if(!rows.length)return;
    rows.forEach((row,i)=>{
      const option=document.createElement("span");
      option.className="dor-typeahead-option"; option.id=list.id+"-"+i;
      option.setAttribute("role","option");option.setAttribute("aria-selected","false");
      option.textContent=row.label;
      option.addEventListener("mousedown",event=>event.preventDefault());
      option.addEventListener("click",()=>choose(i));
      list.append(option);
    });
    list.hidden=false; input.setAttribute("aria-expanded","true");
    if(allowEmpty)highlight(0);
  }
  input.addEventListener("input",()=>void show());
  input.addEventListener("compositionstart",()=>{composing=true;close();});
  input.addEventListener("compositionend",()=>{composing=false;void show();});
  input.addEventListener("focus",()=>{if(input.value)void show();});
  // Let a touch/click on an option complete before focus leaves the field.
  anchor.addEventListener("focusout",()=>setTimeout(()=>{if(!anchor.contains(document.activeElement))close();},120));
  input.addEventListener("keydown",event=>{
    if(event.isComposing)return;
    if(event.key==="Escape"&&!list.hidden){event.preventDefault();event.stopPropagation();close();return;}
    if(event.key==="Tab"){close();return;}
    if(event.key==="Enter"&&!list.hidden&&active>=0){event.preventDefault();choose(active);return;}
    if(!["ArrowDown","ArrowUp"].includes(event.key))return;
    if(list.hidden){if(event.key==="ArrowDown"){event.preventDefault();void show(true);}return;}
    event.preventDefault();
    highlight(active<0?(event.key==="ArrowDown"?0:rows.length-1):
      (active+rows.length+(event.key==="ArrowDown"?1:-1))%rows.length);
  });
  return {close};
}
export function enhancePicker(select,{aliases}={}){
  if(!select||select.dataset.dorPicker)return;
  select.dataset.dorPicker="true";
  const input=document.createElement("input");
  input.id=select.id+"-suggest"; input.autocomplete="off";input.spellcheck=false;input.maxLength=180;
  const label=[...select.labels][0];
  if(label?.htmlFor===select.id)label.htmlFor=input.id;
  else if(label)input.setAttribute("aria-label",label.textContent.trim());
  select.before(input);
  let remembered;
  const ready=()=>!select.disabled&&select.options.length>1;
  const sync=()=>{
    input.placeholder=select.options[0]?.textContent||"Kezdj el gépelni";
    input.disabled=!ready();
    if(remembered!==select.value||document.activeElement!==input){
      remembered=select.value;
      input.value=select.value?select.selectedOptions[0]?.textContent||"":"";
    }
    input.setAttribute("aria-required",String(select.required&&!input.disabled));
  };
  const helper=attachSuggestions(input,()=>[...select.options].filter(o=>o.value&&!o.disabled)
    .map(o=>({label:o.textContent,value:o.value})),{aliases,onChoose(row){
      select.value=row.value;select.dispatchEvent(new Event("change",{bubbles:true}));sync();
    }});
  select.classList.add("dor-typeahead-native");select.tabIndex=-1;select.setAttribute("aria-hidden","true");
  input.addEventListener("input",()=>{
    if(!select.value||fold(input.value)===fold(select.selectedOptions[0]?.textContent))return;
    select.value="";remembered="";
    select.dispatchEvent(new Event("change",{bubbles:true}));
  });
  input.addEventListener("blur",()=>setTimeout(()=>{
    if(document.activeElement!==input&&!select.value)input.value="";
  },160));
  select.addEventListener("change",()=>{sync();if(document.activeElement!==input)helper?.close();});
  select.addEventListener("invalid",event=>{event.preventDefault();input.focus();});
  new MutationObserver(sync).observe(select,{childList:true,attributes:true,attributeFilter:["disabled","required"]});
  sync();
}
