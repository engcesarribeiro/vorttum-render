let catalog, selected, requestId=0, filters={}
const levelLabel = n=>n==null?"–":Number(n).toLocaleString('pt-BR',{maximumFractionDigits:2})
const bancos=['Banco do Brasil','Caixa Econômica Federal','Banco do Nordeste','Banrisul','Banco da Amazônia','Banese','ITA']
function localCatalog(){
 const perfil=bb.perfis[filters.banco]
 const historico=bb.rows.filter(q=>q.referencia.banco===filters.banco)
 const rows=(db.lists||sample.listas).flatMap(l=>l.questoes.map((q,i)=>{
  const first=db.history?.find(h=>h.id===l.id&&h.items?.[i])?.items[i]
  const stats=first?{amostra:1,acertos:Number(first.hit),brancos:Number(first.blank)}:null
  return {...q,stats,listas:[l.titulo+' · Q'+(i+1)],origem:db.example||!db.lists?'Autoral IA':'Material importado'}
 })).map((q,i)=>({...q,id:q.localId||i+1}))
 rows.forEach(q=>q.id='L'+q.id)
 rows.unshift(...historico)
 const choices={recorte:['Históricas','Com figura','Autorais','Anuladas',...(perfil?.disciplinas||[]),...new Set(historico.map(q=>q.referencia.caderno))]}
 for(const k of ['mecanismos','dimensoes']) choices[k]=[...new Set(rows.flatMap(q=>q[k]??[]))].sort((a,b)=>String(a).localeCompare(b))
 const testes={
  recorte:(q,f)=>f==="Com figura"?!!(q.figura||q.imagens?.length):(q.referencia?f==='Históricas'||(f==='Anuladas'&&q.referencia.anulada)||[q.referencia.caderno,q.referencia.disciplina].includes(f):f==='Autorais'),
  q:(q,t)=>q.id==t||[q.referencia?.uuid,q.conteudo,q.enunciado,...q.listas,...(q.mecanismos||[]),...(q.dimensoes||[])].join(' ').toLowerCase().includes(t.toLowerCase()),
  mecanismos:(q,v)=>!!q.mecanismos?.includes(v),dimensoes:(q,v)=>!!q.dimensoes?.includes(v)}
 const passa=(q,fora)=>Object.entries(testes).every(([k,t])=>k===fora||!filters[k]||t(q,filters[k]))
 let found=rows.filter(q=>passa(q))
 const contagens={}
 for(const k of ['recorte','mecanismos','dimensoes']){const base=rows.filter(q=>passa(q,k));contagens[k]={'':base.length};choices[k].forEach(x=>contagens[k][String(x)]=base.filter(q=>testes[k](q,x)).length)}
 const page=Number(filters.pagina||1)
 return {perfil,rows:found.slice(20*(page-1),20*page),total:found.length,page,pages:Math.ceil(found.length/20),filters:choices,contagens}
}
// Filtros que dependem uns dos outros (pedido do César, 30/12): cada opção mostra quantas questões
// teria com a busca e os outros filtros, e a opção sem questão some (a escolhida fica, mesmo com 0).
// Trocar um filtro já filtra, para os outros se ajustarem na hora.
function selector(k,label){
 const c=catalog.contagens?.[k],atual=String(filters[k]??''),n=v=>c?' ('+(c[String(v)]??0)+')':''
 const itens=catalog.filters[k].filter(x=>!c||c[String(x)]||String(x)===atual)
 return `<label>${label}<select name="${k}" data-ao-change="enviarFormulario(this)"><option value="">Todos${n('')}</option>${itens.map(x=>`<option value="${esc(x)}" ${String(x)===atual?'selected':''}>${esc((k==='nivel'?levelLabel(x):x)+n(x))}</option>`).join('')}</select></label>`
}
// Seletor "Histórico de provas" (César, 30/12): Todas as provas, os bancos, o ITA e cada instituição dos
// concursos públicos. As provas de cada instituição ficam no filtro Acervo.
function opcoesBanco(){
 const lista=['Todas as provas',...bancos,...(catalog?.instituicoes||[])]
 return lista.map(b=>`<option ${b===filters.banco?'selected':''}>${esc(b)}</option>`).join('')
}
async function loadCatalog(page=1){
 stop()
 const seq=++requestId
 filters.banco ||= bancos[0]
 filters.pagina=page
 const result=server?await api('/acervo/?'+new URLSearchParams(filters)):localCatalog()
 if(!isAdmin()||seq!==requestId)return
 catalog=result
 adminShell('Questões',`<div class="catalog"><div class="cap">Administração · ${server?'Vortte':'Prévia local'}</div><h1>Banco de questões</h1>
 <label class="bancoAtivo"><span class="section">Histórico de provas</span><select id="bancoAtivo">${opcoesBanco()}</select></label>
 ${resumoBB(catalog.perfil)}<div class="ferramentas">${provasImportadas(catalog.perfil)}${painelVisual()}${seletorEdicoes()}</div>
 <form id="searchBox" class="filtros"><label class="busca"><span>Buscar questão</span><input name="q" type="search" placeholder="ID, texto, lista ou conteúdo" value="${esc(filters.q||'')}"></label>
 <div class="selFiltros">${selector('recorte','Acervo')}${selector('mecanismos','Mecanismo')}</div>
 <div class="acoesFiltro"><button class="cta">Filtrar</button>${btn('Limpar','limparFiltros()','flat')}</div></form>
 <div class="catalogBody"><section class="listaQuestoes"><div class="spread contagem"><b>${catalog.total} ${catalog.total===1?'questão':'questões'}</b>
 ${catalog.pages>1?`<div class="paginas">${page>1?btn('←','loadCatalog('+(page-1)+')','flat'):''}<span>${page} de ${catalog.pages}</span>${page<catalog.pages?btn('→','loadCatalog('+(page+1)+')','flat'):''}</div>`:''}</div>
 <div id="pickQuestion">${catalog.rows.map((q,j)=>btn(`<small>Q${esc(q.id)}${q.referencia?' · '+esc(q.referencia.caderno)+' · Nº '+q.referencia.numero:' · '+esc(q.origem)}</small><b>${esc(q.conteudo)}</b><span class="${q.referencia?.anulada?'anulada':''}">${q.referencia?.anulada?'Anulada':''}</span>`,'detail('+j+',true)')).join('')}</div></section><section id="sheet"></section></div></div>`)
 document.querySelector('#bancoAtivo').onchange=e=>{filters={banco:e.target.value,recorte:'Históricas'};loadCatalog()}
 document.querySelector('#searchBox').onsubmit=e=>{e.preventDefault();filters={banco:filters.banco,...Object.fromEntries(new FormData(e.target))};loadCatalog()}
 const id=Number(location.hash.split('/')[1])
 detail(Math.max(0,catalog.rows.findIndex(q=>q.id===id)))
 window.scrollTo(0,0)
}
// Régua de dificuldade extinta em 26/12 (César): a ficha mostra só a taxa de erro real dos alunos.
// Nível estimado, nível pedido, dimensões e critério continuam guardados no banco, fora da tela.
function errosPanel(q){
 const n=q.stats?.amostra||0, misses=n-(q.stats?.acertos||0)
 const count=n===1?'1 aluno':n+' alunos'
 return `<section class="metrics umaMetrica" aria-label="Erros dos alunos">
 <div><span>Erro dos alunos</span><strong>${n?levelLabel(misses*100/n)+'%':'Sem dados'}</strong><small>${n?'na 1ª entrega · '+count:'0 alunos'}</small></div></section>
 <details class="method"><summary>Como ler esse número?</summary>
 <p>É o percentual de erros na primeira entrega de cada aluno, incluindo respostas em branco. Repetições ficam de fora. A taxa depende do público.</p>
 <p>${server?'Resultados do banco de dados.':'A prévia usa somente as respostas registradas neste navegador.'} ${n?'Acertos: '+q.stats.acertos+' · Erros incluindo brancos: '+misses+' · Em branco: '+q.stats.brancos+'.':''}</p></details>`
}
function detail(j,scroll=false){
 const q=catalog.rows[j],sheet=document.querySelector('#sheet')
 if(!q){sheet.innerHTML='<div class="box">Nenhuma questão encontrada. Tente limpar os filtros.</div>';return}
 selected=j
 document.querySelectorAll('#pickQuestion button').forEach((b,i)=>b.classList.toggle('current',i===j))
 const chips=k=>(q[k]||[]).map(x=>'<span class="tag">'+esc(x)+'</span>').join('')||'<small>Sem registro</small>'
 const stats=q.stats,r=q.referencia,letras=r?.formato||'ABCDE'
 const nav=`<div class="navQuestao" role="navigation" aria-label="Navegar entre questões">${j?btn('← Anterior','detail('+(j-1)+',true)','flat'):'<span></span>'}<small>${j+1} de ${catalog.rows.length}</small>${j+1<catalog.rows.length?btn('Próxima →','detail('+(j+1)+',true)','flat'):'<span></span>'}</div>`
 sheet.innerHTML=`<article class="fichaQ">
 <div class="sheetTitle"><div><small>Q${String(q.id).padStart(3,'0')} · ${esc(q.origem)}${r?.disciplina?' · '+esc(r.disciplina):''}</small><h2>${esc(q.conteudo)}</h2></div></div>
 ${origemBB(r)}
 ${errosPanel(q)}
 <div class="sheetText">
 <section class="bloco"><h3>Classificação</h3><div class="classes"><div><span>Mecanismos</span><div class="chips">${chips('mecanismos')}</div></div></div></section>
 <section class="bloco"><h3>Enunciado</h3><p class="copy">${esc(q.enunciado)}</p>${figuraQuestao(q)}</section>
 ${q.opcoes.length?`<section class="bloco"><h3>Alternativas</h3><ol class="alternativas">${q.opcoes.map((x,i)=>`<li class="answer${i===q.correta?' right':''}"><b class="letra">${letras[i]}</b><span class="optTexto">${opcaoTexto(q,'ABCDE'[i],esc(x))}</span>${q.correta===i?'<span class="selo">✓ Gabarito</span>':''}</li>`).join('')}</ol></section>`:''}
 ${q.resolucao?`<section class="bloco"><h3>Resolução</h3>${rico(q.resolucao)}</section>`:''}
 ${r?.fonte_extra?`<a class="linkFonte" href="${esc(r.fonte_extra)}" target="_blank" rel="noopener">Conferir expressão original ↗</a>`:''}
 <footer class="rodapeFicha">${q.listas.length||q.modelo?`<small>${esc(q.listas.join(' · '))}${q.modelo?' · '+esc(q.modelo):''}</small>`:''}
 ${server?`<small>${stats?.total?stats.total+' entregas com repetições · média de '+clock(Math.round(stats.media)):'Sem tentativas registradas'}</small>`:''}</footer>
 ${nav}</div></article>`
 if(scroll)sheet.scrollIntoView({block:'start'})
}
function origemBB(r){
 if(!r)return ''
 const linha=(k,v)=>v?`<dt>${k}</dt><dd>${v}</dd>`:''
 const area=r.bloco&&r.bloco!==r.disciplina?esc(r.bloco):''
 const gab=r.resposta?`<span class="tag forte">${esc(r.resposta)}${r.formato==='CE'?(r.resposta==='C'?' · Certo':' · Errado'):''}</span> <small>${esc(r.situacao)}</small>`:'—'
 return `<section class="origemBB"><b class="origemTitulo">${esc(r.banco)} · ${esc(r.caderno)} · Questão ${r.numero}</b>
 ${r.anulada?'<p class="aviso">Anulada · fora dos cálculos e da geração</p>':''}
 <dl class="dados">${linha('Banca',esc(r.banca))}${linha('Cargo',esc(r.cargo))}${linha('Data',esc(r.data.split('-').reverse().join('/')))}${linha('Edital',esc(r.edital))}${linha('Bloco',area)}${linha('Peso',r.pontos==null?'A confirmar':levelLabel(r.pontos)+' pt')}${linha('Gabarito',gab)}</dl>
 ${r.ficha?'':`<p class="tarefa">${esc(r.tarefa)}</p>`}
 <div class="links"><a class="flat comSeta" href="${esc(r.prova)}" target="_blank" rel="noopener"><span class="btnTxt">Prova${r.pagina?' · pág. '+r.pagina:''}</span><span class="seta" aria-hidden="true">↗</span></a><a class="flat comSeta" href="${esc(r.gabarito)}" target="_blank" rel="noopener"><span class="btnTxt">Gabarito</span><span class="seta" aria-hidden="true">↗</span></a></div>
 <small class="nota">Adaptação Vortte. A letra é a do caderno de origem.${r.ficha?' Algumas fichas usam resposta aberta.':''} Originais em ${esc(r.fonte)}. ID ${esc(r.uuid)}</small></section>`
}
// Topo do Banco de questões: só o que as provas são (cadernos, bancas, anos). Níveis, percentis, calibração e o
// "Perfil usado pela IA" saíram com o resto da régua (César, 30/12: "Não faz sentido tirar a régua e deixar
// algo que é consequência da régua").
function resumoBB(p){
 if(!p)return ''
 return `<div class="box perfilBB"><div class="spread wrap"><b>${esc(p.instituicao)} · ${esc(p.cargo)}</b><span>${esc(p.bancas.join(', '))} · ${p.edicoes.join(', ')}</span></div>
 <p>${p.aplicacoes} aplicações · ${p.cadernos} cadernos · ${p.total} itens · ${p.anuladas} anulada(s)</p>
 <p>Composição da prova: ${esc(p.composicao)}.</p></div>`
}
// Copia a seleção do "Arquivo anterior a 2010" (dist/edicoes.js).
async function copiarPedido(button){
 const campo=button.previousElementSibling
 campo.select()
 try{await navigator.clipboard.writeText(campo.value);button.textContent='Copiado'}catch{button.textContent='Texto selecionado. Use Copiar.'}
}
// Funções chamadas pelos botões e campos das telas (dist/eventos.js)
function limparFiltros(){filters={banco:filters.banco};loadCatalog()}
acoes({copiarPedido,detail,limparFiltros,loadCatalog})
