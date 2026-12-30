// Painel de desempenho do aluno. Os números vêm prontos do servidor (db.desempenho).
const META=80
function duracao(s){s=Math.round(s);if(s<3600)return clock(s);const h=Math.floor(s/3600),m=Math.round(s%3600/60);return h+'h'+String(m).padStart(2,'0')}
function pct(a,n){return n?Math.round(100*a/n):0}
function dataCurta(iso){try{return new Date(iso).toLocaleDateString('pt-BR',{day:'2-digit',month:'2-digit'})}catch{return''}}

function dadosDesempenho(){
  if(db.desempenho)return db.desempenho
  // Prévia sem servidor: só temos o total de cada lista entregue.
  return{tentativas:(db.history||[]).map((x,i)=>({id:i,data:null,titulo:x.title,tipo:'Lista',n:x.n,acertos:x.score,segundos:x.time,branco:0,nao_sei:0})),assuntos:[]}
}

function kpi(rotulo,valor,detalhe=''){return`<div class="kpi"><small>${rotulo}</small><strong>${valor}</strong>${detalhe?`<span>${detalhe}</span>`:''}</div>`}

// Uma barra por entrega, na ordem em que aconteceram; linha tracejada na meta de 80%.
function graficoEvolucao(ts){
  const ult=ts.slice(-12),n=ult.length,W=320,H=150,top=12,base=122,larg=W/Math.max(n,6)
  const y=v=>base-(base-top)*v/100
  const barras=ult.map((t,i)=>{const v=pct(t.acertos,t.n),x=i*larg+larg*.2,w=larg*.6,h=Math.max(2,base-y(v))
    return`<g class="marca"><rect x="${x}" y="${base-h}" width="${w}" height="${h}" rx="4" class="${v>=META?'barraOk':'barra'}"><title>${esc(t.titulo)}: ${v}% (${t.acertos}/${t.n})</title></rect>${i===n-1?`<text x="${x+w/2}" y="${base-h-5}" class="rotulo">${v}%</text>`:''}<text x="${x+w/2}" y="${base+16}" class="eixo">${t.data?dataCurta(t.data):i+1}</text></g>`}).join('')
  return`<svg viewBox="0 0 ${W} ${H}" class="grafico" role="img" aria-label="Aproveitamento nas últimas ${n} entregas">
<line x1="0" x2="${W}" y1="${base}" y2="${base}" class="base"/>
<line x1="0" x2="${W}" y1="${y(META)}" y2="${y(META)}" class="meta"/>
${barras}</svg>`
}

function linhaBarra(nome,acertos,n,extra=''){const v=pct(acertos,n)
  return`<div class="linhaBarra"><div class="spread"><span>${esc(nome)}</span><b>${v}%</b></div><div class="trilho"><i style="width:${v}%" class="${v>=META?'ok':''}"></i></div><small>${acertos} de ${n} certas${extra}</small></div>`}

function pontinhos(rs){return`<span class="pontos" aria-label="Últimas respostas: ${rs.filter(Boolean).length} certas de ${rs.length}">${rs.map(r=>`<i class="${r?'c':'e'}"></i>`).join('')}</span>`}

