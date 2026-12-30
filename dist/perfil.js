// Aba Perfil: foto, dados pessoais, preparação, resumo de estudo e segurança.
function iniciais(c){const n=[c?.nome,c?.sobrenome].filter(Boolean).join(' ')||c?.usuario||'?';return n.split(/\s+/).filter(Boolean).slice(0,2).map(x=>x[0].toUpperCase()).join('')}
function avatar(c,cls=''){return c?.foto?`<img class="avatar ${cls}" src="${esc(c.foto)}" alt="Foto de perfil">`:`<span class="avatar vazio ${cls}" aria-hidden="true">${esc(iniciais(c))}</span>`}
function dataBR(iso,hora=false){if(!iso)return '—';const d=new Date(iso);return hora?d.toLocaleString('pt-BR',{dateStyle:'short',timeStyle:'short'}):d.toLocaleDateString('pt-BR',{day:'2-digit',month:'long',year:'numeric'})}
function tempoEstudo(s){const h=Math.floor(s/3600),m=Math.round(s%3600/60);return h?`${h} h ${m} min`:`${m} min`}
function resumoEstudo(){const ts=db.desempenho?.tentativas||[],n=ts.reduce((a,t)=>a+t.n,0),ac=ts.reduce((a,t)=>a+t.acertos,0),seg=ts.reduce((a,t)=>a+t.segundos,0)
 const ls=db.lists||[],h=db.history||[],feitas=ls.filter(l=>h.some(x=>x.id===l.id)).length,m=db.metodo
 // Na área do aluno as listas saíram (27/12): o resumo mostra os nós dominados do Método.
 const sl=m?.selos,firmes=sl?(sl.fixado||0)+(sl.comprovado||0):null
 return [server?['Nós dominados',m?`${m.dominados} de ${m.total}`:'—']:['Listas concluídas',`${feitas} de ${ls.length}`],...(server&&m&&m.dominados?[['Comprovados ou fixados',`${firmes} de ${m.dominados}`]]:[]),['Questões respondidas',n],['Acertos',n?Math.round(100*ac/n)+'%':'—'],['Tempo de estudo',tempoEstudo(seg)]]}
function campo(nome,rotulo,valor,extra=''){return `<label class="campo"><span class="section">${rotulo}</span><input name="${nome}" value="${esc(valor||'')}" ${extra}></label>`}
// Dados pessoais digitados e não salvos (29/12) voltam ao trocar de aba; a senha nunca é guardada.
const camposConta=['nome','email','whatsapp','cidade']
const nomeCompleto=c=>c?[c.nome,c.sobrenome].filter(Boolean).join(' '):''
const valorConta=(c,k)=>k==='nome'?nomeCompleto(c):(c[k]||'')
function rascunhoConta(){try{return JSON.parse(lerTexto('conta')||'null')}catch{return null}}
function guardarConta(f){const c=db.conta||{},r={};if(!f?.elements)return;camposConta.forEach(k=>r[k]=f.elements[k]?.value??'')
 guardarTexto('conta',camposConta.some(k=>r[k]!==valorConta(c,k))?JSON.stringify(r):'')}
