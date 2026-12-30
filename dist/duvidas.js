// Banco de Dúvidas (Metodologia Vortte, fases 1 e 2): questões que o aluno tentou e não resolveu.
// Errou ou marcou "Não sei resolver" numa lista ou treino: a questão vem para cá.
// Escada de auxílio: 2ª tentativa sozinho, 3ª com explicação guiada, 4ª em diante lendo a resolução antes.
// Refez aqui e acertou sozinho: sai do banco como resolvida.
// Reincidente: voltou ao banco 3 vezes ou mais, revisa a teoria antes de refazer.
// Histórico: cada entrada e saída com data e horário, e as tentativas desde a última entrada e a última saída.
let banco=null,refaz=null,selDuvida=null
function dataDia(iso){try{return new Date(iso).toLocaleDateString('pt-BR',{day:'2-digit',month:'2-digit'})}catch{return''}}
function vezes(n){return n===1?'1 vez':n+' vezes'}
// Data e horário sempre no fuso de Fortaleza.
function dataHora(iso){try{return new Date(iso).toLocaleString('pt-BR',{timeZone:'America/Fortaleza',day:'2-digit',month:'2-digit',year:'2-digit',hour:'2-digit',minute:'2-digit'}).replace(',',' às')}catch{return''}}
function tentTxt(n){return n===1?'1 tentativa':n+' tentativas'}
function seloAposentada(x){return x.aposentada?'<small class="selo">Aposentada</small>':''}
function historicoDuvida(x){
  const h=x.historico||[];if(!h.length)return''
  const ent=h.filter(m=>m.tipo==='entrou').length,sai=h.length-ent
  const contas=[`${tentTxt(x.tentativas_entrada||0)} desde a última entrada`,x.tentativas_saida!=null?`${tentTxt(x.tentativas_saida)} desde a última saída`:''].filter(Boolean).join(' · ')
  return`<details class="historico"><summary>Histórico · entrou ${vezes(ent)}${sai?', saiu '+vezes(sai):''}</summary><small>${contas}</small><ol>${h.slice().reverse().map(m=>`<li><b class="${m.tipo}">${m.tipo==='entrou'?'Entrou':'Saiu'}</b> ${dataHora(m.em)}</li>`).join('')}</ol></details>`
}
// Degraus da escada (o número é a tentativa: a 1ª foi o erro na lista ou treino).
const ESCADA={2:{curto:'Sozinho',nome:'2ª tentativa · sozinho',desc:'Tente sozinho, sem ajuda.'},3:{curto:'Com explicação',nome:'3ª tentativa · com explicação guiada',desc:'Você recebe uma explicação guiada do raciocínio e tenta sozinho.'},4:{curto:'Com resolução',nome:'4ª tentativa · com a resolução',desc:'Você lê a resolução completa e depois tenta sozinho.'}}
function degrauDe(x){return ESCADA[Math.min(Math.max(x.degrau||2,2),4)]}
function pilhaDegrau(x){const d=Math.min(Math.max(x.degrau||2,2),4);return`<span class="escada" aria-label="Degrau ${d-1} de 3">${[2,3,4].map(k=>`<i class="${k<=d?'on':''}"></i>`).join('')}</span>`}

function telaDuvidas(){
  const topo='<h1>Banco de Dúvidas</h1><p>Questões que você tentou e não resolveu. Refaça sozinho, sem consulta, até acertar.</p>'
  if(!server)return topo+'<div class="box vazio"><p>Na área do aluno, toda questão que você errar ou marcar "Não sei resolver" vem para cá.</p></div>'
  return topo+`<div id="banco">${banco?conteudoBanco():'<div class="box"><span class="pulso"></span>Carregando seu banco…</div>'}</div>`
}

async function carregarDuvidas(){
  if(!server)return
  try{banco=await api('/duvidas/');db.banco=banco.resumo}
  catch(e){const el=document.querySelector('#banco');if(el&&page==='Dúvidas')el.innerHTML=`<div class="box"><p>${esc(e.message)}</p>${btn('Tentar de novo','carregarDuvidas()','cta')}</div>`;return}
  const el=document.querySelector('#banco');if(el&&page==='Dúvidas')el.innerHTML=conteudoBanco()
}


function abertas(){return(banco?.itens||[]).filter(x=>x.situacao==='aberta')}

