'use strict';
document.addEventListener('DOMContentLoaded', () => {
  const $ = (s, root=document) => root.querySelector(s);
  const $$ = (s, root=document) => [...root.querySelectorAll(s)];
  const escape = value => String(value ?? '').replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
  let csrf = $('meta[name="csrf-token"]')?.content;
  let toastTimer;
  function toast(message, error=false) {
    const el=$('#toast'); el.textContent=message; el.className='visible'+(error?' error':'');
    clearTimeout(toastTimer); toastTimer=setTimeout(()=>el.className='',6500);
  }
  async function api(url, options={}) {
    const headers = {...options.headers, 'X-CSRF-Token':csrf};
    if (options.body && !(options.body instanceof FormData)) {
      headers['Content-Type']='application/json'; options.body=JSON.stringify(options.body);
    }
    const response=await fetch(url,{...options,headers,credentials:'same-origin'});
    const data=await response.json().catch(()=>({detail:'The server returned an unexpected response.'}));
    if(!response.ok) {
      if(response.status===401 && !location.pathname.startsWith('/login')) location.href='/login';
      throw new Error(typeof data.detail==='string'?data.detail:'Check the form fields and try again.');
    }
    return data;
  }
  async function busy(button, task, label='Working…') {
    if(!button)return;
    const old=button.innerHTML;button.disabled=true;button.textContent=label;
    try{return await task();}catch(error){toast(error.message,true);}finally{button.disabled=false;button.innerHTML=old;}
  }
  $('#mobile-menu')?.addEventListener('click',()=>$('#sidebar').classList.toggle('open'));
  document.addEventListener('keydown', e=>{if(e.key==='/'&&!['INPUT','TEXTAREA','SELECT'].includes(document.activeElement.tagName)){e.preventDefault();$('.global-search input')?.focus();}});
  $('#logout')?.addEventListener('click',e=>busy(e.currentTarget,async()=>{await api('/api/v1/auth/logout',{method:'POST'});location.href='/login';}));
  let registration=false;
  $('#auth-toggle')?.addEventListener('click',()=>{
    registration=!registration;$('.register-only').hidden=!registration;
    $$('.register-only input').forEach(el=>el.required=registration);
    $('#auth-heading').textContent=registration?'Create your workspace':'Welcome back';
    $('#auth-subtitle').textContent=registration?'A private home for your contract intelligence.':'Sign in to see the full picture.';
    $('#auth-submit').textContent=registration?'Create workspace':'Sign in';
    $('#auth-toggle').textContent=registration?'Sign in instead':'Create a workspace';
    $('#auth-form [name=password]').minLength=registration?12:1;
    $('#auth-form [name=password]').autocomplete=registration?'new-password':'current-password';
  });
  $('#auth-form')?.addEventListener('submit',async e=>{
    e.preventDefault();const button=$('[type=submit]',e.target);const data=Object.fromEntries(new FormData(e.target));
    $('#auth-error').textContent='';
    await busy(button,async()=>{try{await api('/api/v1/auth/'+(registration?'register':'login'),{method:'POST',body:data});location.href='/dashboard';}catch(error){$('#auth-error').textContent=error.message;throw error;}},registration?'Creating workspace…':'Signing in…');
  });
  $('#demo-login')?.addEventListener('click',e=>busy(e.currentTarget,async()=>{await api('/api/v1/auth/demo',{method:'POST'});location.href='/dashboard';},'Opening demo…'));

  // Uploads use native XHR only for its byte-level upload progress events.
  let selectedFiles=[];
  const zone=$('#drop-zone'),fileInput=$('#file-input');
  function showFiles(files) {
    selectedFiles=[...files].slice(0,10);
    $('#file-list').innerHTML=selectedFiles.map((file,i)=>`<div class="file-entry"><span>${escape(file.name)}</span><small>${(file.size/1024/1024).toFixed(2)} MB</small><button type="button" class="icon-button remove-file" data-index="${i}" aria-label="Remove file">×</button></div>`).join('');
  }
  zone?.addEventListener('click',()=>fileInput.click());
  zone?.addEventListener('keydown',e=>{if(e.key==='Enter'||e.key===' '){e.preventDefault();fileInput.click();}});
  fileInput?.addEventListener('change',()=>showFiles(fileInput.files));
  zone?.addEventListener('dragover',e=>{e.preventDefault();zone.classList.add('dragging');});
  zone?.addEventListener('dragleave',()=>zone.classList.remove('dragging'));
  zone?.addEventListener('drop',e=>{e.preventDefault();zone.classList.remove('dragging');showFiles(e.dataTransfer.files);});
  $('#file-list')?.addEventListener('click',e=>{const b=e.target.closest('.remove-file');if(b){selectedFiles.splice(+b.dataset.index,1);showFiles(selectedFiles);}});
  $('#upload-form')?.addEventListener('submit',async e=>{
    e.preventDefault();if(!selectedFiles.length){toast('Choose at least one document.',true);return;}
    const button=$('#upload-submit');
    await busy(button,async()=>{
      const form=new FormData(e.target);form.delete('files');selectedFiles.forEach(file=>form.append('files',file));
      const result=await new Promise((resolve,reject)=>{
        const xhr=new XMLHttpRequest();xhr.open('POST','/api/v1/documents/upload');xhr.setRequestHeader('X-CSRF-Token',csrf);
        xhr.upload.onprogress=e=>{if(e.lengthComputable)button.textContent=`Uploading ${Math.round(100*e.loaded/e.total)}%`;};
        xhr.onload=()=>{try{const data=JSON.parse(xhr.responseText);xhr.status<300?resolve(data):reject(new Error(typeof data.detail==='string'?data.detail:'Upload failed.'));}catch(_){reject(new Error('Upload failed. Refresh and try again.'));}};
        xhr.onerror=()=>reject(new Error('Connection interrupted. Try again.'));xhr.send(form);
      });
      $('#upload-results').innerHTML=result.items.map(item=>`<div class="upload-result"><div><strong>${escape(item.filename)}</strong><small class="${item.error?'error':''}" data-doc="${escape(item.document_id||'')}">${escape(item.error||(item.duplicate?'Duplicate detected — linked to the preserved original.':'Queued for extraction and analysis…'))}</small></div>${item.contract_id?`<a class="button small" href="/contracts/${encodeURIComponent(item.contract_id)}">Open contract</a>`:''}</div>`).join('');
      selectedFiles=[];showFiles([]);toast('Upload complete. Documents are processing.');
      const docs=result.items.filter(i=>i.document_id&&!i.duplicate);
      let polls=0;
      const poll=async()=>{
        const states=await Promise.all(docs.map(async item=>{
          const d=await api('/api/v1/documents/'+encodeURIComponent(item.document_id));
          const row=$(`[data-doc="${item.document_id}"]`);if(row){row.textContent=d.error||d.status.replaceAll('_',' ');row.classList.toggle('error',d.status==='FAILED');}
          return ['COMPLETED','NEEDS_REVIEW','FAILED'].includes(d.status);
        }));
        if(states.some(s=>!s)&&++polls<300)setTimeout(()=>poll().catch(error=>toast(error.message,true)),2500);
      };
      if(docs.length)setTimeout(()=>poll().catch(error=>toast(error.message,true)),1200);
    },'Uploading…');
  });

  $$('.close-dialog').forEach(b=>b.addEventListener('click',()=>b.closest('dialog').close()));
  $$('dialog').forEach(d=>d.addEventListener('click',e=>{if(e.target===d){const r=d.getBoundingClientRect();if(e.clientX<r.left||e.clientX>r.right||e.clientY<r.top||e.clientY>r.bottom)d.close();}}));
  $$('.review-trigger').forEach(button=>button.addEventListener('click',()=>{
    const form=$('#review-form');form.reset();form.finding_id.value=button.dataset.id;$('#review-title').textContent=button.dataset.title;$('#review-dialog').showModal();
  }));
  $('#review-form')?.addEventListener('submit',e=>{
    e.preventDefault();busy($('[type=submit]',e.target),async()=>{
      const data=Object.fromEntries(new FormData(e.target));const id=data.finding_id;delete data.finding_id;if(!data.severity)delete data.severity;
      await api(`/api/v1/reviews/${encodeURIComponent(id)}/decision`,{method:'POST',body:data});$('#review-dialog').close();toast('Decision saved to the audit trail.');setTimeout(()=>location.reload(),650);
    },'Saving decision…');
  });
  $$('.obligation-trigger').forEach(b=>b.addEventListener('click',()=>{
    const f=$('#obligation-form');f.elements.id.value=b.dataset.id;f.owner.value=b.dataset.owner;f.due_date.value=b.dataset.date;f.status.value=b.dataset.status;$('#obligation-dialog').showModal();
  }));
  $('#obligation-form')?.addEventListener('submit',e=>{
    e.preventDefault();busy($('[type=submit]',e.target),async()=>{
      const data=Object.fromEntries(new FormData(e.target));const id=data.id;delete data.id;if(!data.due_date)delete data.due_date;
      await api(`/api/v1/obligations/${encodeURIComponent(id)}`,{method:'PATCH',body:data});$('#obligation-dialog').close();toast('Obligation updated.');setTimeout(()=>location.reload(),650);
    },'Saving…');
  });
  $('#contract-edit-form')?.addEventListener('submit',e=>{e.preventDefault();busy($('[type=submit]',e.target),async()=>{await api('/api/v1/contracts/'+encodeURIComponent(e.target.dataset.contract),{method:'PATCH',body:Object.fromEntries(new FormData(e.target))});toast('Contract information saved.');setTimeout(()=>location.reload(),650);},'Saving…');});
  $$('.archive-contract').forEach(b=>b.addEventListener('click',()=>busy(b,async()=>{await api('/api/v1/contracts/'+encodeURIComponent(b.dataset.contract),{method:'DELETE'});location.href='/contracts';},'Archiving…')));
  $('#member-form')?.addEventListener('submit',e=>{e.preventDefault();busy($('[type=submit]',e.target),async()=>{await api('/api/v1/settings/members',{method:'POST',body:Object.fromEntries(new FormData(e.target))});toast('Workspace member created.');setTimeout(()=>location.reload(),650);},'Adding member…');});
  $('#policy-form')?.addEventListener('submit',e=>{
    e.preventDefault();busy($('[type=submit]',e.target),async()=>{
      const form=new FormData(e.target);const data=Object.fromEntries(form);data.required_categories=form.getAll('required_categories');data.preferred_payment_days=+data.preferred_payment_days;
      const result=await api('/api/v1/settings/policy',{method:'POST',body:data});toast(`Policy version ${result.version} saved. Re-run analysis to apply it.`);
    },'Saving policy…');
  });
  $('#compare-form')?.addEventListener('submit',e=>{
    e.preventDefault();busy($('[type=submit]',e.target),async()=>{
      const data=await api('/api/v1/comparisons/contracts',{method:'POST',body:Object.fromEntries(new FormData(e.target))});
      $('#comparison-results').innerHTML=`<div class="compare-result-bar"><strong>${data.results.length} changed provisions</strong><span>Structural alignment · Word-level differences</span></div>`+(data.results.length?data.results.map(r=>`<article class="panel comparison-row"><header><h3>${escape(r.category)}</h3><span class="badge ${r.status==='Added'?'active':r.status==='Deleted'?'rejected':'pending-review'}">${escape(r.status)}</span>${r.numbers_changed?'<span class="subtle-label">Numbers or dates changed</span>':''}</header><div class="comparison-columns"><div><h4>Original · ${r.left_page?'page '+r.left_page:'Absent'}</h4>${escape(r.left||'No corresponding clause.')}</div><div><h4>Revised · ${r.right_page?'page '+r.right_page:'Absent'}</h4>${escape(r.right||'No corresponding clause.')}</div></div><div class="comparison-changes">${r.changes.map(c=>`${c.before?`<span class="diff-deleted">${escape(c.before)}</span> `:''}${c.after?`<span class="diff-added">${escape(c.after)}</span>`:''}`).join(' ')}</div><div class="comparison-impact">Review impact: ${escape(r.risk_impact)}</div></article>`).join(''):'<div class="empty"><h3>No textual changes identified</h3><p>The aligned clauses have the same source text.</p></div>');
    },'Comparing documents…');
  });
  let chatSession=null;
  $$('.suggestion').forEach(b=>b.addEventListener('click',()=>{$('#chat-form [name=question]').value=b.dataset.question;$('#chat-form').requestSubmit();}));
  $('#chat-form')?.addEventListener('submit',e=>{
    e.preventDefault();const f=e.target;const question=f.question.value.trim();if(question.length<3)return;
    busy($('[type=submit]',f),async()=>{
      const messages=$('#chat-messages');$('.assistant-welcome')?.remove();messages.insertAdjacentHTML('beforeend',`<div class="chat-question"><span>${escape(question)}</span></div>`);f.question.value='';messages.scrollTop=messages.scrollHeight;
      const data=await api('/api/v1/chat/query',{method:'POST',body:{question,contract_ids:f.contract_id.value?[f.contract_id.value]:[],session_id:chatSession,semantic:f.semantic.checked}});chatSession=data.session_id;
      messages.insertAdjacentHTML('beforeend',`<div class="chat-answer"><p>${escape(data.answer)}</p>${data.citations.map((c,i)=>`<a href="/contracts/${encodeURIComponent(c.contract_id)}#clause-${encodeURIComponent(c.clause_id)}" class="chat-citation"><strong>[${i+1}] ${escape(c.contract_title)} · ${escape(c.category)} · p. ${c.page}</strong><blockquote>${escape(c.text)}</blockquote></a>`).join('')}</div>`);messages.scrollTop=messages.scrollHeight;
    },'Searching…');
  });
  $('#chat-form [name=question]')?.addEventListener('keydown',e=>{if(e.key==='Enter'&&!e.shiftKey){e.preventDefault();e.target.form.requestSubmit();}});

  const compareParams=new URLSearchParams(location.search);if($('#compare-form')){if(compareParams.has('left'))$('#compare-form [name=left_id]').value=compareParams.get('left');if(compareParams.has('right'))$('#compare-form [name=right_id]').value=compareParams.get('right');}
  function tab(name) {
    $$('.tab-content').forEach(p=>p.hidden=p.id!=='tab-'+name);
    $$('[data-tab]').forEach(b=>{b.classList.toggle('selected',b.dataset.tab===name);b.setAttribute('aria-selected',String(b.dataset.tab===name));});
  }
  $$('[data-tab]').forEach(b=>b.addEventListener('click',()=>tab(b.dataset.tab)));
  $$('[data-open-metadata]').forEach(b=>b.addEventListener('click',e=>{e.preventDefault();tab('metadata');$('#tab-metadata').scrollIntoView({behavior:'smooth'});}));
  function hashNavigation() {
    const id=location.hash.slice(1);if(!id)return;
    const el=document.getElementById(id);if(!el)return;
    if(id.startsWith('finding-'))tab('findings');
    if(id.startsWith('clause-')){tab('document');el.open=true;}
    if(id.startsWith('source-page-'))tab('document');
    setTimeout(()=>el.scrollIntoView({behavior:'smooth',block:'center'}),70);
  }
  window.addEventListener('hashchange',hashNavigation);hashNavigation();
  $('#clause-search')?.addEventListener('input',e=>{
    const query=e.target.value.toLowerCase();$$('.clause-accordion').forEach(c=>c.hidden=!c.textContent.toLowerCase().includes(query));
  });
  $$('.source-jump').forEach(a=>a.addEventListener('click',e=>{
    e.preventDefault();const target=$('#source-page-'+a.dataset.page);if(target){$$('.document-page').forEach(p=>p.classList.remove('selected-page'));target.classList.add('selected-page');target.scrollIntoView({behavior:'smooth',block:'start'});}
  }));
  $('#document-version')?.addEventListener('change',e=>location.href=e.target.value);
  $('#reanalyze')?.addEventListener('click',e=>busy(e.currentTarget,async()=>{
    const data=await api(`/api/v1/contracts/${encodeURIComponent(e.currentTarget.dataset.contract)}/analyze?semantic=${$('#semantic-reanalysis')?.checked?'true':'false'}`,{method:'POST'});toast(data.status==='ALREADY_RUNNING'?'Analysis is already running.':'Analysis queued. Refresh shortly to see the result.');
  },'Queuing analysis…'));

  if(window.Chart) {
    Chart.defaults.font.family="'Inter', 'Segoe UI', sans-serif";Chart.defaults.font.size=10;Chart.defaults.color='#9ba9b2';Chart.defaults.plugins.legend.display=false;
    const palette=['#198e77','#78b9a4','#a7cebd','#c9e2d4','#e0ece4'];
    const barOptions={responsive:true,maintainAspectRatio:false,plugins:{legend:{display:false},tooltip:{backgroundColor:'#305b4b',padding:12,cornerRadius:6}},scales:{x:{grid:{display:false},border:{display:false},ticks:{font:{size:10}}},y:{beginAtZero:true,grid:{color:'#f0f3f5',drawTicks:false},border:{display:false},ticks:{padding:8,precision:0,font:{size:9}}}}};
    const portfolio=$('#portfolio-chart');if(portfolio){const data=JSON.parse(portfolio.dataset.values);new Chart(portfolio,{type:'bar',data:{labels:Object.keys(data),datasets:[{data:Object.values(data),backgroundColor:palette,borderRadius:5,maxBarThickness:38}]},options:barOptions});}
    const risk=$('#risk-chart');if(risk){const data=JSON.parse(risk.dataset.values);const labels=['CRITICAL','HIGH','MEDIUM','LOW','INFORMATIONAL'];new Chart(risk,{type:'doughnut',data:{labels,datasets:[{data:labels.map(s=>data[s]||0),backgroundColor:['#e6959d','#efbc83','#f1dd9c','#89bfaa','#b8c9d7'],borderWidth:3,borderColor:'#fff',borderRadius:3,hoverOffset:3}]},options:{responsive:true,maintainAspectRatio:false,cutout:'79%',plugins:{legend:{display:false},tooltip:{backgroundColor:'#305b4b'}}}});}
    $$('.analytics-chart').forEach(canvas=>{const data=JSON.parse(canvas.dataset.values);new Chart(canvas,{type:'bar',data:{labels:Object.keys(data),datasets:[{data:Object.values(data),backgroundColor:'#86bca5',borderRadius:4}]},options:barOptions});});
    const types=$('#type-chart');if(types){const data=JSON.parse(types.dataset.values);new Chart(types,{type:'bar',data:{labels:Object.keys(data),datasets:[{data:Object.values(data),backgroundColor:'#86bca5',borderRadius:4}]},options:barOptions});}
  }
});
