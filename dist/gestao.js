// Texto que o aluno digitou não vira fórmula nas telas da equipe (achado Q65 da auditoria de 30/12; formulas.js ignora .semFormula).
const escA=v=>'<span class="semFormula">'+esc(v)+'</span>'
// Admin do app: Início, Reportes, Lotes, Alunos e Mapa de nós (dist/mapa.js). As rotinas do /painel/ do Django, no visual da Vortte.
const abasAdmin=[['Início','#admin'],['Reportes','#admin/reportes'],['Lotes','#admin/lotes'],['Alunos','#admin/alunos'],['Editais','#admin/editais'],['Teoria','#admin/teoria'],['Questões','#admin/questoes'],['Mapa de nós','#admin/mapa']]
// Menu do admin em 4 grupos (auditoria de UX de 30/12, A2): as 8 abas continuam, agrupadas por assunto.
const gruposAdmin=[['Hoje',['Início','Reportes']],['Conteúdo',['Questões','Mapa de nós','Teoria']],['Alunos',['Alunos','Editais']],['Sistema',['Lotes']]]
let gResumo=null,gFiltro={},gVigia=null
function adminShell(aba,html){
 clearTimeout(gVigia)
 const abas=(server?abasAdmin:abasAdmin.filter(([nome])=>nome==='Questões')).filter(([nome])=>nome!=='Alunos'||gResumo?.permissoes?.ver_alunos!==false)
 const badge=n=>n?`<i class="gBadge">${n>99?'99+':n}</i>`:''
 document.body.classList.remove('menuAberto')
 const link=([nome,href])=>`<a href="${href}" class="${aba===nome?'active':''}"${aba===nome?' aria-current="page"':''} data-ao-click="fecharMenu()">${icone(nome)}<span class="gRot">${nome}${nome==='Reportes'?badge(gResumo?.reportes):nome==='Editais'?badge(gResumo?.editais?.conferir):''}</span></a>`
 const itens=abas.length<2?abas.map(link).join(''):gruposAdmin.map(([g,nomes])=>{const ls=abas.filter(([nome])=>nomes.includes(nome));return ls.length?`<div class="gGrupoMenu" role="group" aria-label="${g}"><small class="gGrupoNome">${g}</small>${ls.map(link).join('')}</div>`:''}).join('')+abas.filter(([nome])=>!gruposAdmin.some(([,ns])=>ns.includes(nome))).map(link).join('')
 app.innerHTML=`<header class="gHeader"><div class="marca">${botaoMenu('menuAdmin')}<a class="logo logoLink" href="#admin" aria-label="Vortte Concursos: ir para o Início do admin">${logoMarca}</a></div><a class="adminLink comSeta" href="#aluno"><span class="seta" aria-hidden="true">←</span><span class="btnTxt">Aluno</span></a></header><div class="comMenu"><nav id="menuAdmin" class="menuLateral" aria-label="Administração"><div class="menuTopo"><b>Administração</b><button type="button" class="fechaMenu" data-ao-click="fecharMenu()" aria-label="Fechar menu">✕</button></div>${itens}</nav><div class="fundoMenu" data-ao-click="fecharMenu()"></div><main class="gMain">${html}</main></div><div id="gAviso" role="status" aria-live="polite"></div>`
 window.scrollTo(0,0)
}
async function gApi(url,data){
 const r=await buscar(url,{method:data===undefined?'GET':'POST',headers:{'X-CSRFToken':token(),'Content-Type':'application/json'},body:data===undefined?undefined:JSON.stringify(data)})
 let j={};try{j=await r.json()}catch{}
 if(r.redirected){location.href='/entrar/?next=/%23admin';throw Error('Entre novamente.')}
 if(!r.ok)throw Error(j.erro||(r.status===403?'Seu usuário não tem permissão para isso.':'Não deu para falar com o servidor. Confira sua conexão.'))
 return j
}
function gAviso(msg,tipo='ok'){
 const el=document.querySelector('#gAviso');if(!el)return aviso(msg)
 el.innerHTML=`<div class="gToast ${tipo}">${esc(msg)}</div>`
 clearTimeout(el._t);el._t=setTimeout(()=>el.innerHTML='',5000)
}
// Confirmação dentro da tela (auditoria de UX de 30/12, A3): a pergunta aparece logo abaixo do botão tocado, com
// Confirmar e Cancelar, no lugar da janela nativa do navegador. Devolve true só se tocar em Confirmar.
function gConfirmar(ancora,pergunta,rotulo='Confirmar'){
 document.querySelectorAll('.gConfirma').forEach(x=>x._fim?.(false))
 return new Promise(ok=>{const caixa=document.createElement('div');caixa.className='gConfirma';caixa.setAttribute('role','alertdialog');caixa.setAttribute('aria-label','Confirmar')
  caixa.innerHTML=`<p>${esc(pergunta)}</p><div class="gBotoes"><button type="button" class="cta">${esc(rotulo)}</button><button type="button" class="flat">Cancelar</button></div>`
  const lugar=ancora?.closest('.gBotoes,form')||ancora;if(!lugar){ok(false);return}
  lugar.insertAdjacentElement('afterend',caixa)
  const fim=v=>{caixa.remove();ancora?.focus?.();ok(v)};caixa._fim=fim
  const[sim,nao]=caixa.querySelectorAll('button');sim.addEventListener('click',()=>fim(true));nao.addEventListener('click',()=>fim(false))
  caixa.addEventListener('keydown',e=>{if(e.key==='Escape')fim(false)});sim.focus()})}
async function gAcao(botao,fn,ok){
 if(botao)botao.disabled=true
 try{const j=await fn();if(ok)gAviso(typeof ok==='function'?ok(j):ok);return j}
 catch(e){gAviso(e.message,'erro')}
 finally{if(botao&&botao.isConnected)botao.disabled=false}
}
const gData=s=>s?new Date(s).toLocaleDateString('pt-BR',{day:'2-digit',month:'short',year:'numeric'}).replace('.',''):'—'
const gHora=s=>s?new Date(s).toLocaleString('pt-BR',{day:'2-digit',month:'short',hour:'2-digit',minute:'2-digit'}).replace('.',''):'—'
const gDolar=n=>'US$ '+Number(n||0).toLocaleString('pt-BR',{minimumFractionDigits:2,maximumFractionDigits:2})
const gTitulo=(cap,titulo,extra='')=>`<div class="gTopo"><div><div class="cap">${cap}</div><h1>${titulo}</h1></div>${extra}</div>`
const gSeg=(itens,atual,fn)=>`<div class="gSeg" role="tablist">${itens.map(([v,nome,n])=>`<button type="button" role="tab" aria-selected="${v===atual}" class="${v===atual?'on':''}" data-ao-click="${fn}('${v}')">${esc(nome)}${n==null?'':` <small>${n}</small>`}</button>`).join('')}</div>`
const gVazio=(titulo,texto)=>`<div class="gVazio"><b>${titulo}</b><p>${texto}</p></div>`
const gCarregando=()=>'<div class="gVazio"><span class="pulso"></span>Carregando…</div>'