function telaPerfil(){
 const p=db.profile||{},c=db.conta,rc=c&&rascunhoConta(),dado=k=>rc&&typeof rc[k]==='string'?rc[k]:valorConta(c,k),emailNovo=!!rc&&dado('email').trim().toLowerCase()!==(c.email||'').toLowerCase(),nomeTodo=c?[c.nome,c.sobrenome].filter(Boolean).join(' '):''
 const topo=c?`<div class="box perfilTopo">${avatar(c,'grande')}<div class="perfilNome"><h2>${esc(nomeTodo||'Complete seu nome')}</h2><p>@${esc(c.usuario)} · aluno desde ${dataBR(c.desde)}</p>
 <div class="row wrap"><label class="botaoFoto flat"><input type="file" accept="image/jpeg,image/png,image/webp,image/heic,image/*" data-ao-change="enviarFoto(this)">${c.foto?'Trocar foto':'Adicionar foto'}</label>${c.foto?btn('Remover','removerFoto()','flat'):''}</div><small id="fotoMsg"></small></div></div>`:''
 const resumo=`<div class="kpisPerfil">${resumoEstudo().map(([k,v])=>`<div class="box"><small>${k}</small><b>${v}</b></div>`).join('')}</div>`
 const pessoais=c?`<form class="box" id="formConta" data-ao-submit="salvarConta(event)" data-ao-input="guardarConta(this)"><h3>Dados pessoais</h3>
 ${campo('nome','Nome',dado('nome'),'required maxlength="300" autocomplete="name"')}
 ${campo('email','E-mail',dado('email'),'type="email" maxlength="254" autocomplete="email" inputmode="email" data-ao-input="mostrarSenhaEmail(this)"')}<div id="senhaEmail"${emailNovo?'':' hidden'}>${campo('senha','Sua senha atual (para trocar o e-mail)','','type="password" autocomplete="current-password"')}<small class="hint">O e-mail novo recebe um link e só passa a valer depois que você confirmar.</small></div>
 <div class="duas">${campo('whatsapp','WhatsApp (com DDD)',dado('whatsapp'),'type="tel" maxlength="20" autocomplete="tel" inputmode="tel" placeholder="(85) 99999-9999"')}${campo('cidade','Cidade/UF',dado('cidade'),'maxlength="80" autocomplete="address-level2" placeholder="Fortaleza/CE"')}</div><small class="hint">WhatsApp e cidade são opcionais e servem só para suporte e avisos sobre a sua conta.</small>
 <label class="campo"><span class="section">Usuário de acesso</span><input value="${esc(c.usuario)}" disabled></label>
 <button class="cta full">Salvar dados</button><small id="contaMsg"></small></form>`:''
 const prep=server?`<div class="box"><div class="spread"><h3>Sua preparação</h3></div><dl class="ficha">
 <dt>Concurso</dt><dd>${esc(alvoDoAluno()||'—')}</dd><dt>Ritmo</dt><dd>${horasDoPerfil(p)?`${horasDoPerfil(p)} horas por semana (${horasDoPerfil(p)} ciclos de pomodoros)`:'Não informado'}</dd>
 <dt>Data da prova</dt><dd>${p.prova_data?diaBR(p.prova_data):'Não informada'}</dd>${db.metodo?`<dt>Ciclos feitos</dt><dd>${db.metodo.sessoes}</dd>`:''}</dl>
 ${db.previsao?(db.previsao.horas_semana?`<div class="hint">${linhasPrevisao(db.previsao).map(l=>`<p>${l}</p>`).join('')}</div>`:`<p class="hint">Informe as horas por semana para ver a previsão: em quantas semanas você fecha o conteúdo e, com a data da prova, quantos ciclos por semana precisa.</p>`):''}
 <p class="hint">O concurso se troca na tela Hoje, no cartão do seu alvo, sem perder o que você já estudou.</p>
 <div class="row wrap">${btn('Alterar ritmo e data da prova','editarPreparacao()','flat')}${btn('Trocar o concurso','go(6)','flat')}</div></div>`:`<div class="box"><div class="spread"><h3>Sua preparação</h3></div><dl class="ficha">
 <dt>Concurso</dt><dd>${esc(p.prova||'—')}</dd><dt>Cargo</dt><dd>${esc(p.cargo||'—')}</dd><dt>Primeiro assunto</dt><dd>${esc(p.tema||'—')}</dd>
 <dt>Como começou</dt><dd>${esc(p.entrada||'—')}</dd><dt>Ritmo</dt><dd>${p.dias||'—'} dias por semana · ${p.minutos||'—'} min por dia</dd>
 <dt>Pomodoros</dt><dd>${Math.floor((+p.minutos+5)/30)*p.dias||0} por semana</dd>${db.pedido_em?`<dt>Plano pedido em</dt><dd>${dataBR(db.pedido_em)}</dd>`:''}</dl>
 ${btn('Alterar preparação','editarPreparacao()','flat full')}</div>`
 const seg=c?`<details class="box" id="seguranca"><summary><b>Segurança</b> <small>· último acesso ${dataBR(c.ultimo_acesso,true)}</small></summary>
 <form id="formSenha" data-ao-submit="trocarSenha(event)">${campo('atual','Senha atual','','type="password" required autocomplete="current-password"')}${campo('nova','Nova senha','','type="password" required minlength="8" autocomplete="new-password"')}${campo('confirmar','Repita a nova senha','','type="password" required minlength="8" autocomplete="new-password"')}
 <button class="cta full">Trocar senha</button><small id="senhaMsg"></small></form>
 <h3 class="sairOutros">Outros aparelhos</h3><p class="hint">Você continua conectado por 90 dias em cada aparelho em que entrou, e o prazo se renova quando você usa o app. Perdeu o celular ou entrou num computador emprestado? Saia dos outros aparelhos: este continua conectado.</p>
 ${btn('Sair dos outros aparelhos','sairDosOutros(this)','flat full')}<small id="outrosMsg"></small></details>`:''
 const sair=server?`<form method="post" action="/sair/"><input type="hidden" name="csrfmiddlewaretoken" value="${token()}"><button class="flat full">Sair da conta</button></form>`:btn('Recomeçar prévia','resetDemo()','flat')
 const priv=c?`<div class="box"><h3>Seus dados</h3>
 <p class="small">Você aceitou os <a href="/termos/" target="_blank" rel="noopener">Termos de uso</a> e a <a href="/privacidade/" target="_blank" rel="noopener">Política de privacidade</a>${c.termos_aceitos_em?' em '+dataBR(c.termos_aceitos_em,true):''}.</p>
 <a class="flat full botaoLink" href="/perfil/exportar/" download>Baixar meus dados</a>
 <details class="excluirConta"><summary>Excluir minha conta</summary><p class="small">Apaga na hora seu cadastro, foto, preparação, respostas, desempenho e treinos. Não dá para desfazer.</p>
 <form id="formExcluir" data-ao-submit="excluirConta(event)">${campo('senha','Sua senha','','type="password" required autocomplete="current-password"')}${campo('confirmacao','Digite EXCLUIR para confirmar','','required autocomplete="off" autocapitalize="characters"')}
 <button class="perigo full">Excluir minha conta</button><small id="excluirMsg"></small></form></details></div>`:''
 // Perfil em 4 grupos curtos (auditoria de UX de 30/12, U14): Conta, Estudo, Aparência e Privacidade.
 const grupo=(t,html)=>html?`<section class="grupoPerfil" aria-label="${t}"><h2 class="tituloGrupo">${t}</h2>${html}</section>`:''
 return `<h1>Meu perfil</h1>${grupo('Conta',topo+pessoais+seg)}${grupo('Estudo',resumo+prep)}${grupo('Aparência',caixaTema())}${grupo('Privacidade',priv)}${sair}`
}
// Tema da tela (dist/tema.js, core/tema.py): fica no aparelho na hora e, para quem entrou, na conta.
const TEMAS_TELA=[['auto','Automático','Segue o celular','<path d="M12 3a9 9 0 1 0 0 18Z" fill="currentColor"/><circle cx="12" cy="12" r="8.2" fill="none" stroke="currentColor" stroke-width="1.8"/>'],['claro','Claro','Sempre claro','<circle cx="12" cy="12" r="4.2" fill="none" stroke="currentColor" stroke-width="1.8"/><path d="M12 2.5v2.6M12 18.9v2.6M2.5 12h2.6M18.9 12h2.6M5.3 5.3l1.8 1.8M16.9 16.9l1.8 1.8M5.3 18.7l1.8-1.8M16.9 7.1l1.8-1.8" stroke="currentColor" stroke-width="1.8" stroke-linecap="round"/>'],['escuro','Escuro','Sempre escuro','<path d="M20 14.6A8.3 8.3 0 0 1 9.4 4a8.3 8.3 0 1 0 10.6 10.6Z" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linejoin="round"/>']]
function temaAtual(){return typeof temaEscolhido==='function'?temaEscolhido():'auto'}
function caixaTema(){const t=temaAtual()
 return `<div class="box"><div class="temaOpcoes" role="group" aria-label="Tema da tela">${TEMAS_TELA.map(([v,nome,dica,svg])=>`<button type="button" aria-pressed="${v===t}" data-valor="${v}" data-ao-click="escolherTema('${v}')"><svg width="22" height="22" viewBox="0 0 24 24" aria-hidden="true">${svg}</svg><b>${nome}</b><small>${dica}</small></button>`).join('')}</div><small id="temaMsg"></small></div>`}
