// Método Vortte: a fila do aluno (core/fila.py, core/diagnostica.py, core/sessao.py, core/folhas.py).
// 1. Escolhe o alvo (área ou concurso). 2. Faz a diagnóstica (1 questão por nó do núcleo).
// 3. Estuda em sessões, cada uma um ciclo de 2 pomodoros (sem data): primeiro a revisão, depois o nó novo. A correção aplica a regra de falha.
let met=null,metRun=null
// Comemoração do ciclo (U24) fora do met (achado V21 da auditoria de 30/12): a consulta que troca o met não a apaga.
// Fica na Hoje até o aluno sair dela (go() limpa).
let avisoCiclo=''
// Tela Hoje (auditoria de UX de 30/12, U1): Início e Método viraram uma tela só. O nome da página é o do menu.
const PAG_HOJE='Hoje'
// Recarregar ou fechar no meio de uma folha não perde mais as respostas (auditoria de UX de 30/12, U3): elas ficam
// guardadas no aparelho a cada toque, então o navegador não pergunta mais antes de sair (era o achado Q12).

async function chamarFila(url,data){
  const r=await buscar(url,{method:data===undefined?'GET':'POST',headers:{'X-CSRFToken':token(),'Content-Type':'application/json'},body:data===undefined?undefined:JSON.stringify(data)})
  let j={};try{j=await r.json()}catch{}
  if(r.redirected){location.href='/entrar/';throw Error('Entre de novo.')}
  if(!r.ok)throw Error(j.erro||'Não deu certo agora. Tente de novo.')
  return j
}

function telaMetodo(){
  const topo=server?`<h1>Hoje</h1>${alvoDoAluno()?`<p>${esc(alvoDoAluno())}</p>`:''}`:'<h1>Método Vortte</h1><p>Seu mapa de matemática, nó por nó: diagnóstica, folhas A, B e C e revisões na hora certa.</p>'
  if(!server)return topo+'<div class="box vazio"><p>Na área do aluno, o método monta a sua fila de estudo.</p></div>'
  return topo+`<div id="metodo">${met?conteudoMetodo():'<div class="box"><span class="pulso"></span>Carregando seu mapa…</div>'}</div>`
}

// O estado novo é montado à parte e trocado de uma vez (achado Q67: no meio da consulta o estado ficava vazio).
// silencioso: a consulta de 15 s. Com folha ou prova aberta ela não mexe em nada, e sem mudança não redesenha.
async function carregarMetodo(silencioso,tentar){
  if(!server)return
  if(silencioso&&(metRun||page!==PAG_HOJE))return
  let novo
  try{
    const mapa=await chamarFila('/fila/mapa/');novo={mapa}
    if(!mapa.alvo)novo.alvos=(await chamarFila('/fila/alvos/')).alvos
    // Diagnóstica e sessão ao mesmo tempo (auditoria de UX de 30/12, U17): eram 3 pedidos em fila, agora 2 rodadas.
    else{const[dg,se]=await Promise.all([chamarFila('/fila/diagnostica/'),chamarFila('/fila/sessao/'+(tentar?'?tentar=1':''))]);novo.diag=dg.diagnostica;novo.sessao=se}
  }catch(e){if(silencioso){vigiarMetodo(true);return}novo={erro:e.message}}
  if(silencioso&&(metRun||page!==PAG_HOJE))return
  if(!novo.alvos&&met?.alvos)novo.alvos=met.alvos
  const igual=silencioso&&met&&JSON.stringify(novo)===JSON.stringify(met)
  met=novo
  if(igual){vigiarMetodo();return}
  desenharMetodo(silencioso)
}
// Redesenhar não fecha o que o aluno abriu (achado Q63): a teoria aberta e o "Trocar o alvo", com a busca digitada.
const teoriasAbertas=new Map()
function desenharMetodo(manter){const el=document.querySelector('#metodo');if(!(el&&page===PAG_HOJE)){vigiarMetodo();return}
  const det=el.querySelector('details.alvoTroca'),aberto=det?.open,troca=det?.querySelector('#selAlvo')?det.querySelector('.trocaAlvo').innerHTML:null
  const busca=el.querySelector('.trocaAlvo .buscaSelect')?.value,sel=el.querySelector('#selAlvo')?.value
  el.innerHTML=conteudoMetodo()
  if(manter){const d=el.querySelector('details.alvoTroca')
    if(d&&aberto){d.open=true
      if(troca){d.querySelector('.trocaAlvo').innerHTML=troca;const b=d.querySelector('.buscaSelect');if(b&&busca){b.value=busca;filtrarSelect('selAlvo',busca)}
        const s=d.querySelector('#selAlvo');if(s&&sel)s.value=sel}}}
  for(const[no,html]of teoriasAbertas){const perto=el.querySelector(`[data-teoria-no="${CSS.escape(no)}"]`);if(perto)perto.insertAdjacentHTML('afterend',html);else teoriasAbertas.delete(no)}
  vigiarMetodo();carregarAjuda()}
function tentarFolha(b){b.disabled=true;carregarMetodo(false,true)}
// Nó travado pedindo ajuda: as questões que o aluno errou nesse nó, cada uma com a conversa com a IA.
async function carregarAjuda(){const box=document.querySelector('#ajudaErradas'),ids=met?.sessao?.no?.erradas||[];if(!box||!ids.length)return
  try{const qs=(await chamarFila('/fila/questoes/?ids='+ids.join(','))).questoes
    box.innerHTML=qs.map((q,k)=>`<details class="box"><summary>Questão que você errou ${k+1}</summary><h3 class="copy">${esc(q.enunciado)}</h3>${figuraQuestao(q)}${botaoConversa(q,true)}</details>`).join('')}
  catch(e){box.innerHTML=`<p class="hint">${esc(e.message)}</p>`}}

// Folha ainda sendo gerada pela IA: confere de novo a cada 15 s enquanto o aluno estiver na tela.
// Folha que a IA não conseguiu preparar (parada) não precisa de consulta a cada 15 s: o aluno tem o "Tentar de novo"
// e a tela confere de novo a cada 2 minutos (achado Q68). Depois de um erro de rede, também espera mais.
// O cartão Continuar usa a mesma conta (achado V12 da auditoria de 30/12): só diz "preparando" quando a tela vai consultar.
function esperaSessao(s){const itens=[...(s?.revisao?.itens||[]),s?.no||{}]
  return{preparando:itens.some(it=>it.pronta===false&&!it.limite&&!it.parada)||(s?.preparo||s?.no?.preparo)?.preparando>0,
    parada:itens.some(it=>it.parada),limite:itens.some(it=>it.limite)}}
function vigiarMetodo(devagar){clearTimeout(window._vigiaMet);const s=met?.sessao;if(!s||page!==PAG_HOJE)return
  const{preparando,parada}=esperaSessao(s)
  if(preparando||parada)window._vigiaMet=setTimeout(()=>carregarMetodo(true),preparando&&!devagar?15000:120000)}

function conteudoMetodo(){
  if(met.erro)return`<div class="box"><p>${esc(met.erro)}</p>${btn('Tentar de novo','carregarMetodo()')}</div>`
  if(!met.mapa.alvo)return escolherAlvo()
  const aviso=avisoCiclo?`<div class="box avisoCiclo festa" role="status"><b>${esc(avisoCiclo)}</b></div>`:''
  return aviso+cartaoContinuar()+cartaoSessao()+cartaoAlvo()+extrasHoje()
}
// O que era o Início (previsão, ciclos feitos, treino livre e Banco de Dúvidas) fica embaixo da tela Hoje.
function extrasHoje(){return`${cartaoPrevisao()}<div class="box spread"><b>${cicloFeitos()}</b>${btn('Treino livre →','go(2)','flat')}</div>${cartaoBancoInicio()}`}