// Início ------------------------------------------------------------------------------
function gGasto(g){
 const pct=g.teto?Math.min(100,g.custo*100/g.teto):0
 const tom=pct>=100?'cheio':pct>=80?'alerta':''
 return `<section class="box gCard" id="gGasto"><div class="spread"><h2>Gasto com a IA hoje</h2><span class="gChip ${tom}">${g.teto?Math.round(pct)+'%':'sem teto'}</span></div>
 <p class="gValor"><b>${gDolar(g.custo)}</b>${g.teto?` <span>de ${gDolar(g.teto)}</span>`:''}</p>
 ${g.teto?`<div class="trilho" aria-hidden="true"><i class="${tom?'gQuente':'ok'}" style="width:${pct}%"></i></div>`:''}
 <small>${g.chamadas} ${g.chamadas===1?'chamada':'chamadas'} hoje.${g.estimadas?` ${g.estimadas} ${g.estimadas===1?'caiu':'caíram'} antes da resposta e ${g.estimadas===1?'entrou':'entraram'} com custo estimado (${gDolar4(g.custo_estimado)}).`:''} ${g.teto?'Ao chegar no teto, novos treinos, etapas e conversas param até a meia-noite.':'O teto diário está desligado.'}</small>
 ${gSaldo(g.saldo,g.teto)}
 ${g.conversas?`<p class="gConversas">Conversas com a IA na resolução: <b>US$ ${Number(g.conversas.custo||0).toLocaleString('pt-BR',{minimumFractionDigits:2,maximumFractionDigits:4})}</b> em ${g.conversas.respostas} ${g.conversas.respostas===1?'resposta':'respostas'} hoje (já somado acima).</p>`:''}</section>`
}
// O que a chave do app enxerga no OpenRouter (core/saldo.py). O servidor guarda a leitura por 10 min.
// O saldo da conta fica no site do OpenRouter: a chave de gerenciamento saiu do servidor (achado M6).
function gSaldo(s,teto){
 if(!s||s.tipo==='desligado')return ''
 const site=' O saldo da conta fica no <a href="https://openrouter.ai/settings/credits" target="_blank" rel="noopener">site do OpenRouter</a>.'
 if(s.tipo==='erro'||s.erro)return `<p class="gSaldo erro">OpenRouter: ${esc(s.erro||'')}${site}</p>`
 const lido=s.consultado?` Lido em ${gHora(s.consultado)}.`:''
 let chave=''
 if(s.limite!=null){
  const baixo=s.restante!=null&&s.restante<(teto||1)
  chave=`Limite da chave do app: <b>${gDolar(s.restante)}</b> de ${gDolar(s.limite)}${s.reinicia?' ('+({daily:'renova todo dia',weekly:'renova toda semana',monthly:'renova todo mês'}[s.reinicia]||esc(s.reinicia))+')':''}.${baixo?(teto?' Não cobre um dia inteiro no teto de gasto.':' Está acabando.'):''}`
  return `<p class="gSaldo ${baixo?'alerta':''}">${chave}${lido}${site}</p>`
 }
 if(s.usado_chave!=null)chave=`A chave do app já usou ${gDolar(s.usado_chave)} no total.`
 return `<p class="gSaldo">${chave}${lido}${site}</p>`
}
// Aba escondida não consulta (volta a consultar quando aparece) e, depois de um erro, espera 2 minutos (achado Q76).
function gVigiar(t,ms){clearTimeout(gVigia);if(t?.rodando)gVigia=setTimeout(gAoVivo,ms||15000)}
document.addEventListener('visibilitychange',()=>{if(!document.hidden&&(location.hash||'#admin')==='#admin'&&typeof gVigia!=='undefined')gVigiar({rodando:true},500)})
// No Início, a cada 15 s, troca só o card do gasto com a IA:
// a tela não pisca em "carregando" e a rolagem fica onde está.
async function gAoVivo(){
 const h=location.hash||'#admin'
 if(h!=='#admin')return
 if(document.hidden)return  // a visibilitychange chama de novo quando a aba aparecer
 let r
 try{r=gResumo=await gApi('/gestao/resumo/')}catch(e){return gVigiar({rodando:true},120000)}
 if((location.hash||'#admin')!=='#admin')return
 const trocar=(sel,html)=>{
  const el=document.querySelector(sel);if(!el)return
  const aberto=!!el.querySelector('details[open]')
  el.outerHTML=html
  if(aberto)document.querySelector(sel+' details')?.setAttribute('open','')
 }
 trocar('#gGasto',gGasto(r.gasto))
 if(r.custo_ia&&(r.custo_ia.ultimo?.situacao==='rodando'||document.querySelector('#gCustoIA[data-rodando]')))trocar('#gCustoIA',gCustoIA(r.custo_ia))
 gVigiar({rodando:true})
}
async function gInicio(){
 adminShell('Início',gTitulo('Administração','Visão geral')+gCarregando())
 const r=gResumo=await gApi('/gestao/resumo/')
 if(location.hash!=='#admin')return
 const kpi=(n,titulo,texto,href,tom='')=>`<a class="kpi gKpi ${tom}" href="${href}"><small>${titulo}</small><strong>${n}</strong><span>${texto}</span></a>`
 adminShell('Início',`${gTitulo('Administração','Visão geral')}
 ${gEsperando(r)}
 <div class="kpis gKpis">${kpi(r.reportes,'Reportes de erro',r.reportes?'esperando revisão':'nada para revisar','#admin/reportes',r.reportes?'alerta':'')}${kpi(r.rascunhos,'Lotes em rascunho',r.rascunhos?'esperando aprovação':'nenhum rascunho','#admin/lotes',r.rascunhos?'alerta':'')}${kpi(r.alunos,'Alunos ativos',r.novos?`${r.novos} novo${r.novos>1?'s':''} nos últimos 7 dias`:'nenhum novo nos últimos 7 dias','#admin/alunos')}${kpi(r.treinos,'Treinos livres','pedidos nos últimos 7 dias','#admin/alunos')}</div>
 ${gGasto(r.gasto)}
 ${gAvisoEditais(r.editais)}
 ${gCadastro(r.cadastro,r.permissoes.cadastro)}
 ${gTeste(r.teste)}
 ${gCustoIA(r.custo_ia)}
 <section class="box gCard"><div class="spread"><h2>Treinos com erro</h2><small>últimos 7 dias</small></div>
 ${r.treinos_erro.length?`<ul class="gLista">${r.treinos_erro.map(t=>`<li>${t.aluno_id?`<a href="#admin/alunos/${t.aluno_id}">`:'<div>'}<span><b>${escA(t.titulo)}</b><small>${t.aluno?escA(t.aluno)+' · ':''}${gHora(t.criado)}</small><small class="gErroTxt">${esc(t.erro)||'Sem detalhe do erro'}</small></span>${t.aluno_id?'<i class="gSeta" aria-hidden="true"></i></a>':'</div>'}</li>`).join('')}</ul>`:'<p>Nenhum treino falhou nesta semana.</p>'}</section>
 <p class="gRodape"><a href="/painel/">Abrir o painel técnico do Django</a></p>`)
 gVigiar({rodando:true})  // o Início atualiza sozinho o gasto
}

// "Esperando você" (auditoria de UX de 30/12, A1): o Início abre com o que precisa da equipe, cada item com a
// contagem e um toque, para não precisar passar pelas abas.
function gEsperando(r){const n=(x,um,varios)=>`${x} ${x===1?um:varios}`,tem=r.permissoes||{}
 const itens=[[r.reportes,n(r.reportes,'reporte de erro para revisar','reportes de erro para revisar'),'#admin/reportes'],
  [r.editais?.conferir,n(r.editais?.conferir,'edital para conferir','editais para conferir'),'#admin/editais'],
  [r.teorias?.conferir,n(r.teorias?.conferir,'teoria para conferir','teorias para conferir'),'#admin/teoria'],
  [r.teorias?.erro,n(r.teorias?.erro,'teoria com erro da IA','teorias com erro da IA'),'#admin/teoria'],
  [tem.lotes!==false&&r.rascunhos,n(r.rascunhos,'lote em rascunho para aprovar','lotes em rascunho para aprovar'),'#admin/lotes'],
  [r.treinos_erro?.length,n(r.treinos_erro?.length,'treino livre falhou nesta semana','treinos livres falharam nesta semana'),'']].filter(([x])=>x)
 return`<section class="box gCard gEsperando"><h2>Esperando você</h2>${itens.length?`<ul class="gLista">${itens.map(([,t,h])=>`<li>${h?`<a href="${h}"><span><b>${esc(t)}</b></span><i class="gSeta" aria-hidden="true"></i></a>`:`<div><span><b>${esc(t)}</b><small>A lista está mais abaixo, em Treinos com erro.</small></span></div>`}</li>`).join('')}</ul>`:'<p>Nada esperando você agora.</p>'}</section>`}

// Link de cadastro: a pessoa cria a própria conta em /cadastro/<token>/ (core/cadastro.py).
function gCadastro(c,pode){
 if(!c)return ''
 const n=(x,um,varios)=>`${x} ${x===1?um:varios}`
 const contagem=c.existe?`<p class="gNota">${n(c.neste,'cadastro','cadastros')} por ${c.ligado?'este link':'o último link'}${c.total!==c.neste?`, ${n(c.total,'cadastro','cadastros')} pelos links no total`:''}.</p>`:''
 let corpo,botoes=''
 if(c.ligado){
  corpo=`<p>Quem abrir este link cria a própria conta e já pode pedir treinos livres, que usam a IA e contam no teto do dia.</p>
 <label class="gCampo"><span>Link</span><input id="gLinkCadastro" readonly value="${esc(c.url)}" data-ao-focus="selecionarTexto(this)"></label>`
  botoes=btn('Copiar link','gCopiarCadastro(this)','cta')+(pode?btn('Trocar o link','gCadastroAcao(this,\'trocar\')','flat')+btn('Desligar','gCadastroAcao(this,\'desligar\')','gPerigo'):'')
 }else{
  corpo=`<p>Cadastro fechado: ninguém cria conta sozinho. Só a equipe cria, em Alunos.</p>`
  if(pode)botoes=btn(c.existe?'Ligar o mesmo link':'Criar e ligar o link','gCadastroAcao(this,\'ligar\')','cta')+(c.existe?btn('Ligar com link novo','gCadastroAcao(this,\'trocar\')','flat'):'')
 }
 return `<section class="box gCard" id="gCadastro"><div class="spread"><h2>Link de cadastro</h2>${c.ligado?'<span class="gChip ok">Ligado</span>':'<span class="gChip">Desligado</span>'}</div>
 ${corpo}${contagem}${botoes?`<div class="gBotoes">${botoes}</div>`:''}${pode?'':'<small>Seu usuário não pode mudar o link.</small>'}</section>`
}
async function gCadastroAcao(b,acao){
 const pergunta={trocar:'Criar um link novo? O link atual para de funcionar na hora.',desligar:'Desligar o link? Quem abrir o link vê que o cadastro está fechado.'}[acao]
 if(pergunta&&!await gConfirmar(b,pergunta))return
 const ok={ligar:'Link ligado.',desligar:'Link desligado.',trocar:'Link novo ligado. O antigo parou de funcionar.'}[acao]
 const j=await gAcao(b,()=>gApi('/gestao/cadastro/',{acao}),ok)
 if(j){if(gResumo)gResumo.cadastro=j.cadastro;const el=document.querySelector('#gCadastro');if(el)el.outerHTML=gCadastro(j.cadastro,gResumo?.permissoes?.cadastro!==false)}
}
async function gCopiarCadastro(b){
 const el=document.querySelector('#gLinkCadastro');if(!el)return
 try{await navigator.clipboard.writeText(el.value);gAviso('Link copiado.')}
 catch{el.select();gAviso('Não deu para copiar sozinho. O link está selecionado: copie pelo menu do celular.','erro')}
}