async function escolherTema(t){
 if(typeof aplicarTema==='function')aplicarTema(t)
 document.querySelectorAll('.temaOpcoes button').forEach(b=>b.setAttribute('aria-pressed',String(b.dataset.valor===t)))
 if(!server||!db.conta)return
 try{await chamarConta('/tema/escolha/',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({tema:t})});db.conta.tema=t;msg('temaMsg','')}
 catch(x){msg('temaMsg','Mudou neste aparelho. '+x.message,false)}}
function msg(id,texto,ok=true){const el=document.querySelector('#'+id);if(el){el.textContent=texto;el.className=ok?'ok':'erro'}}
async function chamarConta(url,opts){const r=await buscar(url,{...opts,headers:{'X-CSRFToken':token(),...(opts.headers||{})}});let j={};try{j=await r.json()}catch{}if(!r.ok||r.redirected)throw Error(j.erro||'Não deu para falar com o servidor. Confira sua conexão.');return j}
// Trocar o e-mail pede a senha atual e a confirmação pelo e-mail novo (achado N6 da auditoria de 28/12, noite).
function mostrarSenhaEmail(el){const box=document.querySelector('#senhaEmail');if(box)box.hidden=el.value.trim().toLowerCase()===(db.conta?.email||'').toLowerCase();guardarConta(el.form)}
async function salvarConta(e){e.preventDefault();const f=e.target,b=f.querySelector('button.cta');b.disabled=true
 try{const j=await chamarConta('/perfil/',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(Object.fromEntries(new FormData(f)))});const aviso=j.aviso;delete j.aviso;db.conta=j;guardarTexto('conta','');go(4);msg('contaMsg',aviso||'Dados salvos.')}catch(x){msg('contaMsg',x.message,false)}finally{b.disabled=false}}