// Próximo passo da sessão, na ordem do Método: revisão (pomodoro 1) antes do nó novo (pomodoro 2). Uma revisão
// que a IA ainda prepara não segura a folha nova que já está pronta. Sem nada pronto, devolve null.
function proximoPassoSessao(s){if(!s||s.falta)return null
  const its=s.revisao?.itens||[],k=its.findIndex(it=>it.pronta),no=s.no||{}
  if(k>=0){const it=its[k];return{tipo:'revisao',k,acao:'fazerRevisao('+k+')',pomodoro:1,nome:`${(n=>n.startsWith('RX')?n:n.toLowerCase())(NOMES_REV[it.tipo]||'revisão')} de ${it.tipo==='R_nivel'?'nível '+it.nivel:nomeNo(it.no)}`}}
  if(no.tipo==='folha'&&no.pronta)return{tipo:'folha',acao:'fazerFolha()',pomodoro:2,nome:'folha nova de '+nomeNo(no.no)}
  if(no.tipo==='teste_entrada')return{tipo:'prova',acao:`iniciarProva('entrada',${+no.nivel},this)`,pomodoro:2,nome:'teste de entrada do nível '+no.nivel}
  if(no.tipo==='teste_nivel')return{tipo:'prova',acao:`iniciarProva('nivel',${+no.nivel},this)`,pomodoro:2,nome:'teste do nível '+no.nivel}
  if(!its.length&&['feito','espera','fim','ajuda'].includes(no.tipo||'fim'))return{tipo:'fechar',acao:'concluirSessao(this,1)',pomodoro:0,nome:'fechar o ciclo'}
  return null}
function resumoSessao(s){const its=s.revisao?.itens||[],no=s.no||{},p=[]
  if(its.length)p.push(its.length===1?'1 revisão':its.length+' revisões')
  if(no.tipo==='folha')p.push('1 folha nova');else if(no.tipo==='teste_nivel'||no.tipo==='teste_entrada')p.push(no.tipo==='teste_nivel'?'o teste do nível '+no.nivel:'o teste de entrada do nível '+no.nivel);else if(no.tipo==='desvio')p.push('1 reforço e a folha do nó')
  return p.length?'Hoje: '+p.join(' e '):'Você fez tudo desta sessão'}
// Botão Continuar (auditoria de UX de 30/12, U1): abre direto o próximo passo, sem o aluno escolher por onde começar.
function cartaoContinuar(){const s=met.sessao
  if(!s||s.falta||(s.no&&s.no.tipo==='simulado'))return''
  const p=proximoPassoSessao(s)
  const corpo=p?(p.tipo==='fechar'?perguntaFechar(1):`<p>Pomodoro ${p.pomodoro} · Agora: ${esc(p.nome)}.</p>${btn('Continuar →',p.acao,'cta full')}`):semPassoPronto(s)
  return`<div class="box dark continuar"><b class="tag" style="color:#18212b">SESSÃO ${s.sessao}</b><h2>${resumoSessao(s)}</h2>${corpo}</div>`}

// Nada pronto para fazer (achado V12 da auditoria de 30/12): o cartão diz o motivo de verdade. Folha que a IA não
// conseguiu preparar traz o "Tentar de novo" aqui mesmo; folha no limite do dia fica para amanhã e o ciclo pode fechar.
function semPassoPronto(s){const e=esperaSessao(s)
  if(e.parada)return`<p>A IA não conseguiu preparar o que vem agora.</p>${btn('Tentar de novo','tentarFolha(this)','cta full')}`
  if(e.preparando)return`<p class="hint"><span class="pulso"></span>A IA está preparando o que vem agora. Esta tela se atualiza sozinha.</p>`
  if(e.limite)return`<p>Você chegou ao limite de folhas novas de hoje. O que falta desta sessão fica para amanhã.</p>${perguntaFechar(1)}`
  return`<p class="hint">Nada pronto para agora.</p>${btn('Atualizar','carregarMetodo()','flat')}`}
function opcoesAlvos(){return met.alvos.map(a=>`<option value="${esc(a.id)}" data-busca="${esc(semAcento(a.nome+' '+a.descricao))}">${esc(a.tipo==='area'?'Área · '+a.nome+' ('+a.descricao+')':a.nome)}</option>`).join('')}
function escolherAlvo(){
  return`<div class="box"><h2>Qual é o seu alvo?</h2><p>Antes do edital, escolha a área: ela junta os editais parecidos. Quando o edital sair, troque para o concurso. O que você já estudou continua valendo.</p>
  ${campoBusca('selAlvo','Digite o órgão, o cargo ou a banca')}<select id="selAlvo" aria-label="Alvo">${opcoesAlvos()}</select>${btn('Montar meu mapa','salvarAlvo(this)','cta full')}</div>`
}
async function trocarAlvo(b){if(!met.alvos)met.alvos=(await chamarFila('/fila/alvos/')).alvos;const d=b.closest('details');d.querySelector('.trocaAlvo').innerHTML=`${campoBusca('selAlvo','Digite o órgão, o cargo ou a banca')}<select id="selAlvo" aria-label="Alvo">${opcoesAlvos()}</select>${btn('Trocar o alvo','salvarAlvo(this)','cta')}`}
// Trocar o alvo muda também o concurso do cadastro (core/fila.py): relê /dados/ para o topo da Hoje, o Perfil e o treino
// "do meu alvo" saírem com o alvo novo (achado V11 da auditoria de 30/12), e redesenha a tela inteira.
async function salvarAlvo(b){const v=document.querySelector('#selAlvo')?.value;if(!v)return;b.disabled=true
  try{await chamarFila('/fila/mapa/',{alvo:v})}catch(e){aviso(e.message);b.disabled=false;return}
  met=null
  try{const t=db.trains,d=await chamarTreinos('/dados/');db=d;db.treinos=semExcluidos(d.treinos);db.trains=t}catch{}
  go(6)}

function cartaoAlvo(){
  const m=met.mapa,c=m.contagem||{}
  return`<div class="box"><small>${esc(m.alvo.tipo_nome.toUpperCase())}</small><h3>${esc(m.alvo.nome)}</h3>
  ${barraMapa(m,c)}
  ${c.dominado&&m.selos?`<details class="saibaMais"><summary>O que conta como dominado</summary>${textoSelos(m.selos,c.dominado)}</details>`:''}
  <details class="alvoTroca"><summary>Trocar o alvo</summary><p class="hint">O progresso dos nós fica, só muda a lista de nós.</p><div class="trocaAlvo">${btn('Ver os alvos','trocarAlvo(this)','flat')}</div></details></div>`
}

// Topo do mapa (auditoria de UX de 30/12, U21): uma barra de progresso e uma linha, no lugar de 4 números.
function barraMapa(m,c){const dom=c.dominado||0,tot=m.total||0,pc=tot?Math.round(100*dom/tot):0,resto=[c.andamento?`${c.andamento} em andamento`:'',c.travado?`Travados: precisam de ajuda (${c.travado})`:''].filter(Boolean).join(' · ')
  return`<div class="barraMapa"><div class="spread"><b>${dom} de ${tot} nós dominados</b>${m.nivel_atual?`<span>Nível ${m.nivel_atual}</span>`:''}</div><div class="bar" role="progressbar" aria-valuenow="${pc}" aria-valuemin="0" aria-valuemax="100" aria-label="Nós dominados"><i style="width:${pc}%"></i></div>${resto?`<small>${resto}</small>`:''}</div>`}