// Aluno de teste: entra num aluno separado, com o Banco de Dúvidas já cheio. Fica fora dos números do admin.
function gTeste(t){
 const estado=t?.existe?`<p class="gNota">Agora: ${t.abertas} ${t.abertas===1?'questão':'questões'} em dúvida e ${t.recuperadas} ${t.recuperadas===1?'recuperada':'recuperadas'}. Dados criados em ${gHora(t.criado)}.</p>`:'<p class="gNota">Os dados são criados quando você entrar pela primeira vez.</p>'
 return `<section class="box gCard" id="gTeste"><div class="spread"><h2>Aluno de teste</h2>${t?.existe?'<span class="gChip ok">Pronto</span>':'<span class="gChip">Ainda não criado</span>'}</div>
 <p>Um aluno separado, que já vem com questões no Banco de Dúvidas em vários degraus da escada, recuperadas, uma reincidente e o histórico de entradas e saídas. Ele não entra nos números do admin.</p>
 ${estado}
 <div class="gBotoes">${btn('Entrar como aluno teste','gEntrarTeste(this)','cta')}${t?.existe?btn('Zerar e recriar os dados','gZerarTeste(this)','flat'):''}</div>
 <small>Para voltar, toque em "Voltar para minha conta" no topo da tela do aluno.</small></section>`
}
async function gEntrarTeste(b){
 const j=await gAcao(b,()=>gApi('/gestao/aluno-teste/',{acao:'entrar'}))
 if(j?.url)location.href=j.url
}
async function gZerarTeste(b){
 if(!await gConfirmar(b,'Apagar tudo que o aluno teste fez e criar os dados de novo?'))return
 const j=await gAcao(b,()=>gApi('/gestao/aluno-teste/',{acao:'zerar'}),'Dados do aluno teste recriados.')
 if(j){const el=document.querySelector('#gTeste');if(el)el.outerHTML=gTeste(j.teste)}
}

// Reportes ----------------------------------------------------------------------------
function gReporteCard(x){
 const q=x.questao,pend=x.situacao==='pendente'
 const tom={pendente:'alerta',confirmado:'erro',descartado:'ok'}[x.situacao]
 return `<article class="box gCard gReporte" id="rep${x.id}">
 <div class="gLinha">${pend&&gResumo?.permissoes?.reportes!==false?`<label class="gMarca"><input type="checkbox" class="gMarcaRep" value="${x.id}" data-ao-change="gContarMarcados()" aria-label="Marcar o reporte da questão ${q.id}"></label>`:''}<div><small>Q${q.id} · ${gHora(x.criado)}${x.aluno?' · '+escA(x.aluno):''}</small><h2>${esc(q.conteudo)}</h2></div><span class="gChip ${tom}">${esc({pendente:'Pendente',confirmado:'Erro confirmado',descartado:'Sem erro'}[x.situacao])}</span></div>
 ${x.comentario?`<blockquote class="gFala"><small>O aluno escreveu</small>${escA(x.comentario)}</blockquote>`:'<p class="gNota">O aluno não deixou comentário.</p>'}
 ${q.reportes>1?`<p class="gNota">Esta questão tem ${q.reportes} reportes. A decisão vale para todos.</p>`:''}
 <p class="copy gEnunciado">${esc(q.enunciado)}</p>
 <ol class="gAlts">${q.opcoes.map((o,i)=>`<li class="${i===q.correta?'certa':''}"><b>${'ABCDE'[i]}</b><span>${esc(o)}</span>${i===q.correta?'<em>Gabarito</em>':''}</li>`).join('')}</ol>
 <details class="gDet"><summary>Ver resolução</summary>${rico(q.resolucao)}</details>
 ${!pend&&x.revisado_em?`<p class="gNota">Decidido em ${gHora(x.revisado_em)}${x.revisado_por?' por '+esc(x.revisado_por):''}.</p>`:''}
 <div class="gBotoes">${pend&&gResumo?.permissoes?.reportes!==false?btn('Sem erro, devolver','gDecidir(this,'+x.id+',\'descartado\')','cta')+btn('Erro confirmado','gDecidir(this,'+x.id+',\'confirmado\')','flat'):''}${x.situacao==='confirmado'?btn('Devolver aos alunos','gDecidir(this,'+x.id+',\'descartado\')','flat'):''}<a class="gLink" href="#admin/${q.id}">Abrir ficha</a></div></article>`
}
// Reportes em lote (auditoria de UX de 30/12, A3): marcar vários pendentes e decidir de uma vez.
function gMarcados(){return[...document.querySelectorAll('.gMarcaRep:checked')].map(x=>+x.value)}
function gContarMarcados(){const n=gMarcados().length,barra=document.querySelector('#gLoteRep');if(!barra)return
 barra.querySelectorAll('[data-decisao]').forEach(b=>{b.disabled=!n;b.querySelector('.gN').textContent=n?` (${n})`:''})}
function gMarcarTodos(c){document.querySelectorAll('.gMarcaRep').forEach(x=>x.checked=c.checked);gContarMarcados()}
async function gDecidirMarcados(b,decisao){const ids=gMarcados();if(!ids.length)return
 const pergunta=decisao==='descartado'?`Devolver as ${ids.length} questões marcadas aos alunos?`:`Tirar de vez as ${ids.length} questões marcadas?`
 if(!await gConfirmar(b,pergunta))return
 const j=await gAcao(b,async()=>{let feitos=0;for(const id of ids){await gApi('/gestao/reportes/'+id+'/',{decisao});feitos++}return{feitos}},j=>`${j.feitos} ${j.feitos===1?'reporte decidido':'reportes decididos'}.`)
 gReportes()}
async function gDecidir(b,id,decisao){
 const msg=decisao==='descartado'?'A questão volta para todos os alunos.':'A questão fica fora de vez.'
 const j=await gAcao(b,()=>gApi('/gestao/reportes/'+id+'/',{decisao}),msg)
 if(j)gReportes()
}
function gFiltroReportes(v){gFiltro.reportes=v;gReportes()}
async function gReportes(){
 const sit=gFiltro.reportes||'pendente'
 adminShell('Reportes',gTitulo('Revisão','Reportes de erro')+gCarregando())
 const [r]=await Promise.all([gApi('/gestao/reportes/?situacao='+sit),gResumo?null:gApi('/gestao/resumo/').then(x=>gResumo=x)])
 if(location.hash!=='#admin/reportes')return
 gResumo.reportes=r.contas.pendente
 const c=r.contas
 adminShell('Reportes',`${gTitulo('Revisão','Reportes de erro')}
 <p class="gIntro">A questão reportada some na hora para quem reportou e, para todos, quando 2 alunos reportam ou alguém da equipe reporta, até você decidir. Gasto com a IA hoje: <b>${gDolar(r.gasto.custo)}</b>${r.gasto.teto?' de '+gDolar(r.gasto.teto):''}.</p>
 ${gSeg([['pendente','Pendentes',c.pendente],['confirmado','Confirmados',c.confirmado],['descartado','Sem erro',c.descartado],['todos','Todos',null]],sit,'gFiltroReportes')}
 ${sit==='pendente'&&r.itens.length>1&&gResumo?.permissoes?.reportes!==false?`<div class="box gCard gLoteRep" id="gLoteRep"><label class="gMarca"><input type="checkbox" data-ao-change="gMarcarTodos(this)"> Marcar todos</label><div class="gBotoes"><button type="button" class="cta" data-decisao="descartado" data-ao-click="gDecidirMarcados(this,'descartado')" disabled>Sem erro, devolver<span class="gN"></span></button><button type="button" class="flat" data-decisao="confirmado" data-ao-click="gDecidirMarcados(this,'confirmado')" disabled>Erro confirmado<span class="gN"></span></button></div></div>`:''}
 ${r.itens.length?r.itens.map(gReporteCard).join('')+(r.total>r.itens.length?`<p class="gNota">Mostrando os ${r.itens.length} mais recentes de ${r.total}.</p>`:''):gVazio(sit==='pendente'?'Nada para revisar':'Nenhum reporte aqui',sit==='pendente'?'Quando um aluno reportar uma questão, ela aparece aqui.':'Troque o filtro para ver outros reportes.')}`)
}

