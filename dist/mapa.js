// Mapa de nós do método Vortte no admin (#admin/mapa): lista com busca e filtros, e a página
// de cada nó com o que vem antes e o que ele libera. Dados em /gestao/mapa/ (core/mapa.py).
let gMapa=null
const gMapaNorm=s=>String(s??'').normalize('NFD').replace(/[\u0300-\u036f]/g,'').toLowerCase()
async function gMapaCarregar(){
 if(gMapa)return gMapa
 const d=await gApi('/gestao/mapa/')
 const por={},ramos=[...(d.ramos||[])]
 d.nos.forEach((n,i)=>{por[n.id]=n;n.i=i;if(!ramos.includes(n.ramo))ramos.push(n.ramo)})
 // Ordem de estudo: ramo (na ordem da lista "ramos" do mapa, mapa 352l), depois profundidade, depois o id.
 const ordem=[...d.nos].sort((a,b)=>ramos.indexOf(a.ramo)-ramos.indexOf(b.ramo)||(a.profundidade||0)-(b.profundidade||0)||a.i-b.i)
 ordem.forEach(n=>n.busca=gMapaNorm([n.id,n.nome,n.erro,n.fonte_detalhe,n.fontes_detalhe,n.ramo,n.questoes.join(' ')].join(' ')))
 return gMapa={...d,por,ramos,ordem}
}
// Todos os nós acima (o que vem antes) ou abaixo (o que ele libera), sem repetir.
function gMapaCadeia(id,lado){
 const visto=new Set(),pilha=[...gMapa.por[id][lado]]
 while(pilha.length){const x=pilha.pop();if(visto.has(x)||!gMapa.por[x])continue;visto.add(x);pilha.push(...gMapa.por[x][lado])}
 return [...visto].map(x=>gMapa.por[x]).sort((a,b)=>(a.profundidade||0)-(b.profundidade||0)||a.i-b.i)
}
const gMapaTipo=n=>n.tempo==null?'':n.tempo>=90?'longo':'curto'
const gMapaVazio=()=>({q:'',ramo:'',camada:'',nivel:'',fonte:'',tipo:'',peso:''})
// Fontes do nó (mapa 352m, 30/12): todas as origens em que ele aparece, só para consulta.
const gMapaFontes=n=>(n.fontes||[]).map(f=>gMapa.fontes?.[f]||f)
const gMapaNivel=n=>n.nivel==null?'':'nível '+n.nivel
const gMapaPct=v=>v==null?'':(Math.round(v*10)/10).toLocaleString('pt-BR')+'%'
// Barra da frequência nos editais (contando o nó e o que depende dele).
const gMapaEditais=n=>n.editais==null?'':`<span class="gNoEditais"><span>Editais</span><span class="gNoTrilho" aria-hidden="true"><i style="width:${Math.max(0,Math.min(100,n.editais))}%"></i></span><b>${gMapaPct(n.editais)}</b></span>`
// Peso pelas provas reais (questões em que o nó é o principal). gMapa.nota_peso diz de onde vem.
const gMapaPesoCurto=n=>n.peso&&n.peso!=='nenhum'?'peso '+(n.peso==='medio'?'médio':n.peso):''
function gMapaPesoTexto(n){
 if(!n.peso)return ''
 const q=n.provas_questoes||0
 const base=q?`${q} ${q===1?'questão':'questões'} como nó principal (${gMapaPct(n.provas_pct)} das questões)`:'nenhuma questão como nó principal'
 return esc((gMapa.pesos?.[n.peso]||n.peso).split(':')[0])+'<br>'+esc(base)+(n.provas_usado?'<br>'+esc(`usado em ${n.provas_usado} ${n.provas_usado===1?'prova':'provas'}`):'')
}
// Filtros que dependem uns dos outros (pedido do César, 30/12): cada filtro mostra só as opções
// que ainda têm nó com os outros filtros e a busca, com a contagem ao lado. A escolha já feita
// nunca é apagada: se a busca a deixar sem nó, ela continua no filtro com (0).
const gMapaCampos=['ramo','camada','nivel','fonte','tipo','peso']
const gMapaTem={ramo:(n,v)=>n.ramo===v,camada:(n,v)=>String(n.camada)===v,nivel:(n,v)=>String(n.nivel)===v,fonte:(n,v)=>(n.fontes||[]).includes(v),peso:(n,v)=>n.peso===v,
 tipo:(n,v)=>v==='ancora'?!!n.ancora:v==='nucleo'?!!n.nucleo:v==='ferramenta'?!!n.ferramenta:gMapaTipo(n)===v}