function telaDesempenho(){
  const d=dadosDesempenho(),ts=d.tentativas||[],as=d.assuntos||[]
  if(!ts.length)return`<h1>Desempenho</h1><div class="box vazio"><h2>Ainda sem resultados</h2><p>Faça a diagnóstica ou uma folha do Método, ou entregue um treino. Seus acertos por assunto e sua evolução aparecem aqui.</p>${btn('Ir para a Hoje','go(6)','cta')}</div>`
  const n=ts.reduce((s,t)=>s+t.n,0),ac=ts.reduce((s,t)=>s+t.acertos,0),seg=ts.reduce((s,t)=>s+t.segundos,0)
  const ns=ts.reduce((s,t)=>s+(t.nao_sei||0),0),br=ts.reduce((s,t)=>s+(t.branco||0),0)
  const ult=ts.slice(-3),antes=ts.slice(-6,-3)
  const tendencia=antes.length?pct(ult.reduce((s,t)=>s+t.acertos,0),ult.reduce((s,t)=>s+t.n,0))-pct(antes.reduce((s,t)=>s+t.acertos,0),antes.reduce((s,t)=>s+t.n,0)):null
  const materias={};as.forEach(a=>{const m=materias[a.materia]=materias[a.materia]||{n:0,acertos:0};m.n+=a.n;m.acertos+=a.acertos})
  const revisar=as.filter(a=>a.n>=2).sort((a,b)=>a.acertos/a.n-b.acertos/b.n||b.n-a.n)
  const fracos=revisar.filter(a=>pct(a.acertos,a.n)<META).slice(0,5),fortes=revisar.filter(a=>pct(a.acertos,a.n)>=META).reverse().slice(0,3)
  // Raio-x dos erros do Método (core/raio_x.py), atualizado a cada vez que a tela abre.
  // Resposta antes dos detalhes (auditoria de UX de 30/12, U12): o raio-x aqui mostra os que mais atrapalham e leva ao completo.
  const raioCurto=r=>cartaoRaioX(r,false)+((r?.trava||[]).length>5?btn('Ver o raio-x completo','abrirRaioX(this)','flat'):'')
  if(server)setTimeout(async()=>{try{const r=await carregarRaioX(),el=document.querySelector('#raioXDes');if(el)el.innerHTML=raioCurto(r)}catch{}})
  const dom=db.metodo&&db.metodo.total?db.metodo.dominados:null,v=pct(ac,n)
  const frase=`Você acerta <b>${v}%</b> das questões${tendencia===null?'':tendencia>0?`, e subiu ${tendencia} ${tendencia===1?'ponto':'pontos'} nas 3 últimas entregas`:tendencia<0?`, e caiu ${-tendencia} ${tendencia===-1?'ponto':'pontos'} nas 3 últimas entregas`:', igual às entregas de antes'}.${dom!==null?` ${dom} de ${db.metodo.total} nós dominados.`:''}`
  return`<h1>Desempenho</h1><div class="box resumoDes"><p class="fraseDes">${frase}</p><div class="kpis">
${kpi('Acertos',v+'%',`meta acima de ${META}%`)}
${kpi('Nas 3 últimas',tendencia===null?'–':`${tendencia>=0?'▲':'▼'} ${Math.abs(tendencia)}`,tendencia===null?'faça mais entregas':'pontos')}
${dom!==null?kpi('Dominados',dom,'de '+db.metodo.total+' nós'):kpi('Entregas',ts.length,`${ts.filter(t=>pct(t.acertos,t.n)>=META).length} acima da meta`)}
</div></div>
<p class="hint">${n} questões feitas · ${ns} “não sei” · ${br} em branco · ${clock(Math.round(seg/Math.max(n,1)))} por questão · ${duracao(seg)} no total</p>
<div id="raioXDes">${server&&raioX?raioCurto(raioX):''}</div>
<div class="box"><h2>Evolução</h2><p class="hint">Aproveitamento em cada entrega, da mais antiga para a mais recente. <span class="legMeta"></span> meta de ${META}%; em verde, entregas que bateram a meta.</p>${graficoEvolucao(ts)}</div>
${Object.keys(materias).length?`<div class="box"><h2>Por matéria</h2>${Object.entries(materias).sort((a,b)=>b[1].n-a[1].n).map(([m,v])=>linhaBarra(m,v.acertos,v.n)).join('')}</div>`:''}
${fracos.length?`<div class="box"><h2>Assuntos para revisar</h2><p class="hint">Abaixo de ${META}%, do mais fraco para o mais forte. Os pontos mostram as últimas respostas.</p>${fracos.map(a=>`<div class="assunto"><div class="spread"><b>${esc(a.assunto)}</b><span class="pctFraco">${pct(a.acertos,a.n)}%</span></div><small>${esc(a.materia)} · ${a.acertos} de ${a.n} certas · ${clock(Math.round(a.segundos/a.n))} por questão</small>${pontinhos(a.recentes||[])}</div>`).join('')}${btn('Treinar estes assuntos agora','treinoDosFracos()','cta full')}</div>`:''}
${fortes.length?`<div class="box"><h2>Pontos fortes</h2>${fortes.map(a=>linhaBarra(a.assunto,a.acertos,a.n,' · '+esc(a.materia))).join('')}</div>`:''}
<div class="box"><h2>Histórico</h2><div class="historico">${ts.slice().reverse().slice(0,10).map(t=>`<div class="entrega"><div><small>${t.tipo||'Lista'}${t.data?' · '+dataCurta(t.data):''}</small><b>${esc(t.titulo)}</b></div><div class="placar"><strong class="${pct(t.acertos,t.n)>=META?'good':''}">${t.acertos}/${t.n}</strong><small>${pct(t.acertos,t.n)}% · ${duracao(t.segundos)}</small></div></div>`).join('')}</div>${ts.length>10?`<p class="hint">Mostrando as 10 últimas de ${ts.length} entregas.</p>`:''}</div>`
}

// Leva os assuntos mais fracos direto para o formulário de treino livre: os que são nós do mapa entram como nós.
function treinoDosFracos(){
  const d=dadosDesempenho(),fracos=(d.assuntos||[]).filter(a=>a.n>=2&&pct(a.acertos,a.n)<META).sort((a,b)=>a.acertos/a.n-b.acertos/b.n)
  const cat=catalogoTreino(),achados=[]
  fracos.forEach(a=>cat.assuntos.forEach(r=>r.nos.forEach(n=>{if((n.id===a.no||n.nome===a.assunto)&&!achados.some(x=>x.no===n.id))achados.push({assunto:r.assunto,no:n.id})})))
  const assunto=achados[0]?.assunto,escolhidos=achados.filter(x=>x.assunto===assunto).slice(0,cat.max_nos).map(x=>x.no)
  // Gera o treino direto, sem abrir o formulário (auditoria de UX de 30/12, U12). Sem assunto achado no mapa, abre o formulário.
  if(server&&assunto&&escolhidos.length){(async()=>{try{const j=await chamarTreinos('/treinos/',{titulo:'Revisão dos assuntos mais fracos',escopo:'alvo',assuntos:[assunto],nos:escolhidos,folha:'A',quantidade:10});db.treinos=semExcluidos(j.treinos);selTreino=j.id||null;go(2)}catch(e){aviso(e.message)}})();return}
  apagarRascunho(true);editando=null;go(2);const f=document.querySelector('#freeTrain');if(!f)return  // pedido novo: sai de uma edição guardada
  preencherTreino(f,{titulo:'Revisão dos assuntos mais fracos',quantidade:10,escopo:assunto?'alvo':undefined,assuntos:assunto?[assunto]:[],escolhidos,folha:'A'})
  f.closest('.box').scrollIntoView({behavior:'smooth'})
}
// Funções chamadas pelos botões e campos das telas (dist/eventos.js)
acoes({treinoDosFracos})