// Lotes -------------------------------------------------------------------------------
function gFiltroLotes(v){gFiltro.lotes=v;gLotes()}
async function gLotes(){
 const sit=gFiltro.lotes||'rascunho'
 adminShell('Lotes',gTitulo('Conteúdo','Lotes')+gCarregando())
 const [r]=await Promise.all([gApi('/gestao/lotes/?situacao='+sit),gResumo?null:gApi('/gestao/resumo/').then(x=>gResumo=x)])
 if(location.hash!=='#admin/lotes')return
 adminShell('Lotes',`${gTitulo('Conteúdo','Lotes')}
 ${gSeg([['rascunho','Rascunhos',r.contas.rascunho],['publicado','Publicados',r.contas.publicado],['todos','Todos',null]],sit,'gFiltroLotes')}
 ${r.itens.length?`<ul class="gLista box gCard">${r.itens.map(l=>`<li><a href="#admin/lotes/${l.id}"><span><b>${escA(l.aluno?l.aluno+' · '+l.trilha:l.trilha+(l.etapa?' · etapa '+l.etapa:''))}</b><small>${l.n_listas} ${l.n_listas===1?'lista':'listas'} · ${l.n_questoes} ${l.n_questoes===1?'questão':'questões'} · ${gData(l.criado)}</small><small>${esc(l.modelo)}</small></span><span class="gChip ${l.aprovado?'ok':'alerta'}">${l.aprovado?'Publicado':'Rascunho'}</span><i class="gSeta" aria-hidden="true"></i></a></li>`).join('')}</ul>${r.total>r.itens.length?`<p class="gNota">Mostrando os ${r.itens.length} mais recentes de ${r.total}.</p>`:''}`:gVazio(sit==='rascunho'?'Nenhum rascunho':'Nenhum lote aqui',sit==='rascunho'?'Lotes gerados que precisam de aprovação aparecem aqui.':'Troque o filtro para ver outros lotes.')}`)
}
async function gLote(id){
 adminShell('Lotes',gCarregando())
 const {lote:l}=await gApi('/gestao/lotes/'+id+'/')
 if(location.hash!=='#admin/lotes/'+id)return
 const questao=(q,i)=>`<li class="gQuestao"><small>Q${i+1} · ${esc(q.conteudo)}</small><p class="copy">${esc(q.enunciado)}</p>${q.figura&&typeof figuraQuestao==='function'?figuraQuestao(q):''}<ol class="gAlts">${(q.opcoes||[]).map((o,k)=>`<li class="${k===q.correta?'certa':''}"><b>${'ABCDE'[k]}</b><span>${esc(o)}</span>${k===q.correta?'<em>Gabarito</em>':''}</li>`).join('')}</ol><details class="gDet"><summary>Resolução</summary>${rico(q.resolucao)}</details></li>`
 adminShell('Lotes',`<a class="gVoltar" href="#admin/lotes">Lotes</a>
 ${gTitulo(l.aprovado?'Publicado':'Rascunho',escA(l.aluno?l.aluno+' · '+l.trilha:l.trilha+(l.etapa?' · etapa '+l.etapa:'')))}
 <div class="gFatos"><span><small>Criado</small>${gHora(l.criado)}</span><span><small>Listas</small>${l.n_listas}</span><span><small>Questões</small>${l.n_questoes}</span><span><small>Modelo</small>${esc(l.modelo)}</span></div>
 ${l.aprovado?'<p class="gNota">Lote publicado. Ele já está com os alunos e não muda mais.</p>':`<section class="box gCard gDecisao"><h2>Revise antes de publicar</h2><p>Ao aprovar, as listas vão para os alunos e o lote não pode mais ser alterado.</p><div class="gBotoes">${btn('Aprovar e publicar','gLoteAcao(this,'+l.id+',\'aprovar\')','cta')}${btn('Descartar rascunho','gLoteAcao(this,'+l.id+',\'descartar\')','gPerigo')}</div></section>`}
 ${l.plano?`<section class="box gCard"><h2>Plano</h2><p class="copy">${esc(l.plano)}</p></section>`:''}
 ${l.listas.map((x,i)=>`<details class="box gCard gListaLote"${i?'':' open'}><summary><span><small>Lista ${i+1} · ${x.questoes.length} ${x.questoes.length===1?'questão':'questões'}</small><b>${esc(x.titulo)}</b></span></summary><div class="gTeoria"><small class="cap">Teoria</small>${rico(x.teoria)}</div><ol class="gQuestoes">${x.questoes.map(questao).join('')}</ol></details>`).join('')}`)
}
async function gLoteAcao(b,id,acao){
 if(acao==='aprovar'&&!await gConfirmar(b,'Publicar este lote para os alunos? Depois de publicado ele não muda mais.'))return
 if(acao==='descartar'&&!await gConfirmar(b,'Apagar este rascunho? Não dá para desfazer.'))return
 const j=await gAcao(b,()=>gApi('/gestao/lotes/'+id+'/',{acao}),acao==='aprovar'?'Lote publicado.':'Rascunho descartado.')
 if(!j)return
 if(gResumo)gResumo.rascunhos=Math.max(0,(gResumo.rascunhos||1)-1)
 if(acao==='descartar')location.hash='#admin/lotes';else gLote(id)
}