// Selos do domínio (César, 29/12): quanta prova há de que o aluno domina cada nó.
function textoSelos(sl,total){if(!sl||!total)return''
  const p=[sl.fixado?`${sl.fixado} fixado${sl.fixado>1?'s':''}`:'',sl.comprovado?`${sl.comprovado} comprovado${sl.comprovado>1?'s':''}`:'',sl.diagnostica?`${sl.diagnostica} na diagnóstica`:''].filter(Boolean)
  return`<p class="hint selos">Dos ${total} dominados: ${p.join(', ')}. <b>Na diagnóstica</b> é o que você acertou uma vez na prova; <b>comprovado</b>, numa folha ou teste completo; <b>fixado</b>, depois da 4ª revisão.</p>`}

// Teoria do nó (core/teoria.py): texto curto que a equipe conferiu. Abre logo abaixo de onde foi pedida e não gasta o tempo de nenhuma folha.
async function verTeoria(no,b){const perto=b.closest('.itemFila,.box')||b,ja=perto.nextElementSibling
  if(ja&&ja.classList.contains('teoriaNo')){ja.remove();teoriasAbertas.delete(no);return}
  b.disabled=true
  try{const j=await chamarFila('/fila/teoria/'+encodeURIComponent(no)+'/')
    const html=`<div class="box teoriaNo" data-teoria="${esc(no)}"><div class="spread wrap"><small class="cap">TEORIA</small>${btn('Fechar a teoria','fecharTeoria(this)','flat')}</div><h3>${esc(j.nome)}</h3>${j.existe?rico(j.texto):'<p>Este nó ainda não tem teoria.</p>'}</div>`
    perto.insertAdjacentHTML('afterend',html);if(perto.dataset.teoriaNo)teoriasAbertas.set(no,html)}
  catch(e){aviso(e.message)}finally{b.disabled=false}}
function fecharTeoria(b){const t=b.closest('.teoriaNo');if(t){teoriasAbertas.delete(t.dataset.teoria);t.remove()}}
const botaoTeoria=(no,rot='Ver a teoria')=>btn(rot,`verTeoria('${esc(no)}',this)`,'flat')
// Pode errar até quantas questões na folha de n questões, com a meta de 90% arredondada para cima (core/sessao.py).
const podeErrar=n=>n-Math.ceil(0.9*n-1e-9)
const porQue=it=>it&&it.por_que?`<small class="porQue">Por que agora: ${esc(it.por_que)}</small>`:''

const NOMES_REV={M:'Mini-folha',V:'Folha de velocidade',RX:'RX: Reforço',RX_proprio:'RX: Reforço do nó',R:'Revisão',R_nivel:'Revisão do nível'}
// Nome próprio do Método com o nome comum do lado (auditoria de UX de 30/12, U5; César: "a nomenclatura própria com
// 2 pontos e aí a nomenclatura que você sugeriu"). Só o rótulo muda; o código do nó (N01) sai da tela do aluno.
const NOME_FOLHA={A:'Folha A: Base',B:'Folha B: Pegadinhas',C:'Folha C: Cara de prova'}
const NOME_VERSAO={P1:'P1: Nova tentativa',P2:'P2: Nova tentativa',P3:'P3: Sob medida'}
const nomeFolha=f=>NOME_FOLHA[f]||('Folha '+f)
const nomeVersao=v=>!v||v==='original'?'':(NOME_VERSAO[v]||v)
// Nome do nó: do mapa do alvo ou do próprio item da sessão, que o servidor manda com o nome (achado V20 da auditoria
// de 30/12: revisão de nó que ficou fora do alvo mostrava o código). A tela nunca mostra o código do nó.
function nomesDaSessao(){const s=met?.sessao,n={};if(!s)return n
  for(const it of[...(s.revisao?.itens||[]),s.no||{}]){if(it.no&&it.nome&&it.tipo!=='simulado')n[it.no]=it.nome;if(it.desvio_no&&it.desvio_nome)n[it.desvio_no]=it.desvio_nome;
    (it.nos||[]).forEach((x,k)=>{if((it.nomes||[])[k])n[x]=it.nomes[k]})}
  return n}
function nomeNo(id,it){return(met?.mapa?.nos||[]).find(n=>n.id===id)?.nome||(it&&it.no===id&&it.nome)||nomesDaSessao()[id]||'um nó já estudado'}
function situacaoFolha(it){return it.limite?'<small>Você chegou ao limite de folhas novas de hoje. Esta folha fica para amanhã.</small>':it.parada?`<small>A IA não conseguiu preparar esta folha agora.</small>${btn('Tentar de novo','tentarFolha(this)','flat')}`:it.pronta===false?'<small><span class="pulso"></span>A IA está preparando esta folha. Ela aparece aqui sozinha.</small>':''}

// Andamento das questões de uma prova (diagnóstica, teste de entrada ou de nível) que a IA ainda prepara, vindo do servidor.
function textoPreparo(p,tag){if(!p||!p.pedida)return''
  let t
  if(p.preparando>0)t=`<span class="pulso"></span>A IA está preparando as questões: ${p.prontos} de ${p.total} nós prontos. Pode fechar o app: a preparação continua e esta tela se atualiza sozinha.${p.teto?' Você chegou ao limite de uso da IA de hoje, então o resto fica pronto amanhã.':''}`
  else if(p.prontos<p.total)t=`Faltam as questões de ${p.total-p.prontos} nó(s). Toque em Começar para a IA preparar.`
  else t='As questões estão prontas. Pode começar.'
  return`<${tag}>${t}</${tag}>`}

function cartaoSessao(){
  const s=met.sessao,d=met.diag
  if(s.falta==='diagnostica'){
    return`<div class="box dark"><b class="tag" style="color:#18212b">PROVA DIAGNÓSTICA</b><h2>Comece pela diagnóstica</h2><p>${(met.mapa.nos||[]).filter(n=>n.camada===1).length} questões, uma por nó do núcleo, cerca de 2 pomodoros, em 2 partes com uma pausa de 5 min no meio. Responda no tempo de cada questão: o que você acertar fica dominado, e o que errar entra na sua fila.</p><p class="hint">Pode parar quando quiser: a diagnóstica continua de onde parou.</p>${textoPreparo(s.preparo,'p')}${btn('Começar a diagnóstica',"iniciarProva('inicial',null,this)",'cta')}</div>`
  }
  if(s.falta==='terminar_prova'){
    const p=s.prova,nome=p.tipo==='inicial'?'a diagnóstica':p.tipo==='entrada'?'o teste de entrada do nível '+p.nivel:p.tipo==='simulado'?'o simulado':'o teste do nível '+p.nivel
    return`<div class="box dark"><h2>Termine ${nome}</h2><p>${d?`${d.respondidas} de ${d.total} respondidas.`:''}</p>${btn('Continuar','continuarProva()','cta')}</div>`
  }
  const lentosD=(d?.resultado?.lentos||[]).length
  const ult=d&&d.situacao==='concluida'&&d.tipo==='inicial'&&s.sessao===1?`<div class="box"><small>DIAGNÓSTICA</small><p>${d.resultado.dominados.length} nós dominados e ${d.resultado.fila.length} na fila${lentosD?`, ${lentosD} deles você acertou fora do tempo`:''}. Você começa no nível ${d.resultado.nivel_inicio??'–'}.</p>${btn('Ver o seu raio-x','abrirRaioX(this)','cta')}</div>`:''
  const rev=s.revisao||{itens:[]}
  const revHtml=rev.itens.length?rev.itens.map((it,k)=>`<div class="itemFila"><div><b>${NOMES_REV[it.tipo]||it.tipo}${it.revisao&&it.tipo!=='M'&&it.tipo!=='V'?' '+esc(it.revisao):''}</b><small>${it.tipo==='R_nivel'?'Nível '+it.nivel+' · '+it.nos.length+' nós':esc(nomeNo(it.no))} · ${Math.ceil((it.tempo||0)/60)} min</small>${porQue(it)}${situacaoFolha(it)}</div>${it.pronta?btn('Fazer','fazerRevisao('+k+')','flat'):''}</div>`).join('')+(rev.ficam_para_depois?`<p class="hint">${rev.ficam_para_depois} revisão(ões) ficam para a próxima sessão.</p>`:''):'<p class="hint">Nenhuma revisão neste ciclo.</p>'
  if(s.no&&s.no.tipo==='simulado')return ult+cartaoSimulado(s)
  return ult+`<div class="box"><div class="spread"><h2>Sessão ${s.sessao}</h2><small>1 ciclo: 2 pomodoros de 25 min</small></div>
  <h3>Pomodoro 1 · Revisão</h3>${revHtml}
  <h3>Pomodoro 2 · Nó novo</h3>${cartaoNo(s.no)}
  ${btn('Terminei os 2 pomodoros','concluirSessao(this)','cta full')}<p class="hint">A sessão conta quando você termina o ciclo depois de entregar alguma folha ou revisão dele. Dá para emendar outro ciclo logo depois ou parar uns dias: as revisões contam por ciclo, não por data.</p></div>`
}