const gMapaPalavras=f=>gMapaNorm(f.q).split(/\s+/).filter(Boolean)
// Nós que passam pela busca e por todos os filtros, menos o campo "fora" (para contar as opções dele).
function gMapaPassam(f,fora){
 const palavras=gMapaPalavras(f),ativos=gMapaCampos.filter(k=>k!==fora&&f[k])
 return gMapa.ordem.filter(n=>ativos.every(k=>gMapaTem[k](n,String(f[k])))&&palavras.every(p=>n.busca.includes(p)))
}
function gMapaFiltrados(){return gMapaPassam(gFiltro.mapa||(gFiltro.mapa=gMapaVazio()))}
// Opções de cada filtro: [valor, nome]. A primeira é a de "todos".
function gMapaOpcoes(campo){
 switch(campo){
  case 'ramo':return [['','Todos os ramos'],...gMapa.ramos.map(r=>[r,r])]
  case 'camada':return [['','Todas'],...Object.keys(gMapa.camadas||{}).map(k=>[k,'Camada '+k])]
  case 'nivel':return [['','Todos os níveis'],...(gMapa.niveis||[]).map(v=>[String(v.nivel),'Nível '+v.nivel+' · '+v.nome])]
  case 'peso':return [['','Todos'],['alto','Alto (4+ questões)'],['medio','Médio (2 ou 3)'],['baixo','Baixo (1)'],['nenhum','Sem questão']]
  case 'tipo':return [['','Todos'],['nucleo','Núcleo'],['ferramenta','Nós ferramenta'],['ancora','Âncoras do diagnóstico'],['curto','Curtos (até 75 s)'],['longo','Longos (90 s ou mais)']]
  case 'fonte':return [['','Todas'],...Object.entries(gMapa.fontes||{}).map(([k,v])=>[k,'Contém: '+v])]
 }
 return []
}
function gMapaOpcoesHtml(campo){
 const f=gFiltro.mapa||(gFiltro.mapa=gMapaVazio()),atual=String(f[campo]||''),base=gMapaPassam(f,campo)
 return gMapaOpcoes(campo).map(([v,nome])=>{
  v=String(v);const c=v?base.filter(n=>gMapaTem[campo](n,v)).length:base.length
  if(v&&!c&&v!==atual)return ''
  return `<option value="${esc(v)}"${v===atual?' selected':''}>${esc(nome+' ('+c+')')}</option>`
 }).join('')
}
// Redesenha as opções de cada filtro sem mexer no campo de busca (o foco e o texto ficam).
function gMapaAtualizarOpcoes(){
 gMapaCampos.forEach(k=>{const el=document.getElementById('gMapaSel-'+k);if(!el)return;el.innerHTML=gMapaOpcoesHtml(k);el.value=String(gFiltro.mapa[k]||'')})
}
// Card de cada nó na lista (proposta B escolhida pelo César): código, ramo e selos em cima,
// nome inteiro, erro típico em destaque e um rodapé com tempo, camada, nível, peso e ligações.
function gMapaLinha(n){
 const rodape=[n.tempo?n.tempo+' s':'',n.camada?'camada '+n.camada:'',gMapaNivel(n),gMapaPesoCurto(n)].filter(Boolean).join(' · ')
 const liga=(n.pre.length?n.pre.length+' antes':'ponto de partida')+(n.depois.length?' · libera '+n.depois.length:'')
 const selos=(n.nucleo?'<span class="gSelo nucleo">Núcleo</span>':'')+(n.ancora?'<span class="gSelo ancora">Âncora</span>':'')+(n.ferramenta?'<span class="gSelo ferramenta">Ferramenta</span>':'')
 return `<li><a class="gNoCard" href="#admin/mapa/${esc(n.id)}" data-ao-click="gGuardarRolagem()">
 <span class="gNoTopo"><span class="gId">${esc(n.id)}</span><span class="gNoRamo">${esc(n.ramo)}</span>${selos}</span>
 <b class="gNoNome">${esc(n.nome)}</b>
 ${n.erro?`<span class="gNoErro"><b>Erro típico</b>${esc(n.erro)}</span>`:''}
 ${gMapaEditais(n)}
 <span class="gNoRodape"><span>${esc(rodape)}</span><b>${esc(liga)}</b><i class="gSeta" aria-hidden="true"></i></span></a></li>`
}
// Um selo só por linha, para caber no celular: âncora vence núcleo.
const gMapaSelo=n=>n.ancora?'<span class="gChip ok">Âncora</span>':n.nucleo?'<span class="gChip">Núcleo</span>':''
function gMapaListaHtml(){
 const lista=gMapaFiltrados(),grupos={}
 lista.forEach(n=>(grupos[n.ramo]||(grupos[n.ramo]=[])).push(n))
 const n=lista.length
 return `<p class="gContagem"><b>${n}</b> ${n===1?'nó':'nós'}${n!==gMapa.nos.length?' de '+gMapa.nos.length:''}</p>`+
  (n?gMapa.ramos.filter(r=>grupos[r]).map(r=>`<h2 class="gMapaRamo">${esc(r)} <small>${grupos[r].length}</small></h2><ul class="gNoCards">${grupos[r].map(gMapaLinha).join('')}</ul>`).join('')
   :gVazio('Nenhum nó encontrado','Tente outra palavra ou limpe os filtros.'))
}
let gMapaEspera=null
const gMapaAtivos=f=>gMapaCampos.filter(k=>f[k]).length
function gMapaFiltrar(campo,valor){
 gFiltro.mapa[campo]=valor
 clearTimeout(gMapaEspera)
 const redesenha=()=>{
  const el=document.querySelector('#gMapaLista');if(el)el.innerHTML=gMapaListaHtml()
  const r=document.querySelector('#gMapaAtivos');if(r)r.textContent=gMapaRotuloFiltros(gFiltro.mapa)
  gMapaAtualizarOpcoes()
  const l=document.querySelector('#gMapaLimpar');if(l)l.hidden=!gMapaAtivos(gFiltro.mapa)
 }
 if(campo==='q')gMapaEspera=setTimeout(redesenha,200);else redesenha()
}
function gMapaAtalho(campo,valor){
 gFiltro.mapa={...gMapaVazio(),[campo]:valor}
 gMapaTela()
 return false
}
const gMapaRotuloFiltros=f=>{const n=gMapaAtivos(f);return n?`Filtros (${n} ${n===1?'ativo':'ativos'})`:'Filtrar por ramo, camada, nível, peso, tipo ou fontes'}
function gMapaLimpar(){gFiltro.mapa={...gMapaVazio(),q:gFiltro.mapa?.q||''};gMapaTela();const d=document.querySelector('.gMapaMais');if(d)d.open=true}
function gMapaTela(){
 const f=gFiltro.mapa||(gFiltro.mapa=gMapaVazio())
 const nos=gMapa.nos
 const kpi=(n,titulo,texto,campo,valor)=>`<a class="kpi gKpi" href="#admin/mapa" data-ao-click="gMapaAtalho('${campo}','${valor}')"><small>${titulo}</small><strong>${n}</strong><span>${texto}</span></a>`
 const conta=fn=>nos.filter(fn).length
 const aberto=gMapaAtivos(f)||matchMedia('(min-width:851px)').matches
 const filtros=`<form class="gMapaForm" data-ao-submit="semEnviar(event)">
 <label class="gCampo"><span>Buscar</span><input type="search" placeholder="Código, nome, erro ou fontes" value="${esc(f.q)}" data-ao-input="gMapaFiltrar('q',this.value)"></label>
 <details class="gMapaMais"${aberto?' open':''}><summary id="gMapaAtivos">${gMapaRotuloFiltros(f)}</summary>
 <div class="gMapaFiltros">
 <label class="gCampo gMapaLargo"><span>Ramo</span><select id="gMapaSel-ramo" aria-label="Ramo" data-ao-change="gMapaFiltrar('ramo',this.value)">${gMapaOpcoesHtml('ramo')}</select></label>
 <label class="gCampo"><span>Camada</span><select id="gMapaSel-camada" aria-label="Camada" data-ao-change="gMapaFiltrar('camada',this.value)">${gMapaOpcoesHtml('camada')}</select></label>
 ${gMapa.niveis?.length?`<label class="gCampo gMapaLargo"><span>Nível</span><select id="gMapaSel-nivel" aria-label="Nível" data-ao-change="gMapaFiltrar('nivel',this.value)">${gMapaOpcoesHtml('nivel')}</select></label>`:''}
 <label class="gCampo"><span>Peso nas provas</span><select id="gMapaSel-peso" aria-label="Peso nas provas" data-ao-change="gMapaFiltrar('peso',this.value)">${gMapaOpcoesHtml('peso')}</select></label>
 <label class="gCampo gMapaLargo"><span>Tipo</span><select id="gMapaSel-tipo" aria-label="Tipo de nó" data-ao-change="gMapaFiltrar('tipo',this.value)">${gMapaOpcoesHtml('tipo')}</select></label>
 <label class="gCampo"><span>Fontes</span><select id="gMapaSel-fonte" aria-label="Fontes" data-ao-change="gMapaFiltrar('fonte',this.value)">${gMapaOpcoesHtml('fonte')}</select></label>
 </div>
 <p class="gMapaLegenda">${Object.entries(gMapa.camadas).map(([k,v])=>esc(v)).join('<br>')}${gMapa.nota_peso?'<br>'+esc(gMapa.nota_peso):''}${gMapa.nota_fonte?'<br>'+esc(gMapa.nota_fonte):''}${gMapa.nota_ferramenta?'<br>'+esc(gMapa.nota_ferramenta):''}</p>
 ${btn('Limpar filtros','gMapaLimpar()','flat').replace('<button','<button id="gMapaLimpar"'+(gMapaAtivos(f)?'':' hidden'))}
 </details></form>`
 adminShell('Mapa de nós',`${gTitulo('Método Vortte','Mapa de nós')}
 <p class="gIntro">${esc(gMapa.versao)}. Toque num nó para ver o que vem antes dele e o que ele libera.</p>
 <div class="kpis gKpis">${kpi(nos.length,'Nós no mapa',gMapa.ramos.length+' ramos','tipo','')}${kpi(conta(n=>n.nucleo),'Núcleo','camada 1, 65% ou mais dos editais','tipo','nucleo')}${kpi(conta(n=>n.ancora),'Âncoras','do diagnóstico','tipo','ancora')}${kpi(conta(n=>gMapaTipo(n)==='longo'),'Nós longos','90 s ou mais por questão','tipo','longo')}</div>
 ${filtros}<div id="gMapaLista">${gMapaListaHtml()}</div>`)
}
async function gMapaInicio(){
 adminShell('Mapa de nós',gTitulo('Método Vortte','Mapa de nós')+gCarregando())
 await gMapaCarregar()
 if(location.hash!=='#admin/mapa')return
 gMapaTela()
 if(gFiltro.mapaRolagem){const y=gFiltro.mapaRolagem;gFiltro.mapaRolagem=0;requestAnimationFrame(()=>scrollTo(0,y))}
}
function gMapaMini(lista,vazio){
 if(!lista.length)return `<p class="gNota">${vazio}</p>`
 return `<ul class="gLista gMapaNos">${lista.map(n=>`<li><a href="#admin/mapa/${esc(n.id)}"><span class="gId">${esc(n.id)}</span><span><b>${esc(n.nome)}</b><small>${esc([n.ramo,n.tempo?n.tempo+' s':''].filter(Boolean).join(' · '))}</small></span>${gMapaSelo(n)}<i class="gSeta" aria-hidden="true"></i></a></li>`).join('')}</ul>`
}
async function gMapaNo(id){
 adminShell('Mapa de nós',gCarregando())
 await gMapaCarregar()
 if(location.hash!=='#admin/mapa/'+id)return
 const n=gMapa.por[id]
 if(!n)return adminShell('Mapa de nós',`<a class="gVoltar" href="#admin/mapa">Mapa de nós</a>${gVazio('Nó não encontrado','O nó '+esc(id)+' não está nesta versão do mapa.')}`)
 const antes=n.pre.map(x=>gMapa.por[x]),depois=n.depois.map(x=>gMapa.por[x]).sort((a,b)=>(a.profundidade||0)-(b.profundidade||0)||a.i-b.i)
 const todosAntes=gMapaCadeia(id,'pre'),todosDepois=gMapaCadeia(id,'depois')
 const lista=gMapaFiltrados(),base=lista.includes(n)?lista:gMapa.ordem,k=base.indexOf(n)
 const ant=base[k-1],prox=base[k+1]
 const navega=`<div class="gPaginas gMapaNav">${ant?`<a class="flat comSeta" href="#admin/mapa/${esc(ant.id)}">${seta('← '+esc(ant.id))}</a>`:'<span></span>'}<small>${k+1} de ${base.length}${base!==gMapa.ordem?' no filtro':''}</small>${prox?`<a class="flat comSeta" href="#admin/mapa/${esc(prox.id)}">${seta(esc(prox.id)+' →')}</a>`:'<span></span>'}</div>`
 const fato=(k,v)=>v?`<span><small>${k}</small>${v}</span>`:''
 const tipo=gMapaTipo(n)
 adminShell('Mapa de nós',`<a class="gVoltar" href="#admin/mapa">Mapa de nós</a>
 ${gTitulo(esc(n.id)+' · '+esc(n.ramo),esc(n.nome))}
 <div class="gSelos gMapaSelos">${n.nucleo?'<span class="gChip vivo">Núcleo</span>':''}${n.ancora?'<span class="gChip ok">Âncora do diagnóstico</span>':''}${n.ferramenta?'<span class="gChip">Nó ferramenta</span>':''}<span class="gChip">Camada ${esc(n.camada??'?')}</span>${n.nivel!=null?`<span class="gChip">Nível ${esc(n.nivel)}</span>`:''}${tipo?`<span class="gChip">Nó ${tipo}</span>`:''}</div>
 <section class="box gCard">
 ${n.erro?`<div class="gMapaErro"><small>Erro típico</small>${esc(n.erro)}</div>`:''}
 ${gMapaEditais(n)}
 <div class="gFatos">${fato('Camada',esc(gMapa.camadas[n.camada]||''))}${fato('Nível',n.nivel!=null?esc(n.nivel+(n.nivel_nome?' · '+n.nivel_nome:'')):'')}${fato('Editais que citam direto',gMapaPct(n.editais_direto))}${fato('Peso nas provas',gMapaPesoTexto(n))}${fato('Tempo-alvo',n.tempo?n.tempo+' s por questão':'')}${fato('Profundidade',n.profundidade!=null?n.profundidade+(n.profundidade===1?' (ponto de partida)':' na maior cadeia até ele'):'')}${fato('Fontes',esc(gMapaFontes(n).join(', '))+(n.fontes_detalhe?'<br><small>'+n.fontes_detalhe.split('; ').map(esc).join('<br>')+'</small>':''))}${fato('Entrou no mapa por',esc(n.fonte_detalhe))}${fato('Questões de ITA e IME',n.questoes.length?n.questoes.map(esc).join('<br>'):'')}</div>
 ${n.quebrados.length?`<p class="gNota erro">Pré-requisito que não existe no mapa: ${esc(n.quebrados.join(', '))}.</p>`:''}</section>
 <section class="box gCard"><div class="spread"><h2>Vem antes</h2><small>${antes.length} direto${antes.length===1?'':'s'}</small></div>
 ${gMapaMini(antes,'Nenhum. É um ponto de partida do mapa.')}
 ${todosAntes.length>antes.length?`<details class="gDet"><summary>Toda a cadeia antes dele (${todosAntes.length} nós)</summary>${gMapaMini(todosAntes,'')}</details>`:''}</section>
 <section class="box gCard"><div class="spread"><h2>Ele libera</h2><small>${depois.length} direto${depois.length===1?'':'s'}</small></div>
 ${gMapaMini(depois,'Nenhum nó depende dele.')}
 ${todosDepois.length>depois.length?`<details class="gDet"><summary>Tudo que depende dele (${todosDepois.length} nós)</summary>${gMapaMini(todosDepois,'')}</details>`:''}</section>
 ${navega}`)
}
// Funções chamadas pelos botões e campos das telas (dist/eventos.js)
function gGuardarRolagem(){gFiltro.mapaRolagem=scrollY}
function semEnviar(e){e.preventDefault()}
acoes({gGuardarRolagem,gMapaAtalho,gMapaFiltrar,gMapaLimpar,semEnviar})