// Alunos ------------------------------------------------------------------------------
function gIniciais(u){const n=(u.nome||u.email||u.usuario||'?').trim().split(/\s+/);return esc(((n[0]||'')[0]||'')+((n.length>1?n[n.length-1][0]:'')||'')).toUpperCase()}
function gSelos(u){return [!u.ativo&&'<span class="gChip erro">Inativo</span>',u.equipe&&'<span class="gChip">Equipe</span>',u.pelo_link&&'<span class="gChip">Pelo link</span>',u.ativo&&!u.senha&&'<span class="gChip alerta">Sem senha</span>'].filter(Boolean).join('')}
async function gAlunos(pagina=1){
 const f=gFiltro.alunos||(gFiltro.alunos={filtro:'alunos',q:''})
 // "Mostrar" com quantas pessoas cada opção tem com a busca; a opção sem ninguém some (a escolhida fica).
 const formulario=(contas)=>`<form class="gBusca" data-ao-submit="gBuscarAlunos(event,this)"><label class="gCampo"><span>Buscar</span><input name="q" type="search" placeholder="Nome, e-mail ou usuário" value="${esc(f.q)}"></label><label class="gCampo"><span>Mostrar</span><select name="filtro" data-ao-change="enviarFormulario(this)">${[['alunos','Alunos ativos'],['sem_senha','Ainda sem senha'],['equipe','Equipe'],['inativos','Inativos'],['todos','Todos']].filter(([v])=>!contas||contas[v]||v===f.filtro).map(([v,n])=>`<option value="${v}"${v===f.filtro?' selected':''}>${n}${contas?' ('+(contas[v]||0)+')':''}</option>`).join('')}</select></label><button class="cta">Buscar</button></form>`
 const topo=gTitulo('Pessoas','Alunos',btn('Novo aluno','gNovoAluno()','cta gNovo'))
 adminShell('Alunos',topo+'<div id="gNovoBox"></div>'+formulario()+gCarregando())
 const r=await gApi('/gestao/alunos/?'+new URLSearchParams({...f,pagina}))
 if(location.hash!=='#admin/alunos')return
 if(!gResumo)gApi('/gestao/resumo/').then(x=>{gResumo=x}).catch(()=>{})
 const pag=r.paginas>1?`<div class="gPaginas">${pagina>1?btn('← Anterior','gAlunos('+(pagina-1)+')','flat'):'<span></span>'}<small>Página ${pagina} de ${r.paginas}</small>${pagina<r.paginas?btn('Próxima →','gAlunos('+(pagina+1)+')','flat'):'<span></span>'}</div>`:''
 adminShell('Alunos',`${topo}<div id="gNovoBox"></div>${formulario(r.contas)}
 <p class="gContagem"><b>${r.total}</b> ${r.total===1?'pessoa':'pessoas'}</p>
 ${r.itens.length?`<ul class="gLista box gCard gPessoas">${r.itens.map(u=>`<li><a href="#admin/alunos/${u.id}"><span class="avatar">${gIniciais(u)}</span><span><b>${escA(u.nome||u.usuario)}</b><small>${escA(u.email||'sem e-mail')}</small><small>${u.ultimo?'Último acesso '+gData(u.ultimo):'Nunca entrou'} · ${u.treinos} ${u.treinos===1?'treino':'treinos'}</small>${gSelos(u)?`<span class="gSelos">${gSelos(u)}</span>`:''}</span><i class="gSeta" aria-hidden="true"></i></a></li>`).join('')}</ul>${pag}`:gVazio('Ninguém encontrado','Tente outro nome ou troque o filtro.')}`)
}
function gNovoAluno(){
 const box=document.querySelector('#gNovoBox')
 if(box.innerHTML){box.innerHTML='';return}
 box.innerHTML=`<form class="box gCard gForm" data-ao-submit="gCriarAlunoForm(event,this)"><h2>Novo aluno</h2><p>A conta nasce sem senha. O e-mail de acesso traz o link para a pessoa criar a dela.</p>
 <label class="gCampo"><span>Nome</span><input name="nome" maxlength="150" autocomplete="off" placeholder="Nome e sobrenome"></label>
 <label class="gCampo"><span>E-mail</span><input name="email" type="email" required maxlength="254" autocomplete="off" placeholder="aluno@email.com"></label>
 <label class="choice"><input type="checkbox" name="enviar" checked><span><b>Enviar o e-mail de acesso agora</b><small>Link para criar a senha, válido por 24 horas.</small></span></label>
 <div class="gBotoes"><button class="cta">Criar conta</button>${btn('Cancelar','gNovoAluno()','flat')}</div></form>`
 box.querySelector('input').focus()
}
async function gCriarAluno(f){
 const j=await gAcao(f.querySelector('.cta'),()=>gApi('/gestao/alunos/',{nome:f.nome.value,email:f.email.value,enviar:f.enviar.checked}))
 if(!j)return
 location.hash='#admin/alunos/'+j.usuario.id
 setTimeout(()=>gAviso(j.aviso||(f.enviar.checked?'Conta criada e e-mail de acesso enviado.':'Conta criada.'),j.aviso?'erro':'ok'),300)
}
async function gAluno(id){
 adminShell('Alunos',gCarregando())
 const d=await gApi('/gestao/alunos/'+id+'/')
 if(location.hash!=='#admin/alunos/'+id)return
 gAlunoTela(d)
}
function gMetodoAluno(m){
 if(!m)return'<p>Ainda não escolheu o alvo nem fez a diagnóstica.</p>'
 const f=(k,v)=>`<span><small>${k}</small>${v}</span>`
 return`<div class="gFatos">${f('Alvo',escA(m.alvo)+(m.tipo?' · '+esc(m.tipo):''))}${f('Nós dominados',m.dominados+' de '+m.total)}${f('Ciclos feitos',String(m.ciclos))}${f('Ciclos nos últimos 7 dias',String(m.ciclos_7dias))}${f('Nós em andamento',String(m.andamento))}${f('Pedem ajuda',String(m.ajuda))}</div>${m.travados.length?`<p><small>Travados: ${m.travados.map(t=>esc(t.no)+' · '+esc(t.nome)).join('; ')}</small></p>`:''}`
}
function gAlunoTela(d){
 const u=d.usuario,pode=gResumo?.permissoes?.alunos!==false
 const fato=(k,v)=>v?`<span><small>${k}</small>${v}</span>`:''
 const status={gerando:'Gerando',pronto:'Pronto',erro:'Erro'}
 const tomTreino={gerando:'vivo',pronto:'ok',erro:'erro'}
 adminShell('Alunos',`<a class="gVoltar" href="#admin/alunos">Alunos</a>
 <section class="box gCard gPerfil"><div class="gLinha"><span class="avatar grande">${gIniciais(u)}</span><div><h1>${escA(u.nome||u.usuario)}</h1><p>${escA(u.email||'Sem e-mail')}</p><div class="gSelos">${gSelos(u)}</div></div></div>
 <div class="gFatos">${fato('Conta criada',gData(u.entrou))}${fato('Último acesso',u.ultimo?gHora(u.ultimo):'Nunca entrou')}${fato('WhatsApp',escA(d.whatsapp))}${fato('Cidade',escA(d.cidade))}${fato('Termos',d.termos?'Versão '+esc(d.termos):'Ainda não aceitou')}</div>
 ${pode?`<div class="gBotoes">${u.email&&u.ativo?btn(u.senha?'Enviar link de nova senha':'Enviar e-mail de acesso','gAlunoAcao(this,'+u.id+',\'acesso\')','cta'):''}${btn(u.ativo?'Desativar conta':'Reativar conta','gAlunoAcao(this,'+u.id+',\''+(u.ativo?'desativar':'ativar')+'\')',u.ativo?'gPerigo':'flat')}</div>`:''}</section>
 <section class="box gCard"><h2>Método</h2>${gMetodoAluno(d.metodo)}</section>
 <section class="box gCard"><h2>Preparação</h2>${d.pedidos.length?d.pedidos.map(p=>{const x=p.perfil||{};return `<div class="gPedido"><div class="gLinha"><div><b>${escA([x.prova,x.cargo].filter(Boolean).join(' · '))}</b><small>${x.tema?esc(x.tema)+' · ':''}${x.entrada?esc(x.entrada)+' · ':''}${x.horas_semana?`${esc(x.horas_semana)} horas por semana`:x.dias?`${esc(x.dias)} dias por semana, ${esc(x.minutos)} min por dia`:'Sem ritmo'}${x.prova_data?` · prova em ${esc(x.prova_data.split('-').reverse().join('/'))}`:''}</small><small>Pedido em ${gData(p.criado)}</small></div></div>
 ${p.lotes.length?`<ul class="gMini">${p.lotes.map(l=>`<li><a href="#admin/lotes/${l.id}">${esc(l.modelo)} · ${gData(l.criado)}</a><span class="gChip ${l.aprovado?'ok':'alerta'}">${l.aprovado?'Publicado':'Rascunho'}</span></li>`).join('')}</ul>`:''}</div>`}).join(''):'<p>Ainda não preencheu a preparação.</p>'}</section>
 <section class="box gCard"><h2>Treinos livres</h2>${d.treinos.length?`<ul class="gMini">${d.treinos.map(t=>`<li><span><b>${escA(t.titulo)}</b><small>${gHora(t.criado)}${t.excluido?' · excluído pelo aluno':''}</small>${t.status==='erro'&&t.erro?`<small class="gErroTxt">${esc(t.erro)}</small>`:''}</span><span class="gChip ${tomTreino[t.status]}">${status[t.status]||esc(t.status)}</span></li>`).join('')}</ul>`:'<p>Nenhum treino pedido ainda.</p>'}</section>`)
}
async function gAlunoAcao(b,id,acao){
 if(acao==='desativar'&&!await gConfirmar(b,'Desativar esta conta? A pessoa deixa de conseguir entrar até você reativar.'))return
 const msg={acesso:'E-mail enviado.',desativar:'Conta desativada.',ativar:'Conta reativada.'}[acao]
 const d=await gAcao(b,()=>gApi('/gestao/alunos/'+id+'/',{acao}))
 if(d){gAlunoTela(d);gAviso(msg)}
}

// Editais pedidos: concurso que o aluno escreveu no cadastro e não está na base (core/editais_pedidos.py).
// A IA busca o edital só em site oficial e liga o conteúdo de matemática aos nós; a equipe confere aqui.
function gAvisoEditais(e){
 if(!e||!(e.conferir||e.buscando))return ''
 return `<section class="box gCard"><div class="spread"><h2>Editais pedidos</h2>${e.conferir?`<span class="gChip alerta">${e.conferir} para conferir</span>`:'<span class="gChip">IA buscando</span>'}</div>
 <p>${e.conferir?`Aluno cadastrou concurso que não está na base. Confira o edital que a IA achou antes de ele entrar.`:`A IA está buscando ${e.buscando===1?'1 edital':e.buscando+' editais'} de concurso fora da base.`}</p>${btn('Abrir editais',"gIrPara('#admin/editais')",'cta')}</section>`
}
let gFiltroEditais='abertos'
const nomesEditais={abertos:'Abertos',pronto:'Para conferir',nao_achou:'IA não achou',pesquisando:'IA buscando',erro:'Erro',aprovado:'Na base',descartado:'Descartados'}
function gEditalCard(x,pode){
 const tom={pronto:'alerta',nao_achou:'alerta',erro:'cheio',aprovado:'ok',pesquisando:'',descartado:''}[x.situacao]
 const aberto=['pronto','nao_achou','erro'].includes(x.situacao)
 return `<article class="box gCard" id="ed${x.id}"><div class="spread"><div><small>${x.alunos} ${x.alunos===1?'aluno pediu':'alunos pediram'} · ${gData(x.criado)}</small><h2>${escA(x.concurso)} · ${escA(x.cargo)}</h2></div><span class="gChip ${tom}">${esc(x.situacao_nome)}</span></div>
 ${x.url_edital?`<p><b>Edital achado:</b> ${esc([x.orgao,x.cargo_edital].filter(Boolean).join(' · '))}${x.banca?' · '+esc(x.banca):''}${x.ano?' '+esc(x.ano):''}</p><p>${x.oficial?`<a href="${esc(x.url_edital)}" target="_blank" rel="noopener noreferrer">Abrir o edital no site oficial</a>`:'<span class="gErroTxt">Endereço fora de site oficial</span>'}</p>`:''}
 ${x.observacao?`<p class="gNota">${esc(x.observacao)}</p>`:''}${x.erro?`<p class="gErroTxt">${esc(x.erro)}</p>`:''}
 ${x.itens.length?`<details><summary>Conteúdo de matemática no edital (${x.itens.length} itens)</summary><ol>${x.itens.map(t=>`<li>${esc(t)}</li>`).join('')}</ol></details>`:''}
 ${x.nos.length?`<details${aberto?' open':''}><summary>Nós que o edital pede (${x.nos.length}). Desmarque o que não cabe.</summary><div class="gNosEdital">${x.nos.map(n=>`<label class="choice"><input type="checkbox" value="${esc(n.id)}" checked${aberto&&pode?'':' disabled'}><span><b>${esc(n.id)}</b> ${esc(n.nome)}<small>camada ${n.camada}</small></span></label>`).join('')}</div><p class="gNota">O app junta sozinho os nós do núcleo e os pré-requisitos.</p></details>`:''}
 ${pode&&aberto?`<div class="gBotoes">${x.oficial?btn('Aprovar e pôr na base',`gEditalAcao(this,${x.id},'aprovar')`,'cta'):''}${btn('Pedir para a IA buscar de novo',`gEditalAcao(this,${x.id},'de_novo')`,'flat')}${btn('Descartar',`gEditalAcao(this,${x.id},'descartar')`,'gPerigo')}</div><p class="gNota">Ao aprovar, quem pediu passa a estudar por este edital, sem perder o que já fez.</p>`:''}
 </article>`
}
async function gEditais(f){
 if(f)gFiltroEditais=f
 adminShell('Editais',gTitulo('Administração','Editais pedidos')+gCarregando())
 const r=await gApi('/gestao/editais/?situacao='+gFiltroEditais)
 if(location.hash!=='#admin/editais')return
 const abertos=(r.contas.pronto||0)+(r.contas.nao_achou||0)+(r.contas.erro||0)+(r.contas.pesquisando||0)
 const segs=Object.entries(nomesEditais).map(([v,n])=>[v,n,v==='abertos'?abertos:(r.contas[v]||0)])
 adminShell('Editais',`${gTitulo('Administração','Editais pedidos')}<div id="gAviso"></div><p>Concursos que alunos escreveram no cadastro e que não estão na base. Enquanto isso, eles estudam pelo núcleo comum ou pela área bancária.</p>${gSeg(segs,gFiltroEditais,'gEditais')}
 ${r.itens.length?r.itens.map(x=>gEditalCard(x,r.pode)).join(''):gVazio('Nada aqui','Quando um aluno cadastrar um concurso fora da base, o pedido aparece aqui.')}`)
 if(r.itens.some(x=>x.situacao==='pesquisando')){clearTimeout(gVigia);gVigia=setTimeout(()=>{if(location.hash==='#admin/editais')gEditais()},15000)}
}
async function gEditalAcao(b,id,acao){
 const card=b.closest('article'),nos=[...card.querySelectorAll('.gNosEdital input:checked')].map(x=>x.value)
 if(acao==='descartar'&&!await gConfirmar(b,'Descartar este pedido? Os alunos continuam no núcleo comum.'))return
 if(acao==='aprovar'&&!await gConfirmar(b,`Pôr este edital na base com ${nos.length} nós? Quem pediu passa a estudar por ele.`))return
 const j=await gAcao(b,()=>gApi('/gestao/editais/'+id+'/',{acao,...(acao==='aprovar'?{nos}:{})}),{aprovar:'Edital na base.',descartar:'Pedido descartado.',de_novo:'A IA vai buscar de novo.'}[acao])
 if(j)card.outerHTML=gEditalCard(j.item,true)
}