// Simulado (core/simulado.py): ocupa a sessão inteira; as revisões do ciclo ficam para o seguinte.
function cartaoSimulado(s){const no=s.no,ce=no.certo_errado,rev=s.revisao||{}
  const como=ce?`${no.questoes} itens de Certo ou Errado, como a ${esc(no.banca)} cobra: um errado anula um certo, e em branco não conta`:`${no.questoes} questões${no.banca?' com a cara da '+esc(no.banca):''}`
  const quando=no.escopo==='camada1'?'Você fechou o núcleo. Este simulado mistura os assuntos que mais caem na sua prova, para ver como você está no meio do caminho.':'Você fechou o mapa do seu alvo. Este simulado tem a cara da sua prova e mostra se você está pronto.'
  return`<div class="box dark"><b class="tag" style="color:#18212b">SESSÃO ${s.sessao} · SIMULADO</b><h2>${esc(no.nome)}</h2><p>${quando}</p><p>${como}. ${Math.ceil(no.tempo/60)} min no total, meta ${Math.round(no.meta*100)}%.</p>${situacaoFolha(no)}${no.pronta?btn('Fazer o simulado',"iniciarProva('simulado',null,this)",'cta'):''}<p class="hint">Este ciclo é só o simulado${rev.ficam_para_depois?`: ${rev.ficam_para_depois} revisão(ões) ficam para o próximo`:''}. Os nós que você errar voltam como RX: Reforço.</p></div>
  <div class="box">${btn('Terminei os 2 pomodoros','concluirSessao(this)','cta full')}</div>`}
function fimDoMapa(no){const sm=no.simulado
  if(!sm)return'<p>Você terminou todos os nós do seu mapa. Siga nas revisões.</p>'
  const nota=Math.round((sm.nota||0)*100)
  if(sm.passou)return`<p>Simulado final${sm.versao>1?' '+sm.versao:''} feito: ${nota}%, meta ${Math.round(sm.meta*100)}%. Você está pronto para a prova. Siga nas revisões para não perder o que já domina.</p>`
  return`<p>Simulado final${sm.versao>1?' '+sm.versao:''}: ${nota}%, meta ${Math.round(sm.meta*100)}%. ${sm.revisoes_extras?'Faça as RX: Reforço dos nós que você errou. Depois delas vem':'Na próxima sessão vem'} o simulado ${sm.versao+1}, com questões novas.</p>`}
function cartaoNo(no){
  if(!no)return''
  if(no.tipo==='folha'){const v=nomeVersao(no.versao)?' · '+nomeVersao(no.versao):''
    return`<div class="itemFila" data-teoria-no="${esc(no.no)}"><div><b>${esc(nomeNo(no.no))}</b><small>${esc(nomeFolha(no.folha))}${esc(v)} · ${no.questoes} questões · 25 min · pode errar até ${podeErrar(no.questoes)}</small>${porQue(no)}${situacaoFolha(no)}</div><div class="acoesItem">${no.teoria?botaoTeoria(no.no,no.folha==='A'?'Ver a teoria antes':'Ver a teoria'):''}${no.pronta?btn('Fazer','fazerFolha(this)','flat'):''}</div></div>`}
  // Desvio da 2ª falha na revisão acima: a P2 só abre depois dele (achado N4 da auditoria de 28/12, noite).
  if(no.tipo==='desvio'){const d=NOMES_REV[no.desvio]||'revisão',lento=String(no.motivo||'').startsWith('lento'),depois=no.versao==='original'?'a '+nomeFolha(no.folha):'a '+nomeVersao(no.versao)
    return`<div class="itemFila" data-teoria-no="${esc(no.no)}"><div><b>${esc(nomeNo(no.no))}</b><small>${esc(nomeFolha(no.folha))}${no.versao==='original'?'':' · '+esc(nomeVersao(no.versao))} · ${no.questoes} questões · 25 min</small><small>${lento?'Você acertou este nó na prova, mas passou do tempo. ':''}Primeiro faça a ${esc(d.startsWith('RX')?d:d.toLowerCase())}${no.desvio_no&&no.desvio_no!==no.no?' de '+esc(nomeNo(no.desvio_no)):''} no pomodoro 1. Depois ${esc(depois)} aparece aqui.</small></div>${no.teoria?`<div class="acoesItem">${botaoTeoria(no.no)}</div>`:''}</div>`}
  if(no.tipo==='teste_entrada')return`<div class="itemFila"><div><b>Teste de entrada do nível ${no.nivel}</b><small>2 questões por nó. O que você acertar já entra dominado.</small>${textoPreparo(no.preparo,'small')}</div>${btn('Fazer',"iniciarProva('entrada',"+no.nivel+",this)",'flat')}</div>`
  if(no.tipo==='teste_nivel')return`<div class="itemFila"><div><b>Teste do nível ${no.nivel}</b><small>${no.questoes} questões misturadas · ${Math.ceil(no.tempo/60)} min · pode errar até ${podeErrar(no.questoes)}</small>${porQue(no)}${textoPreparo(no.preparo,'small')}</div>${btn('Fazer',"iniciarProva('nivel',"+no.nivel+",this)",'flat')}</div>`
  if(no.tipo==='ajuda')return`<p>Você travou em ${no.nos.map(x=>esc(nomeNo(x))).join(', ')}. Abra a conversa com a IA numa questão que errou desse nó, ou fale com o seu tutor. Na próxima sessão o nó volta com uma folha nova, feita para os seus erros.</p>${(no.erradas||[]).length?'<div id="ajudaErradas"><p class="hint"><span class="pulso"></span>Carregando as questões que você errou…</div>':'<p class="hint">As questões que você errou nas folhas deste nó aparecem aqui, com a conversa.</p>'}`
  if(no.tipo==='feito')return`<p>Você já fez a folha de nó novo desta sessão. Termine o ciclo com "Terminei os 2 pomodoros" e, se quiser, comece outro na hora.</p>`
  if(no.tipo==='espera')return`<p class="hint">Os nós que faltam dependem de ${no.nos.map(x=>esc(nomeNo(x))).join(', ')}, que esperam uma revisão. Faça as revisões do pomodoro 1 para seguir.</p>`
  return fimDoMapa(no)
}