// Texto curto da questão para o menu: sem quebras e sem os delimitadores de fórmula, que no menu aparecem crus.
function trechoQuestao(t,n=60){const e=String(t||'').replace(/\\[()\[\]]/g,'').replace(/\s+/g,' ').trim();return e.length>n?e.slice(0,n-2)+'…':e}

function opcaoDuvida(x,n){
  return`<option value="${x.id}"${x.id===selDuvida?' selected':''} data-busca="${esc(x.origem+' '+trechoQuestao(x.questao.enunciado,2000))}">${x.situacao==='aberta'?n+' · '+(x.teoria?'Teoria antes · ':'')+degrauDe(x).curto+' · ':''}${x.aposentada?'Aposentada · ':''}${esc(x.assunto)} · ${esc(trechoQuestao(x.questao.enunciado))}</option>`
}

function cardDuvida(x){
  if(!x)return''
  if(x.situacao==='resolvida')return`<div class="box duvida"><div class="spread wrap"><small class="cap">${esc(x.assunto)}</small><span>${seloAposentada(x)}<small class="selo good">Resolvida em ${dataDia(x.resolvida_em)}</small></span></div><div class="copy enunciadoCurto">${esc(x.questao.enunciado)}</div><small>${esc(x.origem)} · refeita ${vezes(x.tentativas)} no banco</small>${historicoDuvida(x)}</div>`
  const prox=abertas()[0]?.id===x.id
  return`<div class="box duvida"><div class="spread wrap"><small class="cap">${prox?'Próxima dúvida · ':''}${esc(x.assunto)}</small><small>${esc(x.origem)}</small>${seloAposentada(x)}</div>${x.teoria?`<div class="avisoTeoria"><b>Esta questão já voltou ${vezes(x.vezes-1)} ao banco</b><small>Antes de refazer, você revisa a teoria de ${esc(x.teoria.titulo)}.</small></div>`:''}<div class="degrau">${pilhaDegrau(x)}<div><b>Próxima: ${degrauDe(x).nome}</b><small>${degrauDe(x).desc}</small></div></div><div class="copy enunciadoCurto">${esc(x.questao.enunciado)}</div>${x.teoria_no?`<div class="acoesItem">${botaoTeoria(x.teoria_no,'Teoria do nó')}</div>`:''}<div class="spread wrap"><small>No banco desde ${dataDia(x.entrou_em)}${x.vezes>1?' · voltou '+vezes(x.vezes-1):''}${x.tentativas?' · refeita '+vezes(x.tentativas):''}</small>${btn('Refazer agora →','refazerDuvida('+x.id+')','cta')}</div>${historicoDuvida(x)}</div>`
}

function acharDuvida(id){return(banco?.itens||[]).find(i=>i.id===id)}
function escolherDuvidaBanco(v){selDuvida=+v;const c=document.querySelector('#cardDuvida');if(c)c.innerHTML=cardDuvida(acharDuvida(selDuvida))}

function conteudoBanco(){
  const r=banco.resumo,ab=abertas(),res=(banco.itens||[]).filter(x=>x.situacao==='resolvida'),todos=[...ab,...res]
  if(!todos.some(x=>x.id===selDuvida))selDuvida=todos[0]?.id??null
  // Resposta no topo (auditoria de UX de 30/12, U11): quantas há para refazer e um botão para a próxima, sem escolher
  // numa lista. Os quatro números viram uma linha; a lista com busca fica em "Ver todas".
  let html=ab.length?`<div class="box dark topoDuvidas"><h2>${ab.length===1?'1 questão para refazer':ab.length+' questões para refazer'}</h2><p>${degrauDe(ab[0]).nome}${ab[0].teoria?', com a teoria antes':''}.</p>${btn('Refazer a próxima →','refazerDuvida('+ab[0].id+')','cta full')}</div>`:''
  html+=`<p class="hint linhaBanco">${r.resolvida} recuperada${r.resolvida===1?'':'s'} · ${r.concluida} acertada${r.concluida===1?'':'s'} de primeira · ${r.inedita} ainda não tentada${r.inedita===1?'':'s'}</p>`
  if(!ab.length)html+=`<div class="box vazio"><h2>${res.length?'Nenhuma dúvida aberta':'Seu banco está vazio'}</h2><p>${res.length?'Você recuperou todas as questões que errou. As próximas que você errar ou marcar "Não sei resolver" aparecem aqui.':'Quando você errar uma questão no Método, num treino ou numa lista, ou marcar "Não sei resolver", ela vem para cá.'}</p>${btn('Ir para a Hoje','go(6)','cta')}</div>`
  if(todos.length){
    html+=`<details class="box verTodas"${ab.length?'':' open'}><summary>${ab.length?'Ver todas':'Ver as recuperadas'}</summary><label class="section" for="selDuvida">${ab.length?`Escolha a dúvida (${ab.length})`:`Questões recuperadas (${res.length})`}</label>${campoBusca('selDuvida','Digite o assunto ou um trecho da questão')}<select id="selDuvida" data-ao-change="escolherDuvidaBanco(this.value)">${ab.length?`<optgroup label="Em dúvida">${ab.map((x,k)=>opcaoDuvida(x,k+1)).join('')}</optgroup>`:''}${res.length?`<optgroup label="Recuperadas">${res.map(x=>opcaoDuvida(x)).join('')}</optgroup>`:''}</select><div id="cardDuvida">${cardDuvida(acharDuvida(selDuvida))}</div></details>`
  }
  return html
}