// Teste de custo da IA (core/teste_custo.py): o worker gera com a IA de verdade a diagnóstica e as folhas A, B e C
// de alguns nós, guarda à parte (nenhum aluno vê) e mostra o custo real de cada folha e as questões para ler.
const gNum=(n,c=0)=>Number(n||0).toLocaleString('pt-BR',{minimumFractionDigits:c,maximumFractionDigits:c})
const gDolar4=n=>'US$ '+Number(n||0).toLocaleString('pt-BR',{minimumFractionDigits:2,maximumFractionDigits:4})
const gTempo=s=>{s=Math.round(s||0);return s<60?s+' s':s<3600?Math.floor(s/60)+' min'+(s%60?' '+s%60+' s':''):Math.floor(s/3600)+' h '+Math.round(s%3600/60)+' min'}
const gTomCusto={rodando:'vivo',pronto:'ok',parado:'alerta'}
function gCustoIA(c){
 if(!c)return ''
 const u=c.ultimo,p=c.padrao,rodando=u?.situacao==='rodando'
 let estado=''
 if(u){
  const pct=u.limite?Math.min(100,u.custo*100/u.limite):0
  estado=`<p class="gValor"><b>${gDolar4(u.custo)}</b> <span>de ${gDolar(u.limite)} no máximo</span></p>
 ${rodando?`<div class="trilho" aria-hidden="true"><i class="ok" style="width:${Math.max(pct,u.total?u.feitos*100/u.total:0)}%"></i></div><p class="gNota">${u.feitos} de ${u.total} folhas feitas${u.gerando?` · agora: ${esc(u.gerando)}`:''}. O worker só gera quando os alunos não têm nada na fila.</p>`
  :`<p class="gNota">${u.situacao==='parado'?'Parou: '+esc(u.motivo)+'. ':''}${u.feitos} de ${u.total} folhas, ${u.chamadas} chamadas, ${gHora(u.criado)}.</p>`}
 <div class="gBotoes">${btn(rodando?'Ver o andamento':'Ver o resultado',`gIrPara('#admin/custo-ia/${u.id}')`,rodando?'flat':'cta')}${rodando&&c.pode?btn('Parar o teste',`gPararCusto(this,${u.id})`,'gPerigo'):''}</div>`
 }
 const form=!rodando&&c.pode?`<form class="gForm" data-ao-submit="gRodarCustoForm(event,this)">
 <p>Gera com a IA de verdade, no servidor, e mostra quanto cada folha custou e as questões para você ler. Nada vai para os alunos. O gasto conta no teto de hoje.</p>
 <label class="choice"><input type="checkbox" name="diagnostica" checked><span><b>Diagnóstica</b><small>folha D (2 questões) de cada um dos ${p.diagnostica} nós da camada 1</small></span></label>
 <label class="choice"><input type="checkbox" name="folhas" checked><span><b>Folhas A, B e C</b><small>dos nós abaixo, completas</small></span></label>
 <label class="gCampo"><span>Nós das folhas (até ${p.nos_maximo}, separados por espaço)</span><input name="nos" value="${esc(p.nos.map(n=>n.id).join(' '))}" autocomplete="off" spellcheck="false"></label>
 <p class="gNota">${p.nos.map(n=>`<b>${esc(n.id)}</b> ${esc(n.nome)} (camada ${n.camada}, ${n.tempo} s)`).join('<br>')}</p>
 <label class="gCampo"><span>Gasto máximo do teste, em dólar (até ${p.maximo})</span><input name="limite" type="number" inputmode="decimal" min="0.1" max="${p.maximo}" step="0.1" value="${p.limite}"></label>
 <div class="gBotoes"><button class="cta" type="submit">Rodar o teste</button></div></form>`:(!c.pode&&!rodando?'<small>Seu usuário não pode rodar o teste.</small>':'')
 const antes=c.anteriores?.length?`<details class="gDet"><summary>Testes anteriores</summary><ul class="gLista">${c.anteriores.map(x=>`<li><a href="#admin/custo-ia/${x.id}"><span><b>Teste ${x.id}</b><small>${gHora(x.criado)} · ${esc(x.situacao_nome)}</small></span><i class="gSeta" aria-hidden="true"></i></a></li>`).join('')}</ul></details>`:''
 return `<section class="box gCard" id="gCustoIA"${rodando?' data-rodando="1"':''}><div class="spread"><h2>Teste de custo da IA</h2>${u?`<span class="gChip ${gTomCusto[u.situacao]||''}">${esc(u.situacao_nome)}</span>`:'<span class="gChip">Nunca rodou</span>'}</div>${estado}${form}${antes}</section>`
}
async function gRodarCustoForm(e,f){
 e.preventDefault()
 const limite=Number(String(f.limite.value).replace(',','.'))
 const nos=f.nos.value.split(/[\s,;]+/).filter(Boolean)
 if(!await gConfirmar(f.querySelector('button[type=submit]'),`Rodar o teste com a IA de verdade? Ele gasta até US$ ${gNum(limite,2)} do saldo do OpenRouter e conta no teto de hoje.`))return
 const j=await gAcao(f.querySelector('button[type=submit]'),()=>gApi('/gestao/custo-ia/',{acao:'rodar',limite,nos,diagnostica:f.diagnostica.checked,folhas:f.folhas.checked}),'Teste na fila. O worker começa quando os alunos não tiverem nada na fila.')
 if(j){if(gResumo)gResumo.custo_ia=j;const el=document.querySelector('#gCustoIA');if(el)el.outerHTML=gCustoIA(j)}
}
async function gPararCusto(b,id){
 if(!await gConfirmar(b,'Parar o teste? A folha que está sendo gerada termina e o resto não é gerado.'))return
 const j=await gAcao(b,()=>gApi('/gestao/custo-ia/',{acao:'parar',id}),'Teste parado.')
 if(!j)return
 if(gResumo)gResumo.custo_ia=j
 const el=document.querySelector('#gCustoIA');if(el)el.outerHTML=gCustoIA(j);else gCustoTela(id)
}
function gLinhaCusto(t,x){
 return `<li><a href="#admin/custo-ia/${t}/${x.id}"><span><b>${esc(x.no)} · ${esc(x.folha)}</b><small>${esc(x.nome_no)}</small><small>${x.questoes} questões · ${gDolar4(x.custo)} · ${gTempo(x.segundos)} · ${x.chamadas} chamadas${x.estimadas?` (${x.estimadas} com custo estimado)`:''}${x.refeitas?` · ${x.refeitas} reescritas`:''}</small>${x.erro?`<small class="gErroTxt">${esc(x.erro)}</small>`:''}</span><span class="gChip ${{pronto:'ok',erro:'erro',reprovado:'erro',gerando:'vivo',pulado:''}[x.situacao]||''}">${esc(x.situacao_nome)}</span><i class="gSeta" aria-hidden="true"></i></a></li>`
}
async function gCustoTela(id){
 const h='#admin/custo-ia/'+id
 const mesma=!!document.querySelector('#gCustoTela'),y=window.scrollY,abertos=[...document.querySelectorAll('#gCustoTela details[open]')].map(d=>d.dataset.k)
 if(!mesma)adminShell('Início',gCarregando())
 const {teste:t}=await gApi('/gestao/custo-ia/'+id+'/')
 if(location.hash!==h)return
 const pr=t.projecao,d=t.diagnostica
 const tipos={A:'Folha A',B:'Folha B',C:'Folha C',D:'Diagnóstica (folha D)'}
 adminShell('Início',`<div id="gCustoTela"><a class="gVoltar" href="#admin">Início</a>
 ${gTitulo('Teste de custo da IA','Teste '+t.id,`<span class="gChip ${gTomCusto[t.situacao]||''}">${esc(t.situacao_nome)}</span>`)}
 ${t.motivo?`<p class="gNota">Parou: ${esc(t.motivo)}.</p>`:''}
 <div class="gFatos"><span><small>Gasto</small>${gDolar4(t.custo)} de ${gDolar(t.limite)}</span><span><small>Folhas</small>${t.feitos} de ${t.total}</span><span><small>Chamadas</small>${t.chamadas}</span><span><small>Tokens</small>${gNum(t.entrada)} entrada · ${gNum(t.saida)} saída</span><span><small>Modelo</small>${esc(t.modelo||'—')}</span><span><small>Começou</small>${gHora(t.criado)}</span>${t.terminado?`<span><small>Terminou</small>${gHora(t.terminado)}</span>`:''}${t.etiquetas?`<span><small>Etiquetas novas</small>${gDolar4(t.etiquetas)}</span>`:''}</div>
 ${t.situacao==='rodando'?`<p class="gNota">${t.gerando?'Gerando agora: '+esc(t.gerando)+'. ':''}A tela atualiza sozinha a cada 15 s.</p>`:''}
 ${pr?`<section class="box gCard"><h2>O que o teste mostra</h2>
 <ul class="gLista">${Object.entries(pr.por_questao).map(([k,v])=>`<li><div><span><b>${tipos[k]||k}</b><small>${gDolar4(v)} por questão · ${gTempo(pr.tempo_por_folha[k])} por folha, em média</small></span></div></li>`).join('')}</ul>
 <p>Nesse custo, as folhas originais (${pr.alvos[0]?.tipos.join(', ')}) sairiam:</p>
 <ul class="gLista">${pr.alvos.map(a=>`<li><div><span><b>${esc(a.nome)}: ${gDolar(a.custo)}</b><small>${a.nos} nós · ${gNum(a.questoes)} questões</small></span></div></li>`).join('')}</ul>
 <p class="gNota">Cada folha é gerada uma vez e serve a todos os alunos. Paralelas P1 e P2, revisões e testes de nível vêm por cima, conforme os alunos precisam.</p></section>`:''}
 ${d?`<section class="box gCard"><div class="spread"><h2>Diagnóstica</h2><small>${d.prontos} de ${d.nos} nós</small></div>
 <p class="gValor"><b>${gDolar4(d.custo)}</b> <span>${d.questoes} questões · ${gTempo(d.segundos)} gerando · ${d.chamadas} chamadas</span></p>${d.problemas?`<p class="gNota erro">${d.problemas} ${d.problemas===1?'nó deu':'nós deram'} erro ou foi reprovado na conferência.</p>`:''}
 <details class="gDet" data-k="diag"><summary>Ver nó por nó</summary><ul class="gLista">${(t.diagnostica_itens||[]).map(x=>gLinhaCusto(t.id,x)).join('')}</ul></details></section>`:''}
 ${t.folhas.length?`<section class="box gCard"><h2>Folhas A, B e C</h2><ul class="gLista">${t.folhas.map(x=>gLinhaCusto(t.id,x)).join('')}</ul></section>`:''}</div>`)
 if(mesma){abertos.forEach(k=>document.querySelector(`#gCustoTela details[data-k="${k}"]`)?.setAttribute('open',''));window.scrollTo(0,y)}
 if(t.situacao==='rodando'){clearTimeout(gVigia);gVigia=setTimeout(()=>{if(location.hash===h)gCustoTela(id)},15000)}
}
const gNomesMarcas={erro_tipico:'guiada pelo erro típico',um_passo:'1 passo',dados_limpos:'dados limpos',armadilha:'armadilha',distrator:'distrator plausível',contexto:'contexto de banca',dado_sobrando:'dado sobrando'}
async function gCustoItem(id,item){
 adminShell('Início',gCarregando())
 const r=await gApi('/gestao/custo-ia/'+id+'/?item='+item)
 if(location.hash!=='#admin/custo-ia/'+id+'/'+item)return
 const x=r.item,c=r.conferencia||{}
 const marcas=m=>Object.entries(m||{}).length?`<p class="gMarcas">${Object.entries(m).map(([k,v])=>`<span class="gChip ${v?'ok':''}">${v?'':'sem '}${esc(gNomesMarcas[k]||k)}</span>`).join(' ')}</p>`:''
 const questao=(q,i)=>`<li class="gQuestao"><small>Q${i+1} · nó ${esc(q.no)}</small><p class="copy">${esc(q.enunciado)}</p><ol class="gAlts">${q.opcoes.map((o,k)=>`<li class="${k===q.correta?'certa':''}"><b>${'ABCDE'[k]}</b><span>${esc(o)}</span>${k===q.correta?'<em>Gabarito</em>':`<em>${esc(q.etiquetas?.[k]||'S')}</em>`}</li>`).join('')}</ol>${marcas(q.marcas)}<details class="gDet"><summary>Resolução</summary>${rico(q.resolucao)}</details></li>`
 adminShell('Início',`<a class="gVoltar" href="#admin/custo-ia/${id}">Teste ${id}</a>
 ${gTitulo(esc(x.folha),esc(x.no)+' · '+esc(x.nome_no),`<span class="gChip">${esc(x.situacao_nome)}</span>`)}
 <div class="gFatos"><span><small>Custo</small>${gDolar4(x.custo)}</span><span><small>Tempo gerando</small>${gTempo(x.segundos)}</span><span><small>Chamadas</small>${x.chamadas}</span><span><small>Tokens</small>${gNum(x.entrada)} entrada · ${gNum(x.saida)} saída</span><span><small>Conferência</small>${c.ligada===false?'desligada':`${c.conferidas||0} conferidas, ${c.refeitas||0} reescritas`}</span><span><small>Tempo-alvo do nó</small>${x.tempo_alvo||'—'} s</span></div>
 ${x.erro?`<p class="gNota erro">${esc(x.erro)}</p>`:''}
 ${(c.sem_marca||[]).length?`<p class="gNota">Ficaram sem alguma marca exigida: ${c.sem_marca.map(s=>'vaga '+s.vaga).join(', ')}.</p>`:''}
 ${r.questoes.length?`<section class="box gCard">${r.teoria?`<div class="gTeoria"><small class="cap">Teoria</small>${rico(r.teoria)}</div>`:''}<p class="gNota">Na alternativa errada aparece a etiqueta do erro que leva a ela (S = distração). As marcas embaixo são o que a conferência viu na questão.</p><ol class="gQuestoes">${r.questoes.map(questao).join('')}</ol></section>`:gVazio('Sem questões','Esta folha não chegou a ficar pronta.')}`)
}

