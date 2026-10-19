/* One intake state, independent clients, native recording and durable original files. */
const $ = selector => document.querySelector(selector);
const labels = {company:'Empresa', brand:'Marca', website:'Site', offering:'Produto ou serviço', audience:'Público', objective:'Objetivo', differentials:'Diferenciais', tone:'Tom de voz', restrictions:'Restrições', channels:'Canais', context:'Contexto adicional'};
const kinds = {text:'Texto', document:'Documento', image:'Imagem', audio:'Áudio'};
let intake, currentSource, pendingUploads = 0, recorder, stream, recordTimer, recordingClient;
let activeRequests = 0, fieldsDirty = false, renderedSources = '', pollBusy = false, recordingStarted = 0;
const client = () => $('#client').value;
const draftKey = () => 'sowads-briefing-draft:' + client();
const fieldsDraftKey = () => 'sowads-briefing-fields:' + client();
const make = (tag, text, cls) => {const node=document.createElement(tag);if(text!==undefined)node.textContent=text;if(cls)node.className=cls;return node;};
const notify = message => {$('#notice').textContent=message;};
const sourceUrl = id => '/api/intake/source?client='+encodeURIComponent(client())+'&id='+encodeURIComponent(id);

function lock() {
  $('#client').disabled=activeRequests>0 || pendingUploads>0 || Boolean(recorder);
  $('#generate').disabled=activeRequests>0 || pendingUploads>0 || Boolean(recorder) || Boolean(intake?.sources.some(x=>x.status==='processing'));
  $('#send').disabled=activeRequests>0;
  $('#receive').disabled=activeRequests>0 || !intake?.packages.length || intake.packages.at(-1).source_revision!==intake.revision;
}
async function api(path, data) {
  activeRequests++;lock();
  try {
    const response=await fetch(path,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({client:client(),...data})});
    const result=await response.json();if(!response.ok)throw Error(result.error||'Não foi possível salvar.');return result;
  } finally {activeRequests--;lock();}
}
async function refresh(forceFields=false) {
  const requestedClient=client();
  const response=await fetch('/api/intake?client='+encodeURIComponent(requestedClient));
  if(!response.ok)throw Error('Não foi possível carregar o briefing.');
  const result=await response.json();if(requestedClient!==client())return;
  intake=result;render(forceFields);
}
function render(forceFields=false) {
  const signature=JSON.stringify(intake.sources);
  if(renderedSources!==signature){
    renderedSources=signature;$('#sources').replaceChildren();
    for(const source of intake.sources){
      const card=make('article',undefined,'source');const top=make('div',undefined,'source-header');const name=make('div');
      name.append(make('div',kinds[source.kind],'source-type'),make('div',source.name,'source-name'));
      let status=source.status==='processing'?'Lendo material…':source.user_text?'Descrição adicionada':source.status==='ready'?(source.kind==='audio'?'Transcrição pronta':source.kind==='image'?'Texto identificado':'Recebido'):'Precisa de descrição';
      top.append(name,make('span',status,'badge '+(source.status==='processing'||source.status==='needs_input'?'pending':'good')));card.append(top);
      if(source.kind==='image'){const image=make('img');image.alt='Referência anexada: '+source.name;image.src=sourceUrl(source.id);image.loading='lazy';image.onerror=()=>{image.hidden=true;};card.append(image);}
      if(source.kind==='audio'){const audio=make('audio');audio.controls=true;audio.preload='metadata';audio.src=sourceUrl(source.id);card.append(audio);}
      const text=source.user_text||source.text;if(text)card.append(make('div',text.slice(0,1600)+(text.length>1600?'…':''),'source-text'));
      const foot=make('div',undefined,'source-foot');foot.append(make('span',source.warning||'O original fica preservado no documento inicial.','small muted'));
      const edit=make('button',source.kind==='audio'?'Revisar transcrição':'Ver / complementar','quiet');edit.onclick=()=>openSource(source.id);foot.append(edit);card.append(foot);$('#sources').append(card);
    }
    $('#sources').scrollTop=$('#sources').scrollHeight;
  }
  $('#source-count').textContent=intake.sources.length;$('#pending-count').textContent=intake.sources.filter(x=>x.status==='processing').length;
  $('#material-count').textContent=intake.sources.length;
  $('#sources-empty').classList.toggle('hidden',intake.sources.length>0);
  $('.brand-avatar').textContent=client()==='demo-aurora'?'A':'S';
  if(forceFields||!fieldsDirty){let draft=null;try{draft=JSON.parse(localStorage.getItem(fieldsDraftKey()));}catch{}for(const key of Object.keys(labels))$('#field-'+key).value=(draft||intake.fields)[key]||'';if(draft){fieldsDirty=true;$('#fields-status').textContent=' Rascunho recuperado; salve para incluir no documento.';}}
  const pkg=intake.packages.at(-1);$('#package-panel').classList.toggle('hidden',!pkg);
  if(pkg){
    const stale=pkg.source_revision!==intake.revision;
    $('#package-version').textContent=`Versão ${pkg.version} · ${pkg.source_count} materiais`+(stale?' · gere novamente para incluir alterações':' · disponível para o MCP');
    $('#missing').textContent=pkg.missing_information.length?'A complementar: '+pkg.missing_information.join(', '):'Informações essenciais presentes. O entendimento ainda passa por revisão.';
    $('#downloads').replaceChildren();
    for(const [format,label]of [['md','Documento'],['json','JSON'],['zip','Pacote ZIP']]){const link=make('a',label);link.href='/api/intake/package?client='+encodeURIComponent(client())+'&format='+format+'&version='+pkg.version+'&download=1';$('#downloads').append(link);}
    const receipt=intake.last_receipt;$('#receipt').classList.toggle('hidden',!receipt);
    if(receipt)$('#receipt').textContent=`MCP local recebeu a versão ${receipt.version}: ${receipt.sources_received} materiais e ${receipt.text_characters_received} caracteres. A interpretação pelo agente é a próxima etapa.`+(receipt.source_revision!==intake.revision?' Há alterações posteriores.':'');
  }
  lock();
}
for(const [key,label]of Object.entries(labels)){
  const wrapper=make('label',label,key==='context'?'wide':'');const input=make(key==='context'?'textarea':'input');input.id='field-'+key;input.maxLength=10000;input.autocomplete='off';input.oninput=()=>{fieldsDirty=true;const draft={};for(const key of Object.keys(labels))draft[key]=$('#field-'+key).value;localStorage.setItem(fieldsDraftKey(),JSON.stringify(draft));$('#fields-status').textContent=' Alterações ainda não salvas.';};wrapper.append(input);$('#fields').append(wrapper);
}
async function sendText(){const text=$('#message').value;if(!text.trim())return;await api('/api/intake/text',{text});$('#message').value='';localStorage.removeItem(draftKey());await refresh();notify('Texto adicionado ao briefing.');}
async function saveFields(){const fields={};for(const key of Object.keys(labels))fields[key]=$('#field-'+key).value;await api('/api/intake/fields',{fields});fieldsDirty=false;localStorage.removeItem(fieldsDraftKey());$('#fields-status').textContent=' Informações salvas.';await refresh();}
function encode(file){return new Promise((resolve,reject)=>{const reader=new FileReader();reader.onload=()=>resolve(reader.result.split(',')[1]);reader.onerror=()=>reject(Error('Não foi possível ler o arquivo.'));reader.readAsDataURL(file);});}
async function upload(files,origin='upload'){
  for(const file of files){
    if(file.size>25*1024*1024){notify(file.name+': limite de 25 MB por arquivo.');continue;}
    pendingUploads++;lock();notify('Recebendo '+file.name+'…');
    try{const base64=await encode(file);const result=await api('/api/intake/upload',{name:file.name,base64,mime:file.type,origin});notify(result.duplicate?'Este arquivo já está no briefing.':'Material recebido. A leitura acontece em segundo plano.');await refresh();}catch(error){notify(error.message);}finally{pendingUploads--;lock();}
  }
}
function openSource(id){currentSource=id;const source=intake.sources.find(x=>x.id===id);$('#source-title').textContent=source.name;$('#source-warning').textContent=source.warning||'Você pode complementar ou corrigir o conteúdo recebido.';$('#source-extracted').textContent=source.text||'Ainda não há texto extraído.';$('#source-annotation').value=source.user_text||source.text||'';$('#source-media').replaceChildren();$('#retry-source').classList.toggle('hidden',!source.original);$('#retry-source').disabled=source.status==='processing';if(source.kind==='image'){const image=make('img');image.src=sourceUrl(id);image.alt='Material original';image.style.maxWidth='100%';$('#source-media').append(image);}if(source.kind==='audio'){const audio=make('audio');audio.controls=true;audio.src=sourceUrl(id);$('#source-media').append(audio);}$('#source-dialog').showModal();}
$('#retry-source').onclick=async()=>{try{await api('/api/intake/retry',{source_id:currentSource});$('#source-dialog').close();await refresh();notify('Leitura iniciada novamente. Sua descrição revisada permanece preservada.');}catch(error){notify(error.message);}};
$('#save-annotation').onclick=async()=>{try{await api('/api/intake/annotate',{source_id:currentSource,text:$('#source-annotation').value});$('#source-dialog').close();await refresh();notify('Descrição revisada salva. Gere uma nova versão para atualizar o MCP.');}catch(error){notify(error.message);}};
document.querySelectorAll('[data-close]').forEach(button=>button.onclick=()=>$('#'+button.dataset.close).close());
$('#attach').onclick=()=>$('#file-input').click();$('#file-input').onchange=async event=>{await upload([...event.target.files]);event.target.value='';};
$('#send').onclick=()=>sendText().catch(error=>notify(error.message));$('#save-fields').onclick=()=>saveFields().catch(error=>notify(error.message));
$('#message').oninput=()=>localStorage.setItem(draftKey(),$('#message').value);
document.addEventListener('paste',event=>{if(event.target.closest('dialog'))return;const files=[...event.clipboardData.items].filter(item=>item.kind==='file'&&item.type.startsWith('image/')).map(item=>item.getAsFile()).filter(Boolean);if(files.length){event.preventDefault();upload(files,'paste');}});
let dragDepth=0;document.addEventListener('dragover',event=>{if(event.dataTransfer.types.includes('Files'))event.preventDefault();});document.addEventListener('dragenter',event=>{if(event.dataTransfer.types.includes('Files')){dragDepth++;$('#composer').classList.add('dragging');}});document.addEventListener('dragleave',()=>{dragDepth=Math.max(0,dragDepth-1);if(!dragDepth)$('#composer').classList.remove('dragging');});document.addEventListener('drop',event=>{event.preventDefault();dragDepth=0;$('#composer').classList.remove('dragging');if(event.dataTransfer.files.length)upload([...event.dataTransfer.files]);});
function stopRecording(){if(recorder&&recorder.state==='recording')recorder.stop();}
$('#record').onclick=async()=>{
  if(recorder){stopRecording();return;}
  if(!navigator.mediaDevices?.getUserMedia||!window.MediaRecorder){notify('Gravação indisponível neste navegador. Você pode anexar um áudio pronto.');return;}
  try{
    recordingClient=client();stream=await navigator.mediaDevices.getUserMedia({audio:true});
    if(recordingClient!==client()){stream.getTracks().forEach(t=>t.stop());return;}
    const mime=['audio/webm;codecs=opus','audio/mp4','audio/ogg;codecs=opus'].find(type=>MediaRecorder.isTypeSupported(type));recorder=new MediaRecorder(stream,mime?{mimeType:mime}:{});
    const chunks=[];recorder.ondataavailable=event=>{if(event.data.size)chunks.push(event.data);};
    recorder.onstop=async()=>{const type=recorder.mimeType;clearInterval(recordTimer);stream.getTracks().forEach(track=>track.stop());recorder=null;$('#record').textContent='◉ Gravar áudio';$('#record').classList.remove('recording');$('#record-line').classList.add('hidden');const blob=new Blob(chunks,{type});const ext=type.includes('mp4')?'m4a':type.includes('ogg')?'ogg':'webm';await upload([new File([blob],'briefing-'+new Date().toISOString().replaceAll(':','-')+'.'+ext,{type})],'recording');lock();};
    recorder.start(1000);recordingStarted=Date.now();$('#record').textContent='■ Parar e anexar';$('#record').classList.add('recording');$('#record-line').classList.remove('hidden');$('#record-line').textContent='Gravando… fale sobre a marca e o que quer promover.';
    recordTimer=setInterval(()=>{const secs=Math.floor((Date.now()-recordingStarted)/1000);$('#record-line').textContent=`Gravando ${Math.floor(secs/60)}:${String(secs%60).padStart(2,'0')} · toque em parar para anexar`;if(secs>=600)stopRecording();},1000);lock();
  }catch(error){stream?.getTracks().forEach(track=>track.stop());recorder=null;lock();notify('Não foi possível acessar o microfone. Confira a permissão ou anexe um áudio.');}
};
$('#generate').onclick=async()=>{try{if($('#message').value.trim())await sendText();if(fieldsDirty)await saveFields();notify('Reunindo o briefing e os originais…');await api('/api/intake/generate',{revision:intake.revision});await refresh();notify('Documento inicial gerado. Você pode revisar e verificar o recebimento pelo MCP.');}catch(error){notify(error.message);}};
$('#preview').onclick=async()=>{try{const version=intake.packages.at(-1).version;const response=await fetch('/api/intake/package?client='+encodeURIComponent(client())+'&format=md&version='+version);if(!response.ok)throw Error('Documento indisponível.');$('#document-preview').textContent=await response.text();$('#document-dialog').showModal();}catch(error){notify(error.message);}};
$('#receive').onclick=async()=>{try{notify('Conferindo documento e fontes pela conexão MCP local…');await api('/api/intake/receive',{});await refresh();notify('Recebimento confirmado no MCP local. Nenhuma produção foi iniciada.');}catch(error){notify(error.message);}};
$('#client').onchange=()=>{renderedSources='';fieldsDirty=false;$('#fields-status').textContent='';$('#message').value=localStorage.getItem(draftKey())||'';notify('');refresh(true).catch(error=>notify(error.message));};
$('#message').value=localStorage.getItem(draftKey())||'';
refresh(true).catch(error=>notify(error.message));
setInterval(async()=>{if(pollBusy||activeRequests)return;pollBusy=true;try{await refresh();}catch{}finally{pollBusy=false;}},2500);
window.addEventListener('beforeunload',event=>{if(recorder||pendingUploads||fieldsDirty||activeRequests){event.preventDefault();event.returnValue='';}});
$('#brand-settings').onclick=()=>{const section=$('#brand-information');section.open=true;section.scrollIntoView({behavior:'smooth',block:'start'});document.body.classList.remove('menu-open');};
function closeMobileMenu(){document.body.classList.remove('menu-open');$('#mobile-menu').setAttribute('aria-expanded','false');}
$('#collapse-menu').onclick=()=>{if(innerWidth<=700)closeMobileMenu();else document.body.classList.toggle('menu-collapsed');};
$('#mobile-menu').onclick=()=>{const open=document.body.classList.toggle('menu-open');$('#mobile-menu').setAttribute('aria-expanded',String(open));};
document.addEventListener('click',event=>{if(innerWidth<=700&&document.body.classList.contains('menu-open')&&!event.target.closest('#sidebar')&&!event.target.closest('#mobile-menu')){document.body.classList.remove('menu-open');$('#mobile-menu').setAttribute('aria-expanded','false');}});
document.addEventListener('keydown',event=>{if(event.key==='Escape')closeMobileMenu();});
$('#sidebar').querySelectorAll('nav a').forEach(link=>link.addEventListener('click',()=>{if(innerWidth<=700)closeMobileMenu();}));