function refazerDuvida(id){
  stop()
  const x=(banco?.itens||[]).find(i=>i.id===id);if(!x)return go(5)
  // Reincidente: revisa a teoria primeiro. No 4º degrau lê a resolução e só depois tenta, sem ela na tela.
  refaz={item:x,pick:null,t0:Date.now(),resultado:null,teoria:!!x.teoria,lendo:x.auxilio>=2,leu:false}
  telaRefazer()
  // 3ª tentativa: a explicação guiada é gerada agora, na hora em que o aluno abre (pedido do César, 27/12).
  if(x.auxilio===1&&(x.explicacao?.situacao||'faltando')==='faltando')abrirExplicacao(x)
}

async function abrirExplicacao(x){
  x.explicacao={situacao:'gerando'};mostrarExplicacao()
  try{const j=await chamarTreinos('/duvidas/'+x.id+'/explicacao/',{});if(refaz?.item===x){x.explicacao=j.explicacao;mostrarExplicacao()}}
  catch(e){if(refaz?.item===x){x.explicacao={situacao:'erro',erro:e.message};mostrarExplicacao()}}
  esperarExplicacao()
}
function mostrarExplicacao(){const el=document.querySelector('#explicacaoDuvida');if(el&&refaz)el.innerHTML=boxExplicacao(refaz.item)}

function boxExplicacao(x){
  const e=x.explicacao||{situacao:'faltando'}
  if(e.situacao==='pronta')return`<div class="box explicacao"><span class="cap">Explicação guiada</span>${rico(e.texto)}</div>`
  if(e.situacao==='gerando'||e.situacao==='faltando')return`<div class="box explicacao"><span class="pulso"></span>A IA está preparando a sua explicação guiada, feita para as respostas que você marcou. Ela aparece aqui sozinha. Você pode esperar ou tentar sem ela.</div>`
  return`<div class="box explicacao"><p>${esc(e.erro||'A explicação guiada não ficou pronta.')}</p><div class="spread wrap"><small>Você pode tentar sem ela. Nesse caso, a IA prepara outra quando você voltar à 3ª tentativa.</small>${btn('Tentar de novo','pedirExplicacao(this)','flat')}</div></div>`
}

// Enquanto a IA prepara a explicação, confere de 4 em 4 segundos sem mexer na resposta marcada.
function esperarExplicacao(n=0){
  clearTimeout(window._explDuvida)
  if(!refaz||refaz.resultado||refaz.item.explicacao?.situacao!=='gerando'||n>180)return
  const x=refaz.item
  window._explDuvida=setTimeout(async()=>{
    try{
      const j=await chamarTreinos('/duvidas/'+x.id+'/explicacao/')
      if(refaz?.item===x&&!refaz.resultado){x.explicacao=j.explicacao;mostrarExplicacao()}
    }catch{}
    esperarExplicacao(n+1)
  },4000)
}

async function pedirExplicacao(b){
  b.disabled=true
  try{
    const j=await chamarTreinos('/duvidas/'+refaz.item.id+'/explicacao/',{})
    refaz.item.explicacao=j.explicacao
    mostrarExplicacao()
    esperarExplicacao()
  }catch(e){aviso(e.message);b.disabled=false}
}