// Teoria sob demanda (core/teoria.py, César, 29/12): a IA escreve o rascunho de cada nó, a equipe confere e publica.
const nomesTeoria={'':'Sem teoria',gerando:'IA escrevendo',conferir:'Para conferir',publicada:'Publicada',erro:'Erro'}
const tomTeoria={gerando:'vivo',conferir:'alerta',publicada:'ok',erro:'cheio'}
async function gTeorias(){
 adminShell('Teoria',gTitulo('Administração','Teoria dos nós')+gCarregando())
 const r=await gApi('/gestao/teoria/')
 if(location.hash!=='#admin/teoria')return
 const c=r.contas||{},linhas=r.itens.map(x=>`<a class="itemFila" href="#admin/teoria/${esc(x.no)}"><div><b>${esc(x.no)} · ${esc(x.nome)}</b><small>Nível ${x.nivel??'–'} · camada ${x.camada}${x.versao?' · versão '+x.versao:''}${x.situacao==='conferir'&&!x.conferido?' · a conta do exemplo não bateu':''}</small></div><span class="gChip ${tomTeoria[x.situacao]||''}">${esc(x.publicado&&x.situacao!=='publicada'?'Publicada · '+nomesTeoria[x.situacao]:nomesTeoria[x.situacao]||x.situacao_nome)}</span></a>`).join('')
 const faltam=(c.sem||0)+(c.erro||0)  // sem teoria ou com erro: o botão pede de novo os que deram erro
 adminShell('Teoria',`${gTitulo('Administração','Teoria dos nós')}<div id="gAviso"></div>
 <section class="box gCard"><p>Uma teoria curta por nó, de 250 a 400 palavras: o que é, por que funciona, quando usar, passo a passo, exemplo resolvido, o erro do nó e quando não vale. A IA escreve e confere a conta do exemplo; só aparece para o aluno depois que você publicar.</p>
 <p class="gNota">${c.publicada||0} publicadas · ${c.conferir||0} para conferir · ${c.gerando||0} com a IA · ${c.sem||0} sem teoria · ${c.erro||0} com erro · gasto até agora ${gDolar4(r.custo)}</p>
 ${r.pode_gerar&&faltam?`<div class="gBotoes">${btn('Gerar os próximos 5 rascunhos','gTeoriaProximos(this,5)','cta')}${faltam>5?btn('Gerar todos os '+faltam,'gTeoriaProximos(this,'+faltam+')','flat'):''}</div><p class="gNota">Cada rascunho gasta IA (estimativa: menos de 1 centavo de dólar por nó). Comece pelos 5 para ver o custo real e o tom.</p>`:''}</section>
 <section class="box gCard">${linhas}</section>`)
 if(r.itens.some(x=>x.situacao==='gerando')){clearTimeout(gVigia);gVigia=setTimeout(()=>{if(location.hash==='#admin/teoria')gTeorias()},15000)}
}
async function gTeoriaProximos(b,n){
 if(!await gConfirmar(b,`Pedir à IA os rascunhos de ${n} nó(s)? Isso gasta IA.`))return
 const j=await gAcao(b,()=>gApi('/gestao/teoria/',{acao:'proximos',n}),j=>`${j.pedidas.length} rascunho(s) na fila da IA.`)
 if(j)gTeorias()
}
async function gTeoriaNo(no){
 adminShell('Teoria',gTitulo('Teoria dos nós',esc(no))+gCarregando())
 const r=await gApi('/gestao/teoria/'+encodeURIComponent(no)+'/')
 if(location.hash!=='#admin/teoria/'+no)return
 const i=r.no,t=r.teoria,gerando=t?.situacao==='gerando'
 const info=`<section class="box gCard"><h2>${esc(i.nome)}</h2><p><b>Erro típico:</b> ${esc(i.erro_tipico)}</p>
 ${(i.etiquetas||[]).length?`<p><b>Etiquetas:</b> ${i.etiquetas.map(e=>esc(e.codigo+': '+(e.descricao||''))).join(' · ')}</p>`:''}
 <p class="gNota">Nível ${i.nivel??'–'} · camada ${i.camada} · ${i.tempo} s por questão${i.pre.length?' · depende de '+i.pre.map(p=>esc(p.no)).join(', '):''}</p></section>`
 let corpo
 if(!t)corpo=`<section class="box gCard"><p>Este nó ainda não tem teoria.</p>${r.pode_gerar?btn('Pedir o rascunho à IA',`gTeoriaAcao(this,'${esc(no)}','gerar')`,'cta'):''}</section>`
 else if(gerando)corpo=`<section class="box gCard"><p><span class="pulso"></span>A IA está escrevendo a versão ${t.versao}. Esta tela se atualiza sozinha.</p>${r.publicado?'<p class="gNota">Enquanto isso, o aluno segue vendo a versão publicada.</p>':''}</section>`
 else corpo=`<section class="box gCard"><div class="spread"><h2>Rascunho · versão ${t.versao}</h2><span class="gChip ${tomTeoria[t.situacao]||''}">${esc(t.situacao_nome)}</span></div>
 ${t.erro?`<p class="gErroTxt">${esc(t.erro)}</p>`:''}${t.situacao!=='erro'&&!t.conferido&&t.nota_conferencia?`<p class="gErroTxt">${esc(t.nota_conferencia)}</p>`:''}${t.conferido?'<p class="gNota">A conferência resolveu o exemplo e a resposta bateu.</p>':''}
 ${t.publicado&&!t.igual_publicada?'<p class="gNota">O aluno vê a versão publicada até você publicar esta.</p>':''}
 <label class="section" for="gTeoTexto">Texto (${t.palavras} palavras). Fórmulas em LaTeX, como nas resoluções; **negrito**; listas com 1. e -.</label>
 <textarea id="gTeoTexto" rows="22" maxlength="12000" data-ao-input="gTeoriaPrevia(this)">${esc(t.texto)}</textarea>
 ${r.pode?`<div class="gBotoes">${btn('Publicar para os alunos',`gTeoriaAcao(this,'${esc(no)}','publicar')`,'cta')}${btn('Salvar sem publicar',`gTeoriaAcao(this,'${esc(no)}','salvar')`,'flat')}${r.publicado?btn('Tirar do ar',`gTeoriaAcao(this,'${esc(no)}','despublicar')`,'gPerigo'):''}</div>`:''}
 ${r.pode_gerar?`<details><summary>Pedir uma versão nova à IA</summary><label class="section" for="gTeoComent">O que mudar (opcional)</label><textarea id="gTeoComent" rows="3" maxlength="1000" placeholder="Ex.: exemplo mais curto, sem juros compostos">${esc(t.comentario||'')}</textarea>${btn('Pedir versão nova',`gTeoriaAcao(this,'${esc(no)}','gerar')`,'flat')}</details>`:''}
 </section><section class="box gCard"><h2>Como o aluno vê</h2><div id="gTeoPrevia" class="resolucao">${rico(t.texto)}</div></section>`
 adminShell('Teoria',`${gTitulo('Teoria dos nós',esc(no)+' · '+esc(i.nome),`<a class="flat" href="#admin/teoria">← Todos os nós</a>`)}<div id="gAviso"></div>${info}${corpo}`)
 if(gerando){clearTimeout(gVigia);gVigia=setTimeout(()=>{if(location.hash==='#admin/teoria/'+no)gTeoriaNo(no)},10000)}
}
function gTeoriaPrevia(el){const p=document.querySelector('#gTeoPrevia');if(p)p.innerHTML=rico(el.value)}
async function gTeoriaAcao(b,no,acao){
 const texto=document.querySelector('#gTeoTexto')?.value,comentario=document.querySelector('#gTeoComent')?.value||''
 if(acao==='publicar'&&!await gConfirmar(b,'Publicar esta teoria? Todos os alunos passam a ver este texto.'))return
 if(acao==='gerar'&&!await gConfirmar(b,'Pedir uma versão nova à IA? Isso gasta IA. A versão publicada continua no ar até você publicar a nova.'))return
 if(acao==='despublicar'&&!await gConfirmar(b,'Tirar a teoria do ar? Os alunos deixam de ver.'))return
 const j=await gAcao(b,()=>gApi('/gestao/teoria/'+encodeURIComponent(no)+'/',{acao,texto,comentario}),{publicar:'Teoria publicada.',salvar:'Rascunho salvo.',gerar:'A IA vai escrever a versão nova.',despublicar:'Teoria fora do ar.'}[acao])
 if(j)gTeoriaNo(no)
}

