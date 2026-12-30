// Conversa com a IA na tela da resolução: o aluno abre "Tirar dúvida com a IA" embaixo da
// resolução e conversa sobre aquela questão. O histórico fica guardado por questão.
const conversas={}
const sugestoesConversa=errou=>[...(errou?['Por que a minha resposta está errada?']:[]),'Explica o raciocínio passo a passo','Qual é a ideia principal desta questão?']
function botaoConversa(q,errou){if(!server||!q?.id)return''
// Com dúvida digitada e não enviada (29/12), a conversa já abre e o texto volta no campo.
return`<details class="conversa" data-q="${q.id}" data-errou="${errou?1:''}" data-ao-toggle="abrirConversa(this)"${lerTexto('conv'+q.id)?' open':''}><summary><span class="conversaIcone" aria-hidden="true"><svg viewBox="0 0 24 24" width="18" height="18" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M4 5h16v11H9l-5 4V5Z"/><path d="M8 9.5h8M8 12.5h5"/></svg></span>Tirar dúvida com a IA</summary><div class="conversaCorpo"><p class="hint">Carregando…</p></div></details>`}
async function abrirConversa(el){if(!el.open||el.dataset.carregada)return;el.dataset.carregada='1'
try{const r=await buscar('/questoes/'+el.dataset.q+'/conversa/',{cache:'no-store'});const j=await r.json();if(!r.ok)throw Error(j.erro||'');conversas[el.dataset.q]=j;desenharConversa(el)}
catch(e){delete el.dataset.carregada;el.querySelector('.conversaCorpo').innerHTML=`<p class="conversaErro">${esc(e.message||'Não deu para abrir a conversa. Confira sua conexão.')}</p>`}}
// Texto da IA: escapado e montado pelo rico.js (parágrafos, listas, negrito, fórmula em destaque).
const textoConversa=t=>textoRico(t)
function balaoConversa(m){return`<div class="msg ${m.papel==='ia'?'ia':'aluno'}${m.pendente?' pendente':''}"><span class="quem">${m.papel==='ia'?'IA Vortte':'Você'}</span>${m.pendente?'<div class="copy">Pensando…</div>':m.papel==='ia'?`<div class="rico">${textoConversa(m.texto)}</div>`:`<div class="copy">${esc(m.texto)}</div>`}</div>`}
function desenharConversa(el,erro='',rascunho=''){const c=conversas[el.dataset.q],corpo=el.querySelector('.conversaCorpo'),msgs=c.mensagens||[]
if(!c.ligada){corpo.innerHTML=`<p class="hint">A conversa com a IA está desligada no momento.</p>`;return}
const vazia=!msgs.length,sem=c.restantes<=0
corpo.innerHTML=`${vazia?`<p class="hint">Pergunte o que ficou confuso nesta questão. A IA conhece o enunciado, a sua resposta e a resolução.</p><div class="conversaSugestoes">${sugestoesConversa(el.dataset.errou).map(s=>`<button type="button" data-ao-click="perguntarConversa(this,${esc(JSON.stringify(s))})"${sem?' disabled':''}>${esc(s)}</button>`).join('')}</div>`:`<div class="conversaMsgs">${msgs.map(balaoConversa).join('')}</div>`}
${erro?`<p class="conversaErro" role="alert">${esc(erro)}</p>`:''}
<div class="conversaForm"><label class="sr" for="conv${el.dataset.q}">Sua dúvida</label><textarea id="conv${el.dataset.q}" maxlength="800" rows="2" aria-label="Sua dúvida" placeholder="${sem?'Suas perguntas de hoje acabaram':'Escreva sua dúvida'}"${sem?' disabled':''} data-ao-input="guardarCampo(this)">${esc(rascunho||lerTexto('conv'+el.dataset.q))}</textarea><button type="button" class="cta" data-ao-click="perguntarConversa(this)"${sem?' disabled':''}>Perguntar</button></div>
<small class="conversaRodape">${sem?'A conversa volta amanhã.':`${c.restantes} ${c.restantes===1?'pergunta restante':'perguntas restantes'} hoje.`} Não escreva dados pessoais aqui.</small>`}
async function perguntarConversa(b,sugestao){const el=b.closest('details.conversa'),campo=el.querySelector('textarea'),texto=(sugestao||campo.value).trim()
if(!texto){campo.focus();return}
const c=conversas[el.dataset.q];el.querySelectorAll('button,textarea').forEach(x=>x.disabled=true)
// Mostra a pergunta na hora e um balão "Pensando…" enquanto a IA responde.
const corpo=el.querySelector('.conversaCorpo');let lista=corpo.querySelector('.conversaMsgs');if(!lista){corpo.querySelector('.conversaSugestoes')?.remove();corpo.querySelector('.hint')?.remove();lista=document.createElement('div');lista.className='conversaMsgs';corpo.prepend(lista)}
lista.insertAdjacentHTML('beforeend',balaoConversa({papel:'aluno',texto})+balaoConversa({papel:'ia',pendente:true}))
lista.lastElementChild.scrollIntoView({block:'nearest',behavior:'smooth'})
try{const r=await buscar('/questoes/'+el.dataset.q+'/conversa/',{method:'POST',headers:{'X-CSRFToken':token(),'Content-Type':'application/json'},body:JSON.stringify({texto})});let j={};try{j=await r.json()}catch{}
if(r.redirected)throw Error('Sua sessão expirou. Entre de novo.')
if(j.mensagens)conversas[el.dataset.q]=j
if(!r.ok)throw Error(j.erro||'Não deu para enviar. Confira sua conexão.')
if(!sugestao)guardarTexto('conv'+el.dataset.q,'')
desenharConversa(el);const ultimas=el.querySelectorAll('.msg.ia');ultimas[ultimas.length-1]?.scrollIntoView({block:'start',behavior:'smooth'})}
catch(e){desenharConversa(el,e.message,sugestao?'':texto)}}
// Funções chamadas pelos botões e campos das telas (dist/eventos.js)
acoes({abrirConversa,perguntarConversa})