function jaLiTeoria(){refaz.teoria=false;refaz.t0=Date.now();telaRefazer();scrollTo(0,0)}
function jaLiResolucao(){refaz.lendo=false;refaz.leu=true;refaz.t0=Date.now();telaRefazer();scrollTo(0,0)}

// Próximo degrau depois de errar no banco.
function proximoPasso(antes,depois){
  if(depois>=2)return antes>=2?'Na próxima tentativa você lê a resolução de novo e tenta sozinho.':'Na próxima tentativa você lê a resolução completa antes de tentar.'
  if(depois===1)return antes===1?'A explicação guiada não estava pronta desta vez. Ela aparece na próxima tentativa.':'Na próxima tentativa você recebe uma explicação guiada do raciocínio.'
  return'Na próxima tentativa você tenta sozinho de novo.'
}

function telaRefazer(){
  const x=refaz.item,q=x.questao,res=refaz.resultado
  let corpo
  if(!res&&refaz.teoria){
    corpo=`<div class="box"><div class="spread wrap"><span class="cap">Volte à teoria · ${esc(x.assunto)}</span><small>${esc(x.teoria.titulo)}</small></div><p class="hint">Esta questão já voltou ${vezes(x.vezes-1)} ao seu banco. Revise a teoria com calma antes de refazer.</p>${rico(x.teoria.texto)}</div>
<div class="acoes">${btn('← Voltar ao banco','sairRefazer()')}${btn('Já revisei a teoria →','jaLiTeoria()','cta')}</div>`
  }else if(!res&&refaz.lendo){
    corpo=`<div class="box"><div class="spread wrap"><span class="cap">Banco de Dúvidas · ${esc(x.assunto)}</span><small>${ESCADA[4].nome}</small></div><p class="hint">Leia a questão e a resolução com calma. Depois a resolução sai da tela e você resolve sozinho.</p><h3 class="copy">${esc(q.enunciado)}</h3>${figuraQuestao(q)}<div class="resolucao"><span class="cap">Resolução</span>${rico(x.resolucao||'Esta questão não tem resolução escrita.')}</div></div>
<div class="acoes">${btn('← Voltar ao banco','sairRefazer()')}${btn('Já li, quero tentar sozinho →','jaLiResolucao()','cta')}</div>`
  }else if(!res){
    const guiada=x.auxilio===1,dica=refaz.leu?'A resolução saiu da tela. Agora resolva sozinho.':guiada?'Leia a explicação e resolva sozinho.':'Sem consulta. Resolva sozinho.'
    corpo=`${guiada?`<div id="explicacaoDuvida">${boxExplicacao(x)}</div>`:''}<div class="box"><div class="spread wrap"><span class="cap">Banco de Dúvidas · ${esc(x.assunto)}</span><b class="clock" id="tempoDuvida">00:00</b></div><p class="hint">${dica}</p><h3 class="copy">${esc(q.enunciado)}</h3>${figuraQuestao(q)}<div id="opcoesDuvida">${q.opcoes.map((o,j)=>btn('<b class="key">'+'ABCDE'[j]+'</b><span class="optTexto">'+opcaoTexto(q,'ABCDE'[j],esc(o))+'</span>','escolherDuvida('+j+')','opt'+(refaz.pick===j?' chosen':''))).join('')}</div></div>
<div class="acoes barraFixa">${btn('← Voltar ao banco','sairRefazer()')}${btn('Não sei resolver','enviarDuvida(true,this)')}${btn('Conferir →','enviarDuvida(false,this)','cta')}</div>`
  }else{
    const certa=res.correta!=null?q.opcoes[res.correta]:null,outras=abertas().filter(i=>i.id!==x.id)
    corpo=`<div class="box resultado"><div class="spread wrap"><b class="selo ${res.acertou?'good':'bad'}">${res.acertou?'Acertou sozinho':res.nao_sei?'Ainda não sabe':'Ainda não'}</b><small>${esc(x.assunto)}</small></div><p>${res.acertou?'A questão saiu do seu Banco de Dúvidas como resolvida.':'A questão continua no seu Banco de Dúvidas. Volte nela no seu horário de estudo.'}</p>${res.acertou?'':`<p class="hint">${proximoPasso(res.antes,res.auxilio)}</p>`}<p class="copy">${esc(q.enunciado)}</p>${figuraQuestao(q)}${certa?`<div class="gabarito"><b>${'ABCDE'[res.correta]}</b><span>${esc(certa)}</span></div><div class="resolucao"><span class="cap">Resolução</span>${rico(res.resolucao)}</div>${botaoConversa(q,false)}`:''}${botaoReporte(q)}</div>
<div class="acoes">${btn('← Voltar ao banco','sairRefazer()')}${outras.length?btn('Próxima dúvida →','proximaDuvida('+outras[0].id+')','cta'):btn('Ver meu banco →','sairRefazer()','cta')}</div>`
  }
  shell('<div class="narrow">'+corpo+'</div>','Dúvidas')
  if(!res&&!refaz.lendo)relogioDuvida()
  if(!res&&x.auxilio===1)esperarExplicacao()
}