// Rotas -------------------------------------------------------------------------------
function gRota(){
 const h=location.hash||'#admin'
 const m=h.match(/^#admin\/(reportes|lotes|alunos|editais)(?:\/(\d+))?$/)
 const falhou=e=>adminShell('Início',gVazio('Não deu para abrir esta tela',esc(e.message)))
 if(h==='#admin')return gInicio().catch(falhou)
 const custo=h.match(/^#admin\/custo-ia\/(\d+)(?:\/(\d+))?$/)
 if(custo)return (custo[2]?gCustoItem(custo[1],custo[2]):gCustoTela(custo[1])).catch(falhou)
 const teo=h.match(/^#admin\/teoria(?:\/([A-Za-z0-9_-]+))?$/)
 if(teo)return (teo[1]?gTeoriaNo(teo[1]):gTeorias()).catch(falhou)
 const mapa=h.match(/^#admin\/mapa(?:\/([A-Za-z0-9_-]+))?$/)
 if(mapa)return (mapa[1]?gMapaNo(mapa[1]):gMapaInicio()).catch(falhou)
 if(!m)return false
 const [,aba,id]=m
 const telas={editais:()=>gEditais(),reportes:()=>gReportes(),lotes:()=>id?gLote(id):gLotes(),alunos:()=>id?gAluno(id):gAlunos()}
 return telas[aba]().catch(falhou)
}
// Funções chamadas pelos botões e campos das telas (dist/eventos.js)
function gBuscarAlunos(e,f){e.preventDefault();gFiltro.alunos={filtro:f.filtro.value,q:f.q.value};gAlunos()}
function gCriarAlunoForm(e,f){e.preventDefault();gCriarAluno(f)}
function selecionarTexto(el){el.select()}
function gIrPara(h){location.hash=h}
function enviarFormulario(el){el.form.requestSubmit()}
acoes({gContarMarcados,gMarcarTodos,gDecidirMarcados,gTeoriaProximos,gTeoriaPrevia,gTeoriaAcao,enviarFormulario,gPararCusto,gRodarCustoForm,gAlunoAcao,gEditalAcao,gIrPara,gAlunos,gBuscarAlunos,gCadastroAcao,gCopiarCadastro,gCriarAlunoForm,gDecidir,gEditais,gEntrarTeste,gFiltroLotes,gFiltroReportes,gLoteAcao,gNovoAluno,gZerarTeste,selecionarTexto})