// Depois de um ciclo, o Início e o Perfil mostram a previsão nova sem recarregar a página.
async function atualizarPrevisao(){try{const d=await chamarTreinos('/dados/');db.previsao=d.previsao;db.metodo=d.metodo}catch{}}
// semPergunta: vindo do Continuar ou da ficha (tudo entregue), o toque já é a decisão (auditoria de UX de 30/12, U10).
async function concluirSessao(b,semPergunta){if(!semPergunta&&!confirm('Terminou os 2 pomodoros desta sessão?'))return;b.disabled=true
  try{const n=met.sessao?.sessao,j=await chamarFila('/fila/sessao/',{acao:'concluir'});met.sessao=j.sessao;met.mapa=await chamarFila('/fila/mapa/')
    await atualizarPrevisao()
    // Comemoração (auditoria de UX de 30/12, U24): conta ciclos dos últimos 7 dias, nunca dias seguidos.
    const sem=db.metodo?.ciclos_7dias
    const texto=`${n?'Ciclo '+n:'Ciclo'} feito!${sem?` ${sem} ${sem===1?'ciclo':'ciclos'} nos últimos 7 dias.`:''} Quer emendar outro? É só tocar em Continuar.`
    if(!(document.querySelector('#metodo')&&page===PAG_HOJE))go(6)
    avisoCiclo=texto;desenharMetodo()
    }catch(e){aviso(e.message);b.disabled=false}}

// Provas: diagnóstica inicial, teste de entrada e teste de nível. Cada resposta vai na hora para o servidor.
// Questões ainda na fila da IA: quem guarda o andamento é o servidor (preparo), então ele aparece de novo ao voltar ao app.
async function iniciarProva(tipo,nivel,b){b.disabled=true
  try{const j=await chamarFila('/fila/diagnostica/',{acao:'iniciar',tipo,nivel});met.diag=j.diagnostica;continuarProva()}
  catch(e){if(!e.message.includes('preparadas'))aviso(e.message);await carregarMetodo()}}
async function continuarProva(){
  const d=met.diag;if(!d||d.situacao!=='andamento'){await carregarMetodo();return}
  const p=d.pendentes[0]
  if(!p.questao){aviso('A questão deste nó ainda está sendo preparada. Tente daqui a pouco.');return}
  let j
  // Rede caindo: a resposta anterior já está gravada no servidor; a tela avisa e deixa tentar de novo (achado Q69).
  try{j=await chamarFila('/fila/questoes/?ids='+p.questao)}
  catch(e){metRun=null;shell(`<div class="narrow"><div class="box"><p>${esc(e.message)}</p><p class="hint">O que você já respondeu está guardado.</p><div class="acoes">${btn('Sair','go(6)')}${btn('Tentar de novo','continuarProva()','cta')}</div></div></div>`,PAG_HOJE);return}
  const qs=j.questoes
  // O tempo da questão conta desde a primeira vez que ela abriu (achado Q11): o relógio continua de onde estava.
  const dec=Number((j.decorrido||{})[p.questao])||0
  metRun={tipo:'prova',p,q:qs[0],pick:null,inicio:Date.now()-dec*1000};telaQuestaoProva()
}
function telaQuestaoProva(){const r=metRun,d=met.diag,sim=d.tipo==='simulado',nome=d.tipo==='inicial'?'Diagnóstica':d.tipo==='entrada'?'Teste de entrada · nível '+d.nivel:sim?d.nome:'Teste do nível '+d.nivel
  // No simulado o relógio é o da prova inteira (o que já foi usado mais esta questão).
  r.base=sim?(d.usado||0):0;r.limRel=sim?d.limite:r.p.tempo
  shell(`<div class="narrow"><div class="spread wrap"><b>${esc(nome)}</b><span class="relogioCaixa"><b class="clock" id="relogioFila" role="timer" aria-label="Tempo que falta"></b></span></div><div class="box"><span class="cap">${partesDiag(d)}Questão ${d.respondidas+1} de ${d.total}</span><div class="bar"><i style="width:${100*(d.respondidas+1)/d.total}%"></i></div>${animoDiag(d)}${corpoQuestao(r.q,r.pick,'escolherProva')}</div><div class="acoes barraFixa">${btn('Sair','go(6)')}${btn('Responder →','responderProva(this)','cta')}</div></div>`,PAG_HOJE);relogio()}
function escolherProva(j){metRun.pick=j;document.querySelectorAll('.opt').forEach((o,k)=>{o.classList.toggle('chosen',k===j);o.setAttribute('aria-pressed',String(k===j))})}
async function responderProva(b){const r=metRun;if(r.pick===null&&!confirm(met.diag.certo_errado?'Deixar em branco? Em branco não ganha nem perde ponto.':'Passar sem responder? Conta como erro.'))return;b.disabled=true
  try{const j=await chamarFila('/fila/diagnostica/',{indice:r.p.indice,alternativa_indice:r.pick,segundos:Math.round((Date.now()-r.inicio)/1000)});met.diag=j.diagnostica
    if(met.diag.situacao==='concluida'){metRun=null;fimProva()}else if(met.diag.tipo==='inicial'&&met.diag.respondidas===metadeDiag(met.diag)){metRun=null;telaPausaDiag()}else continuarProva()}catch(e){aviso(e.message);b.disabled=false}}
// Diagnóstica com respiro (auditoria de UX de 30/12, U16): as mesmas questões, mostradas em 2 partes com uma pausa de
// 5 min no meio, que dá para pular, e uma frase curta a cada 10 respostas. Regra das questões não muda.
const metadeDiag=d=>Math.ceil((d.total||0)/2)
function partesDiag(d){if(d.tipo!=='inicial'||d.total<10)return'';return`Parte ${d.respondidas<metadeDiag(d)?1:2} de 2 · `}
const ANIMO={10:'10 respondidas. Bom ritmo.',20:'20 respondidas. Falta pouco para a pausa.',30:'30 respondidas. Reta final.',40:'40 respondidas. Só mais algumas.'}
function animoDiag(d){return d.tipo==='inicial'&&ANIMO[d.respondidas]?`<p class="hint animo">${ANIMO[d.respondidas]}</p>`:''}
function telaPausaDiag(){fimPausa=Date.now()+300000
  shell(`<div class="narrow"><div class="box dark pausa"><b class="tag" style="color:#18212b">DIAGNÓSTICA · PARTE 1 FEITA</b><h2>Pausa de 5 min</h2><p class="clock relogioPausa" id="relogioPausa" role="timer" aria-live="off">05:00</p><p id="textoPausa">Metade feita. Levante, beba água e volte para a parte 2. Se precisar parar agora, ela continua de onde parou.</p>${btn('Começar a parte 2 →','continuarProva()','cta')}${btn('Parar por agora','go(6)','flat')}</div></div>`,PAG_HOJE)
  clearInterval(window._relPausa);window._relPausa=setInterval(()=>{const el=document.querySelector('#relogioPausa');if(!el){clearInterval(window._relPausa);return}
    const falta=Math.max(0,Math.round((fimPausa-Date.now())/1000));el.textContent=clock(falta)
    if(!falta){clearInterval(window._relPausa);const t=document.querySelector('#textoPausa');if(t)t.textContent='Pausa feita. Quando quiser, comece a parte 2.'}},500)}
function fimProva(){const d=met.diag,r=d.resultado||{}
  if(d.tipo==='simulado')return fimSimulado()
  const lentos=(r.lentos||[]).length
  let txt=d.tipo==='nivel'?(r.passou?`Nível ${d.nivel} fechado: ${r.certas} de ${r.total}.`
      :lentos?`Você bateu os acertos (${r.certas} de ${r.total}), mas o tempo estourou. Só ${lentos===1?'o nó em que você passou do tempo volta':'os '+lentos+' nós em que você passou do tempo voltam'} pela Folha C: Cara de prova, com um treino de velocidade antes.${(r.errados||[]).length?' Os que você errou também voltam pela C.':''}`
      :`Ainda não: ${r.certas} de ${r.total}${r.tempo>r.limite?' e o tempo estourou':''}. Os nós que você errou voltam pela Folha C: Cara de prova.`)
    :`${r.dominados.length} nó(s) dominado(s) e ${r.fila.length} na fila.${lentos?` ${lentos===1?'Um deles você acertou':lentos+' deles você acertou'} fora do tempo: quando chegar a vez, ${lentos===1?'ele começa':'eles começam'} pela Folha C: Cara de prova, com um treino de velocidade antes.`:''}${d.tipo==='inicial'?` Você começa no nível ${r.nivel_inicio??'–'}.`:''}`
  shell(`<div class="narrow"><div class="box dark${d.tipo==='nivel'&&r.passou?' festa':''}"><h2>${d.tipo==='nivel'&&r.passou?'Nível '+d.nivel+' fechado!':'Prova entregue'}</h2><p>${txt}</p>${d.tipo==='inicial'?btn('Ver o seu raio-x','abrirRaioX(this)','cta'):''}${btn('Ver a próxima sessão','go(6)',d.tipo==='inicial'?'flat':'cta')}</div></div>`,PAG_HOJE)}