function relogioDuvida(){clearInterval(window._relDuvida);window._relDuvida=setInterval(()=>{const el=document.querySelector('#tempoDuvida');if(!el||!refaz||refaz.resultado)return clearInterval(window._relDuvida);const t=clock(Math.floor((Date.now()-refaz.t0)/1000));if(el.textContent!==t)el.textContent=t},500)}

function escolherDuvida(j){refaz.pick=j;document.querySelectorAll('#opcoesDuvida .opt').forEach((b,i)=>{b.classList.toggle('chosen',i===j);b.setAttribute('aria-pressed',String(i===j))})}

async function enviarDuvida(naoSei,b){
  if(!naoSei&&refaz.pick===null)return aviso('Escolha uma alternativa ou toque em "Não sei resolver".')
  b.disabled=true
  try{
    // Ajuda que o aluno viu nesta tentativa: o servidor só sobe a escada se ele viu a do degrau atual.
    const x=refaz.item,visto=refaz.leu?2:x.auxilio===1&&x.explicacao?.situacao==='pronta'?1:0
    const j=await chamarTreinos('/duvidas/'+x.id+'/',{pick:naoSei?null:refaz.pick,nao_sei:naoSei,segundos:Math.floor((Date.now()-refaz.t0)/1000),auxilio:visto})
    clearTimeout(window._explDuvida)
    refaz.resultado={...j,nao_sei:naoSei,antes:x.auxilio};x.situacao=j.situacao;x.tentativas++;x.auxilio=j.auxilio;x.degrau=j.degrau;if(j.situacao==='resolvida')x.resolvida_em=new Date().toISOString()
    banco.resumo=db.banco=j.resumo;telaRefazer();carregarDuvidas()
  }catch(e){aviso(e.message);b.disabled=false}
}

function sairRefazer(){if(refaz?.item?.situacao==='resolvida')selDuvida=null;refaz=null;clearInterval(window._relDuvida);clearTimeout(window._explDuvida);go(5)}

// Aviso no resultado da lista: quantas questões foram para o banco nesta entrega.
function avisoBanco(r,answers){
  if(!server)return''
  const n=r.filter((q,i)=>{const a=answers[i];return a.pick!==null?a.pick!==q.correta:a.status==='Não sei'}).length
  if(!n)return''
  return`<div class="box avisoBanco spread wrap"><div><b>${n===1?'1 questão foi':n+' questões foram'} para o seu Banco de Dúvidas</b><small>Refaça depois, sem consulta, até acertar sozinho.</small></div>${btn('Ver banco →','go(5)','flat')}</div>`
}

// Cartão do Início.
function cartaoBancoInicio(){
  const r=db.banco;if(!server||!r||!(r.duvida||r.resolvida))return''
  return`<div class="box spread wrap avisoBanco"><div><small class="cap">Banco de Dúvidas</small><h3>${r.duvida?(r.duvida===1?'1 questão em dúvida':r.duvida+' questões em dúvida'):'Nenhuma dúvida aberta'}</h3><small>${r.resolvida} recuperada${r.resolvida===1?'':'s'} até agora</small></div>${btn(r.duvida?'Refazer →':'Abrir →','go(5)','flat')}</div>`
}
// Funções chamadas pelos botões e campos das telas (dist/eventos.js)
function proximaDuvida(id){selDuvida=id;refazerDuvida(id)}
acoes({carregarDuvidas,enviarDuvida,escolherDuvida,escolherDuvidaBanco,jaLiResolucao,jaLiTeoria,pedirExplicacao,proximaDuvida,refazerDuvida,sairRefazer})