async function enviarFoto(input){const arq=input.files[0];if(!arq)return
 if(arq.size>8*1024*1024)return msg('fotoMsg','A imagem passa de 8 MB. Escolha uma menor.',false)
 const fd=new FormData();fd.append('foto',arq);msg('fotoMsg','Enviando…')
 try{db.conta=await chamarConta('/perfil/foto/',{method:'POST',body:fd});go(4);msg('fotoMsg','Foto atualizada.')}catch(x){msg('fotoMsg',x.message,false)}}
async function removerFoto(){if(!confirm('Remover sua foto de perfil?'))return
 try{db.conta=await chamarConta('/perfil/foto/',{method:'DELETE'});go(4)}catch(x){msg('fotoMsg',x.message,false)}}
async function trocarSenha(e){e.preventDefault();const f=e.target,d=Object.fromEntries(new FormData(f)),b=f.querySelector('button.cta')
 if(d.nova!==d.confirmar)return msg('senhaMsg','As duas senhas novas não batem.',false)
 b.disabled=true;try{await chamarConta('/perfil/senha/',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(d)});f.reset();msg('senhaMsg','Senha trocada.')}catch(x){msg('senhaMsg',x.message,false)}finally{b.disabled=false}}
// Sair dos outros aparelhos (auditoria de UX de 30/12, U6): o login agora dura 90 dias e se renova com o uso.
async function sairDosOutros(b){b.disabled=true
 try{const j=await chamarConta('/perfil/sair-dos-outros/',{method:'POST'});msg('outrosMsg',j.saiu?`Pronto: ${j.saiu} ${j.saiu===1?'aparelho saiu':'aparelhos saíram'} da sua conta.`:'Pronto: nenhum outro aparelho estava conectado.')}
 catch(x){msg('outrosMsg',x.message,false)}finally{b.disabled=false}}