// Resultado do simulado: nota contra a meta, tempo, acerto por nível e cada questão com a resolução e o erro em que caiu.
async function fimSimulado(){const d=met.diag,r=d.resultado||{},g=d.gabarito||[],ce=d.certo_errado
  let qs=[];try{qs=g.length?(await chamarFila('/fila/questoes/?ids='+g.map(x=>x.questao).join(','))).questoes:[]}catch{}
  const porId=Object.fromEntries(qs.map(q=>[q.id,q])),letras=ce?'CE':'ABCDE',nota=Math.round((r.nota||0)*100)
  const titulo=r.passou?(d.escopo==='final'?'Você está pronto para a prova':'Núcleo em dia'):'Ainda não foi desta vez'
  const porque=r.passou?'':r.tempo>r.limite&&nota>=Math.round(r.meta*100)?'A nota bateu a meta, mas o tempo estourou.':`Faltaram ${Math.max(0,r.meta_pontos-r.pontos)} ponto(s) para a meta.`
  const depois=r.revisoes_extras&&r.revisoes_extras.length?`${r.revisoes_extras.length} nó(s) voltam como RX: Reforço nas próximas sessões.`:''
  const prox=!r.passou&&d.escopo==='final'?' Depois das RX: Reforço vem um simulado novo.':''
  const niveis=(r.por_nivel||[]).map(n=>`<div class="itemFila"><div><b>Nível ${n.nivel}${n.nome?' · '+esc(n.nome):''}</b></div><span>${n.certas}/${n.total}</span></div>`).join('')
  const lista=g.map((x,k)=>{const q=porId[x.questao];if(!q)return''
    const marca=x.branco?' · em branco':x.marcada!==null&&x.marcada!==undefined?' · você marcou '+letras[x.marcada]:''
    return`<details class="box"><summary>${x.certo?'<span class="good">✓</span>':'<span class="bad">✗</span>'} Questão ${k+1} · certa ${letras[x.correta]??'–'}${marca}</summary><h3 class="copy">${esc(q.enunciado)}</h3>${x.erro?`<p class="hint">Erro em que você caiu: ${esc(x.erro)}</p>`:''}<div class="resolucao">${rico(x.resolucao)}</div>${botaoConversa(q,!x.certo)}${botaoReporte(q)}</details>`}).join('')
  shell(`<div class="narrow"><div class="box dark"><h2>${titulo}</h2><p>${esc(d.nome)}: ${nota}%, meta ${Math.round((r.meta||0.8)*100)}%. ${porque} ${depois}${prox}</p>${btn('Ver a próxima sessão','go(6)','cta')}</div>
  <div class="kpis">${kpi('Nota',nota+'%',ce?`${r.certas} certos, ${r.erradas} errados, ${r.brancos} em branco`:`${r.certas} de ${r.total}`)}${kpi('Tempo',clock(r.tempo||0),'limite '+clock(r.limite||0))}</div>
  ${niveis?`<div class="box"><h3>Acerto por nível</h3>${niveis}</div>`:''}${lista}</div>`,PAG_HOJE)}

// Folhas e revisões: o aluno responde tudo e entrega; a correção aplica a regra de falha.
// O servidor guarda as questões que entregou e a hora de abrir: a correção vale só para elas e o tempo é medido lá.
// Dois toques em "Fazer" abriam a folha duas vezes (achado Q70): enquanto uma abre, outro toque não faz nada.
let abrindoFolha=false
async function abrirFolha(item,ids,limite,modo){
  if(abrindoFolha)return;abrindoFolha=true
  let j;try{j=await chamarFila('/fila/sessao/',modo==='folha'?{acao:'abrir',modo,no:item.no}:{acao:'abrir',modo,item})}catch(e){aviso(e.message);return}finally{abrindoFolha=false}
  const qs=j.questoes
  // Reabrir a mesma folha continua o relógio da primeira abertura (achado N5): o servidor diz quanto já passou.
  metRun={tipo:'folha',modo,item,qs,i:0,picks:qs.map(()=>null),segs:qs.map(()=>0),inicio:Date.now(),t0:Date.now(),limite,base:j.decorrido||0}
  // As respostas marcadas voltam (auditoria de UX de 30/12, U3): mesma folha = mesmas questões, na mesma ordem.
  const salvo=lerLocal(chaveFolha(qs),null)
  if(salvo&&Array.isArray(salvo.picks)&&salvo.picks.length===qs.length&&Array.isArray(salvo.segs)&&salvo.segs.length===qs.length){
    metRun.picks=salvo.picks.map(p=>Number.isInteger(p)&&p>=0&&p<5?p:null);metRun.segs=salvo.segs.map(x=>+x||0);metRun.i=Math.min(Math.max(0,salvo.i|0),qs.length-1)}
  telaQuestaoFolha()}
// Andamento da folha no aparelho (auditoria de UX de 30/12, U3): a cada toque fica guardado. Sair, trocar de app ou o
// celular recarregar a página não perde nada; some quando a folha é entregue ou ao sair da conta (chave vortte3-).
const chaveFolha=qs=>key+'folha:'+qs.map(q=>q.id).join(',')
function guardarFolha(){const r=metRun;if(r?.tipo!=='folha')return;gravarLocal(chaveFolha(r.qs),JSON.stringify({i:r.i,picks:r.picks,segs:r.segs.map(x=>Math.round(x))}))}
function largarFolha(){if(metRun?.tipo!=='folha')return;marcarTempo();guardarFolha()}
document.addEventListener('visibilitychange',()=>{if(document.hidden)largarFolha()})
window.addEventListener('pagehide',largarFolha)
// As questões do aluno não trazem gabarito nem id de alternativa: a resposta vai pela posição (alternativa_indice).
function fazerFolha(){const no=met.sessao.no;abrirFolha(no,no.ids,1500,'folha')}
function fazerRevisao(k){const it=met.sessao.revisao.itens[k];abrirFolha(it,it.ids,Math.round(it.tempo||1500),'revisao')}
function nomeItem(it){return it.tipo==='folha'?`${nomeNo(it.no,it)} · ${nomeFolha(it.folha)}${nomeVersao(it.versao)?' · '+nomeVersao(it.versao):''}`:`${NOMES_REV[it.tipo]||it.tipo}${it.no?' · '+nomeNo(it.no,it):' · nível '+it.nivel}`}
function telaQuestaoFolha(){const r=metRun,q=r.qs[r.i],n=r.qs.length
  shell(`<div class="narrow"><div class="spread wrap"><b><small class="pomodoroRot">Pomodoro ${r.modo==='folha'?'2 · Nó novo':'1 · Revisão'}</small>${esc(nomeItem(r.item))}</b><span class="relogioCaixa"><b class="clock" id="relogioFila" role="timer" aria-label="Tempo que falta"></b></span></div><div class="box"><span class="cap">Questão ${r.i+1} de ${n}</span><div class="bar"><i style="width:${100*(r.i+1)/n}%"></i></div>${corpoQuestao(q,r.picks[r.i],'escolherFolha')}</div>
  <div class="acoes barraFixa">${r.i?btn('← Anterior','irFolha(-1)'):''}${btn('Sair','sairFolha()')}${r.i<n-1?btn('Próxima →','irFolha(1)','cta'):btn('Entregar a folha','entregarFolha(this)','cta')}</div></div>`,PAG_HOJE);r.t0=Date.now();relogio()}
function escolherFolha(j){metRun.picks[metRun.i]=j;marcarTempo();guardarFolha();document.querySelectorAll('.opt').forEach((o,k)=>{o.classList.toggle('chosen',k===j);o.setAttribute('aria-pressed',String(k===j))})}
function marcarTempo(){const r=metRun;r.segs[r.i]+=(Date.now()-r.t0)/1000;r.t0=Date.now()}
function irFolha(d){marcarTempo();metRun.i+=d;guardarFolha();telaQuestaoFolha()}
// Sair não perde as respostas (U3): elas ficam guardadas e a folha abre onde parou.
function sairFolha(){largarFolha();metRun=null;go(6)}
async function entregarFolha(b){const r=metRun;marcarTempo()
  const vazias=r.picks.filter(p=>p===null).length;if(vazias&&!confirm(`${vazias} questão(ões) sem resposta contam como erro. Entregar assim?`))return
  b.disabled=true
  const respostas=r.qs.map((q,k)=>({questao:q.id,alternativa_indice:r.picks[k],segundos:Math.round(r.segs[k])}))
  const corpo=r.modo==='folha'?{acao:'corrigir_folha',no:r.item.no,respostas}:{acao:'corrigir_revisao',item:r.item,respostas}
  try{const j=await chamarFila('/fila/sessao/',corpo);try{localStorage.removeItem(chaveFolha(r.qs))}catch{}met.sessao=j.sessao;telaFicha(j)}catch(e){aviso(e.message);b.disabled=false}}

const DIAG={lento:'Você acertou o suficiente, mas passou do tempo. Falta fluência.',concentrado:'Seus erros se juntaram num erro só deste nó.',herdado:'Seus erros vieram de um nó anterior.',espalhado:'Os erros ficaram espalhados: a base está fraca.'}
const PROX={refazer_V:'Faltou bater a meta no tempo da Folha B: Pegadinhas. A folha de velocidade continua na revisão para você fazer de novo. Não conta como falha.',refazer_M:'A mini-folha só conta com todas as questões respondidas. Ela continua na revisão para você fazer de novo. Não conta como falha.',volta_folha:'Treino feito. A folha do nó aparece no pomodoro de nó novo.',proxima_folha:'Na próxima sessão você faz a próxima folha.',dominou:'Nó dominado! Ele entra na fila de revisões.',P1:'Na próxima sessão você faz a P1: Nova tentativa, uma folha paralela, sem desvio.',desvio:'Antes da P2: Nova tentativa vem um reforço, no pomodoro de revisão da próxima sessão.',travou:'O nó travou. As RX: Reforço dos nós anteriores vêm primeiro.',ajuda:'Hora de pedir ajuda: abra a conversa com a IA nas questões que errou.',P2:'Reforço feito. Agora é a P2: Nova tentativa.',segue:'Revisão registrada.',folha_c:'Este nó volta pela Folha C: Cara de prova.'}
function telaFicha(j){const f=j.resultado||{},g=j.gabarito||{},r=metRun;metRun=null
  const ficha=f.total!==undefined?`<div class="kpis">${kpi('Acertos',`${f.acertos}/${f.total}`,'meta '+f.meta)}${kpi('Tempo',clock(f.tempo||0),'limite '+clock(f.limite||0))}</div>`:''
  const etiq=f.erros_por_etiqueta&&Object.keys(f.erros_por_etiqueta).length?`<p class="hint">Erros por tipo: ${Object.entries(f.erros_por_etiqueta).map(([e,n])=>esc(e)+' '+n).join(' · ')}</p>`:''
  const lista=r?r.qs.map((q,k)=>{const c=g[q.id];if(!c)return'';const ok=r.picks[k]===c.correta
    return`<details class="box"><summary>${ok?'<span class="good">✓</span>':'<span class="bad">✗</span>'} Questão ${k+1} · certa ${'ABCDE'[c.correta]}${r.picks[k]!==null?' · você marcou '+'ABCDE'[r.picks[k]]:''}</summary><h3 class="copy">${esc(q.enunciado)}</h3><div class="resolucao">${rico(c.resolucao)}</div>${botaoConversa(q,!ok)}${botaoReporte(q)}</details>`}).join(''):''
  const teoria=f.passou===false&&f.no&&j.sessao?.no?.no===f.no&&j.sessao.no.teoria?botaoTeoria(f.no,'Rever a teoria deste nó'):''
  shell(`<div class="narrow"><div class="box dark${f.proximo==='dominou'?' festa':''}"><h2>${f.passou===false?'Ainda não foi desta vez':f.proximo==='dominou'?'Nó dominado!':'Folha entregue'}</h2>${f.passou===false&&DIAG[f.diagnostico]?`<p>${DIAG[f.diagnostico]}</p>`:''}<p>${PROX[f.proximo]||''}</p>${botoesDepois(r?.modo)}${teoria}</div>${ficha}${etiq}${lista}</div>`,PAG_HOJE)}
// Depois de entregar (auditoria de UX de 30/12, U10 e U2): o botão principal leva ao próximo passo da sessão. Saindo do
// pomodoro de revisão para o de nó novo, vem antes a pausa de 5 min, que dá para pular.
function botoesDepois(modo){const p=proximoPassoSessao(met.sessao),voltar=btn('Voltar para hoje','go(6)','flat')
  if(!p)return btn('Voltar para hoje','go(6)','cta')
  if(modo==='revisao'&&p.pomodoro===2)return btn('Fazer a pausa de 5 min →','telaPausa()','cta')+btn('Pular a pausa e começar',p.acao,'flat')+voltar
  if(p.tipo==='fechar')return perguntaFechar()
  return btn(`Próximo: ${esc(p.nome)} →`,p.acao,'cta')+voltar}
// Na última entrega do ciclo, a tela pergunta se ele terminou (César, 30/12: "não é legal forçar o fechamento...
// talvez uma pergunta pra confirmar a conclusão"). O ciclo só conta com o Sim; "Ainda não" deixa como está.
function perguntaFechar(naHoje){return`<div class="perguntaCiclo"><p><b>${naHoje?'Terminou o ciclo?':'Você entregou tudo desta sessão. Terminou o ciclo?'}</b></p><p class="hint">As revisões andam por ciclo: fechar agora faz as próximas chegarem.</p><div class="row wrap">${btn('Sim, fechar o ciclo','concluirSessao(this,1)','cta')}${naHoje?'':btn('Ainda não','go(6)','flat')}</div></div>`}
// Pausa entre os pomodoros (auditoria de UX de 30/12, U2): 5 min contando para baixo. Acabou, a tela avisa e espera o
// toque do aluno para começar o pomodoro 2 (nada abre sozinho).
let fimPausa=0
function telaPausa(){fimPausa=Date.now()+300000;const p=proximoPassoSessao(met.sessao)
  shell(`<div class="narrow"><div class="box dark pausa"><b class="tag" style="color:#18212b">PAUSA</b><h2>Pausa de 5 min</h2><p class="clock relogioPausa" id="relogioPausa" role="timer" aria-live="off">05:00</p><p id="textoPausa">Levante, beba água e olhe para longe. Depois vem o pomodoro 2${p&&p.pomodoro===2?': '+esc(p.nome):''}.</p>${p?btn(p.pomodoro===2?'Começar o pomodoro 2 →':'Continuar →',p.acao,'cta'):''}${btn('Voltar para hoje','go(6)','flat')}</div></div>`,PAG_HOJE)
  clearInterval(window._relPausa);window._relPausa=setInterval(()=>{const el=document.querySelector('#relogioPausa');if(!el){clearInterval(window._relPausa);return}
    const falta=Math.max(0,Math.round((fimPausa-Date.now())/1000));el.textContent=clock(falta)
    if(!falta){clearInterval(window._relPausa);const t=document.querySelector('#textoPausa');if(t)t.textContent='Pausa feita. Quando quiser, comece o pomodoro 2.'}},500)}