function editarPreparacao(){if(!server&&!confirm('Ao salvar, seu plano é refeito com as novas escolhas. Seu histórico continua. Quer alterar?'))return;draft={...draft,...(db.profile||{})};setup()}
async function excluirConta(e){e.preventDefault();const f=e.target,d=Object.fromEntries(new FormData(f)),b=f.querySelector('button')
 if(!confirm('Excluir sua conta e todos os seus dados agora? Não dá para desfazer.'))return
 b.disabled=true;try{await chamarConta('/perfil/excluir/',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(d)});limparAparelho(true);location.href='/entrar/'}catch(x){msg('excluirMsg',x.message,false);b.disabled=false}}
function aceiteTermos(){
 app.innerHTML=`<header>${logo}</header><main class="aceite"><div class="box"><div class="cap">Antes de continuar</div><h1>Termos e privacidade</h1>
 <p>Para usar o Vortte, aceite os <a href="/termos/" target="_blank" rel="noopener">Termos de uso ↗</a> e a <a href="/privacidade/" target="_blank" rel="noopener">Política de privacidade ↗</a>. Eles dizem o que o Vortte guarda sobre você e como pedir cópia ou exclusão dos seus dados.</p>
 <form id="formAceite"><fieldset class="idadeAceite"><legend>Sua idade</legend>
 <label class="checkAceite"><input type="radio" name="idade" value="maior" required><span>Tenho 18 anos ou mais.</span></label>
 <label class="checkAceite"><input type="radio" name="idade" value="responsavel"><span>Tenho de 12 a 17 anos e meu responsável legal autorizou e acompanha meu uso.</span></label>
 <label class="checkAceite"><input type="radio" name="idade" value="menor_12"><span>Tenho menos de 12 anos.</span></label>
 <p id="aviso12" class="hint alerta" role="alert" hidden>O Vortte não pode ser usado por menores de 12 anos.</p>
 <div id="dadosResp" hidden><label>Nome do responsável<input name="responsavel_nome" maxlength="150" autocomplete="off"></label><label>E-mail do responsável<input name="responsavel_email" type="email" maxlength="254" autocomplete="off"></label><small>O responsável pode pedir cópia ou exclusão dos seus dados pelo e-mail da Política de privacidade.</small></div></fieldset>
 <label class="checkAceite"><input type="checkbox" name="ok" required><span>Li e aceito os Termos de uso e a Política de privacidade.</span></label>
 <button class="cta full">Aceitar e continuar</button><small id="aceiteMsg"></small></form>
 <form method="post" action="/sair/"><input type="hidden" name="csrfmiddlewaretoken" value="${token()}"><button class="flat full">Agora não, sair</button></form></div></main>`
 const f=document.querySelector('#formAceite'),resp=f.querySelector('#dadosResp'),campo=n=>f.querySelector(`[name=${n}]`)
 const idade=()=>f.querySelector('input[name=idade]:checked')?.value||''
 f.onchange=()=>{const menor=idade()==='responsavel',crianca=idade()==='menor_12';resp.hidden=!menor;resp.querySelectorAll('input').forEach(i=>i.required=menor)
  f.querySelector('#aviso12').hidden=!crianca;f.querySelector('.cta').disabled=crianca}
 f.onsubmit=async e=>{e.preventDefault();const b=f.querySelector('.cta');b.disabled=true
  const d={idade:idade(),responsavel_nome:campo('responsavel_nome').value,responsavel_email:campo('responsavel_email').value}
  try{await chamarConta('/perfil/aceite/',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(d)});location.reload()}catch(x){msg('aceiteMsg',x.message,false);b.disabled=false}}
}
// Funções chamadas pelos botões e campos das telas (dist/eventos.js)
acoes({sairDosOutros,guardarConta,editarPreparacao,enviarFoto,escolherTema,excluirConta,mostrarSenhaEmail,removerFoto,salvarConta,trocarSenha})