// Raio-x dos erros (core/raio_x.py, César, 29/12): onde o aluno trava, o que cada erro atrapalha, o que está por trás.
let raioX=null
async function carregarRaioX(){raioX=await chamarFila('/fila/raio-x/');return raioX}
function linhaTrava(x){const ex=(x.exemplos||[]).map(e=>esc(e.nome)).join(' e ')
  return`<details class="itemTrava"><summary><b>${esc(x.nome)}</b><small>${x.atrapalha?`Atrapalha ${x.atrapalha} nó${x.atrapalha>1?'s':''} do seu mapa`:'Cai direto na sua prova'}${x.vezes>1?` · errou ${x.vezes} vezes`:''}</small></summary><p>${x.etiqueta?'O que você marcou: ':'Erro típico: '}${esc(x.erro)}</p>${ex?`<p class="hint">Depende dele: ${ex}${x.atrapalha>2?' e outros':''}.</p>`:''}</details>`}
function cartaoRaioX(r,completo){if(!r||!r.alvo)return''
  const dg=r.diagnostica,sl=r.selos||{},dom=(sl.fixado||0)+(sl.comprovado||0)+(sl.diagnostica||0)
  const topo=dg?`<p>Na diagnóstica você acertou <b>${dg.acertou} de ${dg.total}</b> no tempo${dg.lentos?`, acertou ${dg.lentos} fora do tempo`:''} e errou ${dg.errou}.</p>`:''
  const trava=(r.trava||[]).slice(0,completo?50:5)
  const blocos=[
    trava.length?`<h3>Onde você trava</h3><p class="hint">Do erro que mais atrapalha para o que menos. A ordem de estudo continua a do Método, por nível.</p>${trava.map(linhaTrava).join('')}${!completo&&r.trava.length>5?`<p class="hint">E mais ${r.trava.length-5}.</p>`:''}`:'',
    (r.lentos||[]).length?`<h3>Você sabe, mas demora</h3><p class="hint">Acertou fora do tempo-alvo. Esses nós começam pela Folha C: Cara de prova, com um treino de velocidade antes.</p><p>${r.lentos.map(x=>esc(x.nome)).join(' · ')}</p>`:'',
    (r.por_tras||[]).length?`<h3>Por trás de erros em assuntos diferentes</h3>${r.por_tras.map(x=>`<p><b>${esc(x.nome)}</b> aparece em ${x.vezes} erros seus, em ${x.assuntos} assuntos diferentes.${x.erro?' '+esc(x.erro)+'.':''}</p>`).join('')}`:'',
    completo&&(r.repetidos||[]).length?`<h3>Erros que mais se repetem nas últimas ${r.janela} sessões</h3>${r.repetidos.map(x=>`<p><b>${esc(x.nome||x.no)}</b>: ${esc(x.erro||x.etiqueta)} (${x.vezes} vezes)</p>`).join('')}`:'',
    completo&&r.corrigidos?.total?`<h3>Já corrigidos</h3><p>${r.corrigidos.total} nó${r.corrigidos.total>1?'s':''} em que você errou e hoje domina: ${r.corrigidos.nos.map(x=>esc(x.nome)).join(' · ')}${r.corrigidos.total>r.corrigidos.nos.length?' e outros':''}.</p>`:'',
  ].filter(Boolean).join('')
  return`<div class="box raioX"><small class="cap">SEU RAIO-X · ${esc(r.alvo.nome)}</small><h2>${trava.length?'O que mais atrapalha você agora':'Nada travando agora'}</h2>${topo}${blocos||'<p>Quando você errar uma questão no Método, ela entra aqui com o que ela atrapalha.</p>'}${dom?textoSelos(sl,dom):''}</div>`}
async function abrirRaioX(b){if(b)b.disabled=true
  try{const r=await carregarRaioX();shell(`<div class="narrow">${cartaoRaioX(r,true)}${btn('Ver a próxima sessão','go(6)','cta')}</div>`,PAG_HOJE)}
  catch(e){aviso(e.message);if(b)b.disabled=false}}

// Item de Certo ou Errado (simulado da Cebraspe): as teclas são C e E.
function letrasDe(q){return q.opcoes.length===2&&q.opcoes[0]==='Certo'&&q.opcoes[1]==='Errado'?'CE':'ABCDE'}
function corpoQuestao(q,pick,fn){const L=letrasDe(q);return`<h3 class="copy">${esc(q.enunciado)}</h3>${figuraQuestao(q)}${q.opcoes.map((x,j)=>`<button class="opt ${pick===j?'chosen':''}" type="button" aria-pressed="${pick===j}" data-ao-click="${fn}(${j})"><b class="key">${L[j]}</b><span class="optTexto">${opcaoTexto(q,'ABCDE'[j],esc(x))}</span></button>`).join('')}`}
// Relógio que conta para baixo (auditoria de UX de 30/12, U15): "faltam 17:02"; nos últimos 5 min muda de cor e avisa uma
// vez (só em folha ou prova com mais de 5 min); passou do limite, mostra quanto passou. O tempo medido é o mesmo de antes.
function relogio(){clearInterval(window._relFila);const el=()=>document.querySelector('#relogioFila'),ini=metRun?.inicio,lim=metRun?.tipo==='prova'?metRun.limRel:metRun?.limite
  const pinta=()=>{const e=el();if(!e||!metRun){clearInterval(window._relFila);return}const usado=(metRun.base||0)+Math.floor((Date.now()-ini)/1000)
    if(!lim){const t=clock(usado);if(e.textContent!==t)e.textContent=t;return}
    const falta=lim-usado,t=falta>=0?'faltam '+clock(falta):'passou '+clock(-falta);if(e.textContent!==t)e.textContent=t
    e.classList.toggle('quaseFim',falta>=0&&falta<=300&&lim>300);e.classList.toggle('passou',falta<0)
    if(lim>300&&falta<=300&&falta>0&&!jaAvisou5()){marcarAviso5();aviso('Faltam 5 minutos.')}};pinta();window._relFila=setInterval(pinta,1000)}
// No simulado o relógio é o da prova inteira e o metRun é refeito a cada questão: o "já avisei" fica guardado por prova
// (achado V24 da auditoria de 30/12). Nas folhas e nas outras provas, o relógio é de cada uma e fica no metRun.
let provaAvisada5=null
const chaveAviso5=()=>metRun?.tipo==='prova'&&met?.diag?.tipo==='simulado'?'simulado:'+(met.diag.id??met.diag.nome):null
function jaAvisou5(){const k=chaveAviso5();return k?provaAvisada5===k:!!metRun.avisou5}
function marcarAviso5(){const k=chaveAviso5();if(k)provaAvisada5=k;else metRun.avisou5=true}
// Funções chamadas pelos botões e campos das telas (dist/eventos.js)
acoes({telaPausa,abrirRaioX,fecharTeoria,verTeoria,tentarFolha,escolherFolha,escolherProva,carregarMetodo,concluirSessao,continuarProva,entregarFolha,fazerFolha,fazerRevisao,iniciarProva,irFolha,responderProva,sairFolha,salvarAlvo,trocarAlvo})
