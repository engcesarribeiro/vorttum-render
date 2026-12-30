const server=document.querySelector('[name=server]')?.content,app=document.querySelector('#app'),key='vortte3-'+(server||'demo')
const sample={
  "plano": "Comece com cinco questões de porcentagem. Depois da correção, revise os cálculos que errou e refaça a lista sem consultar a teoria. O objetivo é superar 80% em uma nova avaliação.",
  "listas": [
    {
      "titulo": "Porcentagem no dia a dia",
      "teoria": "Porcentagem é uma fração de 100. Para calcular 15% de 200, multiplique 200 por 0,15. O resultado é 30.\n\nPara um aumento de 15%, multiplique o valor inicial por 1,15. Para uma redução de 15%, use 0,85.\n\nEm mudanças sucessivas a base muda. Um aumento de 10% seguido de queda de 10% transforma 100 em 110 e depois em 99.",
      "questoes": [
        {
          "conteudo": "Parte de um total",
          "mecanismos": [
            "contextualização"
          ],
          "dimensoes": [
            "modelagem"
          ],
          "enunciado": "Uma agência recebeu 240 solicitações de crédito. Se 15% foram encaminhadas para revisão, quantas solicitações serão revisadas?",
          "opcoes": [
            "24",
            "30",
            "36",
            "40",
            "48"
          ],
          "correta": 2,
          "resolucao": "10% de 240 são 24. A metade disso, 12, corresponde a 5%. Somando, 15% de 240 são 36 solicitações."
        },
        {
          "conteudo": "Variação relativa",
          "mecanismos": [
            "conversão representacional"
          ],
          "dimensoes": [
            "conversão"
          ],
          "figura": {
            "titulo": "Contas abertas por mês",
            "barras": {
              "Março": 160,
              "Abril": 200
            }
          },
          "enunciado": "Qual foi o crescimento percentual do número de contas abertas de março para abril?",
          "opcoes": [
            "15%",
            "20%",
            "25%",
            "30%",
            "40%"
          ],
          "correta": 2,
          "resolucao": "O aumento foi de 40 contas. A base é março. Dividindo 40 por 160 obtemos 0,25, ou 25%."
        },
        {
          "conteudo": "Desconto",
          "mecanismos": [
            "encadeamento"
          ],
          "dimensoes": [
            "modelagem"
          ],
          "enunciado": "Uma tarifa anual de R$ 360 recebeu desconto de 12,5%. Quanto o cliente pagou?",
          "opcoes": [
            "R$ 305",
            "R$ 315",
            "R$ 320",
            "R$ 325",
            "R$ 345"
          ],
          "correta": 1,
          "resolucao": "12,5% correspondem a \\(1/8\\). A oitava parte de 360 é 45. Restam \\(360 - 45 = 315\\) reais."
        },
        {
          "conteudo": "Valor inicial",
          "mecanismos": [
            "inversão"
          ],
          "dimensoes": [
            "modelagem"
          ],
          "enunciado": "Após um reajuste de 20%, uma mensalidade passou a custar R$ 144. Qual era seu valor antes do reajuste?",
          "opcoes": [
            "R$ 115,20",
            "R$ 118",
            "R$ 120",
            "R$ 124",
            "R$ 126"
          ],
          "correta": 2,
          "resolucao": "O valor final equivale a 120% do inicial. Dividindo 144 por 1,20, obtemos R$ 120."
        },
        {
          "conteudo": "Variações sucessivas",
          "mecanismos": [
            "encadeamento",
            "interdependência"
          ],
          "dimensoes": [
            "profundidade lógica"
          ],
          "enunciado": "O saldo de uma aplicação cresceu 25% e depois caiu 20% sobre o novo valor. Qual foi a variação em relação ao saldo inicial?",
          "opcoes": [
            "Queda de 5%",
            "Queda de 2%",
            "Aumento de 5%",
            "Aumento de 2%",
            "Nenhuma variação"
          ],
          "correta": 4,
          "resolucao": "Os fatores são 1,25 e 0,80. O produto é 1. Por exemplo, R$ 100 passam a R$ 125 e voltam a R$ 100."
        }
      ]
    }
  ]
};
const esc=s=>String(s??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]))
// Seta como bloco à parte: o texto quebra em linhas sozinho e a seta fica ao lado, centralizada, sem cair junto com a última palavra.
const seta=(txt)=>{const s=String(txt);let m=s.match(/^([\s\S]*?\S)(?:\s|&nbsp;)*([→↗])$/);if(m)return`<span class="btnTxt">${m[1]}</span><span class="seta" aria-hidden="true">${m[2]}</span>`;m=s.match(/^←(?:\s|&nbsp;)*(\S[\s\S]*)$/);if(m)return`<span class="seta" aria-hidden="true">←</span><span class="btnTxt">${m[1]}</span>`;return null}
const btn=(txt,fn,cl='')=>{const h=seta(txt);return`<button class="${h?(cl?cl+' ':'')+'comSeta':cl}" type="button" data-ao-click="${fn}">${h||txt}</button>`}
// Busca em menu suspenso: o aluno digita e o menu mostra só o que bate (pensado para centenas de listas, treinos ou dúvidas).
// Reconstrói as opções em vez de esconder, porque o Safari do iPhone ignora option escondida.
const semAcento=s=>String(s??'').normalize('NFD').replace(/[\u0300-\u036f]/g,'').toLowerCase()
function campoBusca(id,dica){return`<input type="search" class="buscaSelect" data-alvo="${id}" placeholder="${esc(dica)}" aria-label="${esc(dica)}" autocomplete="off" enterkeyhint="search" data-ao-input="filtrarSelect('${id}',this.value)"><small class="buscaInfo" id="info_${id}"></small>`}
function filtrarSelect(id,q){const s=document.getElementById(id);if(!s)return
if(!s._todas)s._todas=[...s.querySelectorAll('option')].map(o=>({v:o.value,t:o.textContent,g:o.parentElement.tagName==='OPTGROUP'?o.parentElement.label:'',b:''})).map((o,k)=>({...o,b:semAcento(o.t+' '+o.g+' '+(s.options[k].dataset.busca||''))}))
if(s._todas.some(o=>o.v===s.value))s._ultimo=s.value
const termos=semAcento(q).split(/\s+/).filter(Boolean),ok=s._todas.filter(o=>termos.every(t=>o.b.includes(t))),info=document.getElementById('info_'+id)
if(info)info.textContent=termos.length?(ok.length?`${ok.length} de ${s._todas.length}`:'Nada encontrado. Tente outra palavra.'):''
if(!ok.length){s.innerHTML='<option value="" disabled selected>Nada encontrado</option>';return}
let html='',g=null;ok.forEach(o=>{if(o.g!==g){if(g)html+='</optgroup>';g=o.g;if(g)html+=`<optgroup label="${esc(g)}">`}html+=`<option value="${esc(o.v)}">${esc(o.t)}</option>`});if(g)html+='</optgroup>'
s.innerHTML=html
const alvo=ok.some(o=>o.v===s._ultimo)?s._ultimo:ok[0].v;s.value=alvo
if(alvo!==s._ultimo){s._ultimo=alvo;s.dispatchEvent(new Event('change'))}}
// Mantém o que o aluno digitou quando um trecho da tela é redesenhado (ex.: treino gerando).
function guardarBusca(el){const i=el?.querySelector('.buscaSelect');return i?{v:i.value,f:document.activeElement===i}:null}
function voltarBusca(el,b){if(!b||!b.v)return;const i=el.querySelector('.buscaSelect');if(!i)return;i.value=b.v;filtrarSelect(i.dataset.alvo,b.v);if(b.f)i.focus()}
const clock=s=>[Math.floor(s/60),s%60].map(n=>String(n).padStart(2,'0')).join(':')
const art=()=>{let lines=''
for(let j=0;j<74;j++){let t=j/74*Math.PI*2
let x=215+110*Math.cos(t),y=156+64*Math.sin(t*2)
lines+=`<ellipse cx="${x}" cy="${y}" rx="87" ry="54" transform="rotate(${t*90} ${x} ${y})" stroke-opacity="${.55+.4*Math.cos(t)}"/>`}
return `<svg viewBox="0 0 430 325" fill="none" stroke="#c8f542" stroke-width="1"><g transform="rotate(-22 215 155)">${lines}</g></svg>`}
const logoMarca='<svg width="41" height="36" viewBox="0 0 50 42" aria-hidden="true"><path fill="currentColor" d="M0 1H14L31 30 24 42Z"/><path fill="#acd814" d="M36 1H50L34 27 27 15Z"/></svg><b>VORTTE<small>CONCURSOS</small></b>'
const logo=`<div class="logo">${logoMarca}</div>`
// Tocar no logo leva ao Início (pedido do César, 27/12). No admin, ao Início do admin (gestao.js).
const logoInicio=`<a class="logo logoLink" href="#" data-ao-click="irInicio()" aria-label="Vortte Concursos: ir para o Início">${logoMarca}</a>`
// Sair de uma folha do Método pelo logo ou pelo menu guarda as respostas (auditoria de UX de 30/12, U3): ao voltar,
// ela abre onde parou. Antes perguntava porque as respostas se perdiam (achado Q12).
function irInicio(){fecharMenu();if(typeof largarFolha==='function')largarFolha()
metRun=null;go(0);return false}
function irPara(i){if(typeof largarFolha==='function')largarFolha()
if(typeof metRun!=='undefined')metRun=null;go(i)}
// A tela 6 é a Hoje (auditoria de UX de 30/12, U1): na área do aluno, Início e Método viraram uma tela só, com o botão
// Continuar no topo. go(0) leva para ela. A prévia sem servidor continua com o Início dela.
const telas=['Início','Listas','Treinos','Desempenho','Perfil','Dúvidas','Hoje']
let db={},draft={prova:'Banco do Brasil',cargo:'Agente Comercial',tema:'Porcentagem',entrada:'Do zero',dias:'5',minutos:'60'},run,page='',start=0,runs={}
const token=()=>document.cookie.match(/csrftoken=([^;]+)/)?.[1]
// Avisos dentro da tela (auditoria de UX de 30/12, U13): no lugar da janela cinza do navegador, uma faixa no rodapé que
// some sozinha. Com acao ({rotulo, fn}), a faixa traz um botão (ex.: Desfazer) e fica mais tempo. Leitor de tela anuncia.
let _avisoT=null
function aviso(msg,acao){if(msg==null||msg==='')return;let el=document.querySelector('#avisoTela')
 if(!el){el=document.createElement('div');el.id='avisoTela';el.className='avisoTela';document.body.appendChild(el)}
 el.setAttribute('role',acao?'status':'alert');el.innerHTML=`<span>${esc(String(msg))}</span>`
 if(acao){const b=document.createElement('button');b.type='button';b.textContent=acao.rotulo;b.addEventListener('click',()=>{fecharAviso();acao.fn()});el.appendChild(b)}
 const x=document.createElement('button');x.type='button';x.className='fechaAviso';x.setAttribute('aria-label','Fechar o aviso');x.textContent='✕';x.addEventListener('click',fecharAviso);el.appendChild(x)
 el.hidden=false;clearTimeout(_avisoT);_avisoT=setTimeout(fecharAviso,acao?7000:5000)}
function fecharAviso(){clearTimeout(_avisoT);const el=document.querySelector('#avisoTela');if(el)el.hidden=true}
// Todo pedido ao servidor tem tempo limite e erro de rede vira uma frase clara (achado Q69 da auditoria de 30/12:
// sem isso o app parecia travado). Leituras esperam até 25 s; envios, até 90 s (a IA pode estar respondendo).
async function buscar(url,opts={},ms){const c=new AbortController(),t=setTimeout(()=>c.abort(),ms||((opts.method||'GET')==='GET'?25000:90000))
 try{return await fetch(url,{...opts,signal:c.signal})}
 catch(e){throw Error(e?.name==='AbortError'?'O servidor demorou para responder. Confira sua internet e tente de novo.':'Sem conexão com o servidor. Confira sua internet e tente de novo.')}
 finally{clearTimeout(t)}}
async function api(url,data){let r;try{r=await buscar(url,{method:data?'POST':'GET',headers:{'X-CSRFToken':token(),'Content-Type':'application/json'},body:JSON.stringify(data)})}catch(e){aviso(e.message);throw e}
if(r.redirected){location.href='/entrar/';throw Error('Entre de novo.')}
if(!r.ok){let j={};try{j=await r.json()}catch{}const m=j.erro||(r.status===429?'Muitos pedidos agora. Espere um pouco e tente de novo.':'Não deu certo agora. Confira sua conexão ou entre de novo.');aviso(m);throw Error(m)}return r.json()}
// Dado estragado ou armazenamento cheio no aparelho não derruba o app (achado Q71 da auditoria de 30/12).
// Safari antes do 15.4 (iPhone sem atualizar desde 2021) não tem e.submitter: usa o botão de enviar do formulário (achado Q74).
function botaoDe(e){return e.submitter||e.target.querySelector('button[type=submit],button:not([type]),button.cta')||{}}
function lerLocal(k,padrao){try{const v=localStorage.getItem(k);return v==null?padrao:JSON.parse(v)}catch{return padrao}}
// Depois de "Sair da conta" ou "Excluir conta", nada grava de novo no aparelho (achado V22 da auditoria de 30/12): o
// pagehide da própria saída rodava save() e devolvia o andamento do treino que o limparAparelho tinha acabado de apagar.
let saindo=false
function gravarLocal(k,v){if(saindo)return;try{localStorage.setItem(k,v)}catch{}}
function save(){if(!server)gravarLocal(key,JSON.stringify(db));else gravarLocal(key+'trains',JSON.stringify(db.trains||[]));gravarLocal(key+'run',JSON.stringify(run||null));gravarLocal(key+'runs',JSON.stringify(runs||{}))}
// Menu lateral do aluno: no celular abre pela esquerda (botão no topo); no computador fica fixo à esquerda.
const icones={'Início':'<path d="M3 10.5 12 3l9 7.5"/><path d="M5 9.5V21h14V9.5"/><path d="M10 21v-6h4v6"/>','Hoje':'<path d="M3 10.5 12 3l9 7.5"/><path d="M5 9.5V21h14V9.5"/><path d="M10 21v-6h4v6"/>','Listas':'<path d="M9 6h11M9 12h11M9 18h11"/><path d="M4 6h.01M4 12h.01M4 18h.01"/>','Treinos':'<circle cx="12" cy="12" r="8.5"/><circle cx="12" cy="12" r="4.5"/><circle cx="12" cy="12" r=".6"/>','Dúvidas':'<circle cx="12" cy="12" r="9"/><path d="M9.6 9.3a2.5 2.5 0 0 1 4.8.9c0 1.7-2.4 2.2-2.4 3.8"/><path d="M12 17.2h.01"/>','Desempenho':'<path d="M4 20V4"/><path d="M4 20h16"/><path d="M8 16v-4M12 16V8M16 16v-6"/>','Perfil':'<circle cx="12" cy="8" r="4"/><path d="M4 21c1.2-4 4.3-6 8-6s6.8 2 8 6"/>','Método':'<circle cx="5" cy="18" r="2.2"/><circle cx="12" cy="6" r="2.2"/><circle cx="19" cy="14" r="2.2"/><path d="M6.3 16.2 10.8 7.9M13.5 7.6l4.4 4.6"/>'}
Object.assign(icones,{'Reportes':'<path d="M5 21V4"/><path d="M5 4h11l-2 4 2 4H5"/>','Lotes':'<path d="m12 3 9 5-9 5-9-5 9-5Z"/><path d="m3 13 9 5 9-5"/>','Alunos':'<circle cx="9" cy="8" r="3.5"/><path d="M2.5 20c.9-3.4 3.4-5 6.5-5s5.6 1.6 6.5 5"/><path d="M16 4.6a3.5 3.5 0 0 1 0 6.8"/><path d="M18.5 15.3c1.5.7 2.5 2.3 3 4.7"/>','Questões':'<path d="M14 3H6v18h12V7l-4-4Z"/><path d="M14 3v4h4"/><path d="M9 12h6M9 16h6"/>','Editais':'<path d="M6 3h9l4 4v14H6z"/><path d="M15 3v4h4"/><path d="M9 12h7M9 16h5"/>','Mapa de nós':'<circle cx="6" cy="6" r="2.5"/><circle cx="18" cy="6" r="2.5"/><circle cx="12" cy="18" r="2.5"/><path d="M7.5 8 11 15.8M16.5 8 13 15.8"/>'})
const icone=n=>`<svg viewBox="0 0 24 24" width="20" height="20" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${icones[n]||''}</svg>`
const botaoMenu=id=>`<button type="button" class="abreMenu" data-ao-click="abrirMenu()" aria-label="Abrir menu" aria-expanded="false" aria-controls="${id}"><svg viewBox="0 0 24 24" width="22" height="22" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" aria-hidden="true"><path d="M4 7h16M4 12h16M4 17h16"/></svg></button>`
function menuLateral(p){return`<nav id="menuAluno" class="menuLateral" aria-label="Menu do aluno"><div class="menuTopo"><b>Menu</b><button type="button" class="fechaMenu" data-ao-click="fecharMenu()" aria-label="Fechar menu">✕</button></div>${(server?[6,2,5,3,4]:[0,6,1,2,5,3,4]).map(i=>{const x=telas[i];return`<button type="button" class="${p==x?'active':''}"${p==x?' aria-current="page"':''} data-ao-click="irPara(${i})">${icone(x)}<span>${x}</span></button>`}).join('')}</nav><div class="fundoMenu" data-ao-click="fecharMenu()"></div>`}
function abrirMenu(){document.body.classList.add('menuAberto');document.querySelector('.abreMenu')?.setAttribute('aria-expanded','true');(document.querySelector('.menuLateral .active')||document.querySelector('.menuLateral .fechaMenu'))?.focus()}
function fecharMenu(){if(!document.body.classList.contains('menuAberto'))return;document.body.classList.remove('menuAberto');const b=document.querySelector('.abreMenu');b?.setAttribute('aria-expanded','false');b?.focus()}
// Com o menu lateral aberto no celular, o Tab fica dentro dele (achado Q72 da auditoria de 30/12).
document.addEventListener('keydown',e=>{if(e.key==='Escape')return fecharMenu()
 if(e.key!=='Tab'||!document.body.classList.contains('menuAberto'))return
 const m=document.querySelector('.menuLateral');if(!m||getComputedStyle(m).position!=='fixed')return
 const f=[...m.querySelectorAll('a,button,[tabindex]:not([tabindex="-1"])')].filter(x=>!x.disabled&&x.offsetParent!==null);if(!f.length)return
 const p=f[0],u=f[f.length-1]
 if(e.shiftKey&&document.activeElement===p){e.preventDefault();u.focus()}else if(!e.shiftKey&&document.activeElement===u){e.preventDefault();p.focus()}
 else if(!m.contains(document.activeElement)){e.preventDefault();p.focus()}})
// Aluno de teste do admin: faixa no topo para voltar à conta de quem entrou.
const modoTeste=!!document.querySelector('meta[name=teste]')
const faixaTeste=()=>modoTeste?`<div class="faixaTeste" role="status"><span><b>Aluno teste.</b> Nada aqui entra nos números do admin.</span><button type="button" data-ao-click="voltarConta(this)">Voltar para minha conta</button></div>`:''
async function voltarConta(b){b.disabled=true;try{const r=await buscar('/aluno-teste/voltar/',{method:'POST',headers:{'X-CSRFToken':token()}});const j=await r.json();location.href=j.url||'/entrar/'}catch{location.href='/entrar/'}}
function shell(html,p=''){const outra=page!==p;page=p;document.body.classList.remove('menuAberto');app.innerHTML=`${faixaTeste()}<header>${p?`<div class="marca">${botaoMenu('menuAluno')}${logoInicio}</div>`:db.profile?logoInicio:logo}<div class="row">${canManage?'<a class="adminLink" href="#admin">Admin</a>':''}${server&&db.conta?`<button class="account conta" data-ao-click="irPara(4)" aria-label="Abrir meu perfil">${avatar(db.conta,'mini')}<span>${esc(db.conta.nome||db.conta.usuario)}</span></button>`:`<div class="account"><i class="dot"></i>${server?'Área do aluno':'Prévia privada'}</div>`}</div></header>${p?`<div class="comMenu">${menuLateral(p)}<main>${html}</main></div>`:`<main>${html}</main>`}`;window.scrollTo(0,0)
// Alternativa escolhida também para leitor de tela, e o foco vai para o título quando a tela muda (achado Q72).
app.querySelectorAll('button.opt').forEach(b=>b.setAttribute('aria-pressed',String(b.classList.contains('chosen'))))
if(outra){const t=app.querySelector('main h1,main h2');if(t){t.setAttribute('tabindex','-1');t.focus({preventScroll:true})}}}
function correspondeBB(p){
 const norm=s=>String(s).toLowerCase().normalize('NFD').replace(/[\u0300-\u036f]/g,'').replace(/[^a-z0-9 ]/g,' ').trim().split(/ +/).join(' ')
 return p?.prova==='Banco do Brasil'&&['agente comercial','escriturario agente comercial','escriturario comercial'].includes(norm(p.cargo))
}
// Alvo do aluno: o concurso e o cargo do cadastro; sem edital na base, diz por onde ele estuda até o edital entrar.
function alvoDoAluno(){const m=db.metodo,p=db.profile||{},cc=[p.prova,p.cargo].filter(Boolean).join(' · ')
if(!cc)return m?.alvo_nome||'';return p.edital===false&&m?.alvo_nome?`${cc} · por enquanto pelo ${m.alvo_nome}`:cc}
// Cadastro inicial na área do aluno (27/12, pedido do César): concurso e cargo da base de editais, que vira o
// alvo do Método (o mapa sai do edital). Fora da base, ele escreve o concurso e o cargo e estuda por uma área
// até o edital entrar. Depois o ritmo: horas por semana (estimativa; 1 ciclo de pomodoros = 1 hora) e a data
// da prova, opcional, para as previsões (core/previsao.py). Quem já tem alvo só responde o ritmo; o alvo se
// troca na tela Hoje, sem perder progresso.
let alvosCadastro=null
const FORA='__fora'
// Concurso e cargo numa lista só (auditoria de UX de 30/12, U9): a caixa embaixo só aparece para quem não achou o seu.
function caixaCargo(f){const a=draft,o=f.querySelector('#selConcurso').value,box=f.querySelector('#cargoBox')
if(o!==FORA){box.innerHTML=o?'<p class="hint">Seu mapa de estudo sai do edital deste concurso.</p>':'';return}
if(o===FORA){const areas=alvosCadastro.filter(x=>x.tipo==='area').sort((x,y)=>(y.id==='nucleo')-(x.id==='nucleo'))
box.innerHTML=`<label class="section" for="concursoLivre">Concurso</label><input id="concursoLivre" name="concurso" required maxlength="150" value="${esc(a.concurso||'')}" placeholder="Ex.: Banco do Brasil"><label class="section" for="cargoLivre">Cargo</label><input id="cargoLivre" name="cargo" required maxlength="150" value="${esc(a.cargoLivre||'')}" placeholder="Ex.: Escriturário">
<label class="section" for="selArea">Enquanto o seu edital não entra na base, estudar por</label><select id="selArea">${areas.map(x=>`<option value="${esc(x.id)}"${x.id===a.alvo?' selected':''}>${esc(x.nome)} (${esc(x.descricao)})</option>`).join('')}</select><p class="hint">A gente vai buscar o edital do seu concurso. Quando ele entrar, seu mapa passa a seguir o edital, e o que você já estudou continua valendo.</p>`;return}}
function hojeISO(){const d=new Date();return new Date(d.getTime()-d.getTimezoneOffset()*6e4).toISOString().slice(0,10)}
function horasDoPerfil(p){p=p||{};if(+p.horas_semana)return +p.horas_semana;return +p.dias&&+p.minutos?Math.max(1,Math.round(p.dias*p.minutos/60)):''}
// Previsão pelo ritmo (core/previsao.py): quanto falta para fechar o mapa e, com a data da prova, quantos ciclos por semana.
function diaBR(iso){return iso?iso.slice(0,10).split('-').reverse().join('/'):''}
function numBR(x){return String(x).replace('.',',')}
function linhasPrevisao(v){if(!v)return[]
if(!v.ciclos)return['Você fechou o conteúdo do seu mapa. Agora é seguir nas revisões.']
const ls=[`Faltam cerca de <b>${v.ciclos} ciclos de pomodoros</b> (${v.ciclos} horas) para fechar o conteúdo do seu mapa: ${v.nos_faltam} de ${v.nos_total} nós ainda não dominados.`]
if(v.semanas)ls.push(`No seu ritmo de ${v.horas_semana} ${v.horas_semana===1?'hora':'horas'} por semana, são cerca de <b>${v.semanas} ${v.semanas===1?'semana':'semanas'}</b>, até ${diaBR(v.termina_em)}.`)
const pr=v.prova
if(pr&&pr.dias<=0)ls.push('A data da prova que você colocou já passou. Atualize no Perfil.')
else if(pr&&pr.ciclos_semana){ls.push(`Para fechar até a prova, em ${diaBR(pr.data)}, seriam <b>${pr.ciclos_semana} ciclos por semana</b>, cerca de ${numBR(pr.ciclos_dia)} por dia.`)
if(pr.da_tempo===true)ls.push('Seu ritmo dá conta.')
else if(pr.da_tempo===false)ls.push(`Seu ritmo de hoje não fecha a tempo: faltam ${pr.ciclos_semana-v.horas_semana} horas por semana.`)}
return ls}
function basePrevisao(v){return v.base==='sua'?`Conta feita com a sua média: ${numBR(v.por_folha)} pomodoros por folha, mais as revisões.`:'Até você aprovar 3 folhas, a conta usa um padrão: 3 em cada 10 folhas são refeitas, e cada uma custa 2 pomodoros a mais. Depois, usa a sua média.'}
// Ritmo em um toque (auditoria de UX de 30/12, U9): saiu do cadastro e virou botões prontos. A data da prova fica no Perfil.
function conviteRitmo(){return`<p>Quantas horas por semana você estuda? Com isso o app mostra em quantas semanas você fecha o conteúdo.</p><div class="row wrap chipsRitmo">${[3,5,10,15].map(h=>btn(h===15?'15 h ou mais':h+' h','salvarRitmo('+h+',this)','flat')).join('')}</div><p class="hint">Uma estimativa basta. Dá para mudar depois no Perfil, onde também fica a data da prova.</p>`}
async function salvarRitmo(h,b){b.disabled=true;const p=db.profile||{}
try{db=await api('/dados/',{horas_semana:String(h),...(p.prova_data?{prova_data:p.prova_data}:{})});save();go(6)}catch{b.disabled=false}}
function cartaoPrevisao(){const v=db.previsao;if(!v)return''
if(!v.horas_semana)return`<div class="box"><b class="cap">Previsão</b>${conviteRitmo()}</div>`
// Previsão em uma frase (auditoria de UX de 30/12, U18); o resto da conta fica em "Como a conta é feita".
const frase=!v.ciclos?'Você fechou o conteúdo do seu mapa. Agora é seguir nas revisões.':v.semanas?`No seu ritmo, você fecha o conteúdo em cerca de <b>${v.semanas} ${v.semanas===1?'semana':'semanas'}</b>, até ${diaBR(v.termina_em)}.`:linhasPrevisao(v)[0]
const pr=v.prova,alerta=pr&&pr.dias<=0?'A data da prova que você colocou já passou. Atualize no Perfil.':pr&&pr.da_tempo===false?`Para chegar a tempo da prova, seriam ${pr.ciclos_semana} ciclos por semana.`:''
return`<div class="box"><b class="cap">Previsão</b><p>${frase}</p>${alerta?`<p class="bad">${alerta}</p>`:''}${v.ciclos?`<details class="saibaMais"><summary>Como a conta é feita</summary>${linhasPrevisao(v).map(l=>`<p>${l}</p>`).join('')}${!v.diagnostica_feita?'<p class="hint">Antes da diagnóstica, a conta parte do zero. O que você já sabe sai da conta depois dela.</p>':''}${!v.prova?`<p class="hint">Tem a data da prova? Coloque no Perfil para ver quantos ciclos por semana você precisa.</p>`:''}<p class="hint">${basePrevisao(v)}</p></details>`:''}</div>`}
function cicloFeitos(){const n=db.metodo?.sessoes||0;return n?`${n} ${n===1?'ciclo de pomodoros feito':'ciclos de pomodoros feitos'}`:'Nenhum ciclo de pomodoros feito ainda'}
// Cadastro em 1 etapa (auditoria de UX de 30/12, U9): quem chega escolhe só o concurso e começa. As horas por semana
// e a data da prova saíram daqui: viram botões prontos na tela Hoje (conviteRitmo) e continuam no Perfil (etapa 2).
async function cadastroAluno(step){const temAlvo=!!db.metodo?.alvo,a=draft
if(!step)step=temAlvo?2:1
if(step===1&&!alvosCadastro){shell('<div class="narrow box"><span class="pulso"></span>Carregando…</div>');try{alvosCadastro=(await api('/fila/alvos/')).alvos}catch{return}}
const etapas=1,n=1
if(a.horas===undefined)a.horas=horasDoPerfil(db.profile)
if(a.prova_data===undefined)a.prova_data=db.profile?.prova_data||''
let concursos=[]
if(step===1)concursos=alvosCadastro.filter(x=>x.tipo==='concurso').sort((x,y)=>x.orgao.localeCompare(y.orgao,'pt-BR')||x.cargo.localeCompare(y.cargo,'pt-BR'))
const atual=(alvosCadastro||[]).some(x=>x.id===a.alvo&&x.tipo==='concurso')?a.alvo:(a.alvo&&a.alvo===a.alvoFora?FORA:'')
shell(`<section class="setup"><div class="art"><div class="cap"><i class="line"></i>Exatas para concursos</div><h2>Seu estudo.<br><em>Um ciclo de cada vez.</em></h2>${art()}<footer>VORTTE &nbsp; / &nbsp; Matemática</footer></div><form id="profile" class="form"><div class="spread"><b class="cap">Sua preparação</b></div>
${step===1?`<h1>Qual é o seu concurso?</h1><p>O seu mapa de matemática é montado pelo edital dele.</p>
<label class="section" for="selConcurso">Concurso e cargo</label>${campoBusca('selConcurso','Digite o órgão, o cargo ou a banca')}<select id="selConcurso"><option value=""${atual?'':' selected'} disabled>Escolha o seu concurso</option>${concursos.map(x=>`<option value="${esc(x.id)}"${x.id===atual?' selected':''}>${esc(x.orgao)} · ${esc(x.cargo)} · ${esc(x.banca)} ${esc(x.ano)}</option>`).join('')}<option value="${FORA}"${atual===FORA?' selected':''}>Meu concurso não está na lista</option></select><div id="cargoBox"></div>`:
`<h1>Quanto tempo você tem?</h1><p>${temAlvo?`Seu concurso: <b>${esc(alvoDoAluno())}</b>. Para trocar, use o cartão do seu alvo na tela Hoje.`:'Uma estimativa já basta. Dá para mudar depois no Perfil.'}</p>
<div class="box"><b>Por que informar?</b><br><small>Com as suas horas por semana, o app prevê em quantas semanas você fecha o conteúdo. Com a data da prova, mostra quantos ciclos por semana você precisa para chegar lá a tempo. Os dois são opcionais, mas sem as horas não tem previsão.</small></div>
<label class="section" for="horasSemana">Horas de estudo por semana (opcional)</label><input id="horasSemana" name="horas" type="number" min="1" max="100" inputmode="numeric" value="${esc(a.horas)}" placeholder="Ex.: 10">
<p class="hint">Uma estimativa basta. Some a semana toda: tem dia que rende mais, tem dia que rende menos.</p>
<label class="section" for="provaData">Data da prova (opcional)</label><input id="provaData" name="prova_data" type="date" min="${hojeISO()}" value="${esc(a.prova_data)}">
<div id="pomo" class="box"></div>`}
<button class="cta full comSeta">${seta((step===1?'Começar':db.profile?'Salvar':'Começar')+' →')}</button>${db.profile?btn('Cancelar','go(4)','full'):''}</form></section>`)
const f=document.querySelector('#profile')
if(step===1){const sel=f.querySelector('#selConcurso');sel.onchange=()=>caixaCargo(f);caixaCargo(f)}
if(step===2){f.oninput=()=>{const h=+f.horas.value;document.querySelector('#pomo').innerHTML=(h>0?`<b>${h} ${h===1?'ciclo':'ciclos'} de pomodoros por semana</b><br>`:'')+'<small>1 ciclo = 1 hora = 2 pomodoros de 25 min, com pausa de 5 min.</small>'};f.oninput()}
f.onsubmit=async e=>{e.preventDefault()
if(step===1){const o=f.querySelector('#selConcurso').value
if(!o)return aviso('Escolha o concurso.')
if(o===FORA){a.concurso=f.querySelector('#concursoLivre').value.trim();a.cargoLivre=f.querySelector('#cargoLivre').value.trim();if(!a.concurso||!a.cargoLivre)return aviso('Escreva o concurso e o cargo.');a.alvo=a.alvoFora=f.querySelector('#selArea').value}
else{a.alvo=o;a.alvoFora=''}
const dados={alvo:a.alvo,...(a.alvoFora?{concurso:a.concurso,cargo:a.cargoLivre}:{}),...(db.profile?.horas_semana?{horas_semana:String(db.profile.horas_semana)}:{}),...(db.profile?.prova_data?{prova_data:db.profile.prova_data}:{})};botaoDe(e).disabled=true
try{db=await api('/dados/',dados);db.trains=[];met=null;save();go(6)}finally{botaoDe(e).disabled=false}
return}
a.horas=String(f.horas.value);a.prova_data=f.prova_data.value
if(a.prova_data&&a.prova_data<hojeISO())return aviso('A data da prova já passou.')
const novo=!db.profile,dados={horas_semana:a.horas,prova_data:a.prova_data,...(temAlvo?{}:{alvo:a.alvo,...(a.alvoFora?{concurso:a.concurso,cargo:a.cargoLivre}:{})})};botaoDe(e).disabled=true
try{db=await api('/dados/',dados);db.trains=[];met=null;save();go(novo?6:4)}finally{botaoDe(e).disabled=false}}}
function setup(step=1){
if(server)return cadastroAluno()
let a=draft
shell(`<section class="setup"><div class="art"><div class="cap"><i class="line"></i>Exatas para concursos</div><h2>Seu estudo.<br><em>No seu ritmo.</em></h2>${art()}<footer>VORTTE &nbsp; / &nbsp; Matemática</footer></div><form id="profile" class="form"><div class="spread"><b class="cap">Sua preparação</b><span>Etapa ${step} de 2</span></div><div class="bar"><i style="width:${step*50}%"></i></div>
${step==1?`<h1>Qual é o seu objetivo?</h1><p>Escolha a prova e como quer começar a estudar.</p>
<label class="section" for="prova">Concurso</label><select name="prova" id="prova">${['Banco do Brasil','Caixa Econômica Federal','Banco do Nordeste','Banco da Amazônia','Banrisul','Banese','Banpará'].map(x=>'<option '+(x===a.prova?'selected':'')+'>'+x+'</option>').join('')}</select>
<label class="section" for="cargo">Cargo</label><input id="cargo" name="cargo" required maxlength="100" value="${esc(a.cargo)}" placeholder="Informe o cargo">
<div class="section">Como você quer começar?</div>${['Do zero','Já estudo'].map((x,i)=>`<label class="choice"><input type="radio" name="entrada" value="${x}" ${a.entrada==x?'checked':''}><span><b>${x}</b><small>${i?'Quero começar resolvendo questões.':'Quero aprender a teoria antes de praticar.'}</small></span></label>`).join('')}`:
`<h1>Qual é o seu ritmo?</h1><p>Uma estimativa já é suficiente para começar.</p><label class="section">Primeiro assunto</label><input name="tema" required maxlength="100" value="${esc(a.tema)}">
<div class="row"><label><span class="section">Dias por semana</span><input name="dias" type="number" min="1" max="7" required value="${a.dias}"></label><label><span class="section">Minutos por dia</span><input name="minutos" type="number" min="25" max="1440" required value="${a.minutos}"></label></div><div id="pomo" class="box"></div><small>${server?'Seu pedido será enviado para a equipe preparar o material com IA.':correspondeBB(a)?'A prévia inclui um simulado autoral de 10 questões baseado no perfil do Banco do Brasil. Sem chamada de API.':'Nesta prévia, teste uma lista de exemplo de porcentagem criada por IA ou importe um plano. Nenhuma API será chamada.'}</small>`}
<button class="cta full comSeta">${seta((step==1?'Continuar':server?'Solicitar meu plano':'Abrir prévia')+' →')}</button>${step==2?btn('← Voltar','setup()','full'):''}${step==1&&db.profile?btn('Cancelar','go(4)','full'):''}</form></section>`)
const f=document.querySelector('#profile')
if(step===1) f.prova.onchange=()=>f.cargo.value=({'Banco do Brasil':'Agente Comercial','Caixa Econômica Federal':'Técnico Bancário Novo','Banco do Nordeste':'Analista Bancário 1','Banco da Amazônia':'Técnico Bancário','Banrisul':'Escriturário','Banese':'Técnico Bancário I'})[f.prova.value]||''
else{f.oninput=()=>document.querySelector('#pomo').innerHTML='<b>'+Math.floor((+f.minutos.value+5)/30)*f.dias.value+' pomodoros por semana</b><br><small>25 min de foco e 5 min entre blocos completos.</small>';f.oninput()}
f.onsubmit=async e=>{e.preventDefault();Object.assign(a,Object.fromEntries(new FormData(f)));if(!a.cargo.trim()||!a.tema.trim())return aviso('Preencha os campos.');if(step===1)return setup(2)
botaoDe(e).disabled=true
try{
if(!server&&correspondeBB(a))await carregarBB()
const material=!server&&correspondeBB(a)?bb.modelo:sample
db=server?await api('/dados/',a):{profile:a,plan:material.plano,lists:material.listas.map((l,i)=>({...l,id:i+1})),history:[],example:true};save();go(0)}finally{botaoDe(e).disabled=false}}
}
// Treino livre por nó e folha (core/treino_livre.py): o aluno escolhe o assunto (nível Kumon do mapa), a folha
// (A, B ou C) e, se quiser, até max_nos nós do assunto. Sem nó escolhido, o app escolhe.
// Antes de tudo escolhe o escopo: só o alvo dele (padrão) ou todo o mapa (27/12).
const situacaoNo={dominado:' · dominado',andamento:' · estudando'}
function catalogoTreino(){return db.assuntos_treino||{assuntos:[],folhas:{},max_nos:5,max_questoes:20}}
const campoTreino=(f,n)=>f.querySelector(`[name=${n}]`)
const escopoTreino=f=>f.querySelector('[name=escopo]:checked')?.value||'alvo'
function assuntosDo(escopo){const c=catalogoTreino();return escopo==='mapa'?(c.assuntos_mapa||c.assuntos):c.assuntos}
const opcoesAssunto=escopo=>assuntosDo(escopo).map(a=>`<option value="${esc(a.assunto)}">${a.numero?'Nível '+a.numero+' · ':''}${esc(a.assunto)} (${a.nos.length} ${a.nos.length===1?'nó':'nós'})</option>`).join('')
function nosDoAssunto(f){const c=catalogoTreino(),a=assuntosDo(escopoTreino(f)).find(x=>x.assunto===campoTreino(f,'assunto').value),box=f.querySelector('#nosBox');if(!box)return
const marcados=new Set([...f.querySelectorAll('[name=no]:checked')].map(x=>x.value))
box.innerHTML=a?`<p class="hint">Opcional: escolha até ${c.max_nos} nós. Sem escolha, o app pega até ${c.max_nos} deste assunto, primeiro os que você já estuda no Método.</p><div class="grid gridAssuntos">${a.nos.map(n=>`<label class="choice"><input type="checkbox" name="no" value="${esc(n.id)}"${marcados.has(n.id)?' checked':''}><span><b>${esc(n.nome)}</b><small>${situacaoNo[n.situacao]||''}</small></span></label>`).join('')}</div>`:''}
function formTreino(){const c=catalogoTreino()
if(!c.assuntos.length&&!(c.assuntos_mapa||[]).length)return'<p class="hint">Ainda não há assuntos para treinar.</p>'
const esc0=c.assuntos.length?'alvo':'mapa',nomesEscopo={alvo:'Só os níveis e nós que o seu alvo pede',mapa:'Todos os níveis do método, com todos os nós'}
// Formulário enxuto (auditoria de UX de 30/12, U8): só o assunto à vista; nome, onde treinar, nós, folha e quantidade
// ficam em "Mais opções", com os padrões de antes (nome automático, do meu alvo, o app escolhe os nós, folha A, 10).
return`<form id="freeTrain"><label class="section" for="assuntoTreino">Assunto</label><select id="assuntoTreino" name="assunto">${opcoesAssunto(esc0)}</select><details class="maisOpcoes"${editando?' open':''}><summary>Mais opções</summary><label class="section" for="tituloTreino">Nome do treino (opcional)</label><input id="tituloTreino" name="titulo" maxlength="120" placeholder="Sem nome, o app dá um, como: Porcentagem · Folha A: Base · 30/12"><div class="section">Onde treinar</div>${['alvo','mapa'].map(x=>`<label class="choice"><input type="radio" name="escopo" value="${x}"${x===esc0?' checked':''}><span><b>${esc((c.escopos||{})[x]||(x==='alvo'?'Do meu alvo':'Todo o mapa'))}</b><small>${nomesEscopo[x]}</small></span></label>`).join('')}<label class="section">Assuntos menores (nós)</label><div id="nosBox"></div><div class="section">Folha</div>${['A','B','C'].map((x,k)=>`<label class="choice"><input type="radio" name="folha" value="${x}"${k?'':' checked'}><span><b>${esc((c.folhas[x]||'Folha '+x).split(' · ')[0])}</b><small>${esc((c.folhas[x]||'').split(' · ').slice(1).join(' · '))}</small></span></label>`).join('')}<label class="section" for="qtdTreino">Quantidade de questões</label><input id="qtdTreino" name="quantidade" type="number" min="1" max="${c.max_questoes}" value="10"></details><button class="cta full">${editando?'Salvar e gerar de novo':'Gerar treino'}</button>${editando?btn('Cancelar edição','cancelarEdicao()','full'):''}</form>`}
// Treino rápido (auditoria de UX de 30/12, U8): 1 toque, 10 questões da folha A dos nós que ele estuda agora no Método.
// O assunto é o primeiro do alvo com nó em andamento; sem nenhum, o primeiro com nó ainda não dominado.
function escolhaRapida(){const as=assuntosDo('alvo').length?assuntosDo('alvo'):assuntosDo('mapa'),max=catalogoTreino().max_nos||5
const a=as.find(x=>x.nos.some(n=>n.situacao==='andamento'))||as.find(x=>x.nos.some(n=>n.situacao!=='dominado'))||as[0]
if(!a)return null;return{assunto:a.assunto,nos:a.nos.filter(n=>n.situacao==='andamento').slice(0,max).map(n=>n.id),escopo:assuntosDo('alvo').includes(a)?'alvo':'mapa'}}
function cartaoTreinoRapido(){const e=escolhaRapida();if(!e)return''
return`<div class="box dark treinoRapido"><b class="tag" style="color:#18212b">TREINO RÁPIDO</b><h2>10 questões de ${esc(e.assunto)}</h2><p>${e.nos.length?'Dos assuntos que você estuda agora no Método.':'Do próximo assunto do seu mapa.'} A IA prepara em 1 a 4 minutos e você pode sair da tela enquanto isso.</p>${btn('Começar um treino rápido →','treinoRapido(this)','cta')}</div>`}
async function treinoRapido(b){const e=escolhaRapida();if(!e)return;b.disabled=true
try{const j=await chamarTreinos('/treinos/',{titulo:'',escopo:e.escopo,assuntos:[e.assunto],nos:e.nos,folha:'A',quantidade:10});db.treinos=semExcluidos(j.treinos);selTreino=j.id||null;go(2);document.querySelector('#treinosBox')?.scrollIntoView({behavior:'smooth'})}catch(err){aviso(err.message);b.disabled=false}}
function ligarTreino(f,t){const c=catalogoTreino();campoTreino(f,'assunto').onchange=()=>{f.querySelectorAll('[name=no]').forEach(x=>x.checked=false);nosDoAssunto(f)}
const trocarEscopo=e=>{const r=f.querySelector(`[name=escopo][value=${e}]`);if(r)r.checked=true;campoTreino(f,'assunto').innerHTML=opcoesAssunto(escopoTreino(f))}
f.querySelectorAll('[name=escopo]').forEach(x=>x.onchange=()=>{const antes=campoTreino(f,'assunto').value;trocarEscopo(x.value);if(assuntosDo(x.value).some(y=>y.assunto===antes))campoTreino(f,'assunto').value=antes;f.querySelectorAll('[name=no]').forEach(y=>y.checked=false);nosDoAssunto(f)})
if(t){campoTreino(f,'titulo').value=t.titulo||'';campoTreino(f,'quantidade').value=t.quantidade??10
if(t.escopo==='mapa'||t.escopo==='alvo')trocarEscopo(t.escopo)
const a=(t.assuntos||[]).map(x=>typeof x==='string'?x:x.assunto).find(x=>assuntosDo(escopoTreino(f)).some(y=>y.assunto===x));if(a)campoTreino(f,'assunto').value=a
if(t.folha)f.querySelectorAll('[name=folha]').forEach(x=>x.checked=x.value===t.folha)}
nosDoAssunto(f);const es=new Set(t?.escolhidos||[]);f.querySelectorAll('[name=no]').forEach(x=>x.checked=es.has(x.value))
f.oninput=f.onchange=()=>guardarRascunho(f);guardarRascunho(f)
f.onsubmit=e=>{e.preventDefault();const nos=[...f.querySelectorAll('[name=no]:checked')].map(x=>x.value),folha=f.querySelector('[name=folha]:checked')?.value
if(nos.length>c.max_nos)return aviso(`Escolha até ${c.max_nos} nós.`);if(!folha)return aviso('Escolha a folha.')
pedirTreino(f,{titulo:campoTreino(f,'titulo').value.trim(),escopo:escopoTreino(f),assuntos:[campoTreino(f,'assunto').value],nos,folha,quantidade:Math.min(Math.max(1,+campoTreino(f,'quantidade').value||10),c.max_questoes)},t?t.id:null)}}
let selLista=-1
const rotuloLista={diagnostico:'DIAGNÓSTICO',plano:'PLANO',extra:'EXTRA'}
function gruposListas(){const g={},conta={},nome={diagnostico:'Diagnóstico',plano:'Plano',extra:'Extras'};(db.lists||[]).forEach((l,j)=>{const t=l.tipo||'plano';(g[nome[t]||'Plano']=g[nome[t]||'Plano']||[]).push([l,j,conta[t]=(conta[t]||0)+1])});return g}
function cardLista(j){const l=(db.lists||[])[j];if(!l)return'';const h=db.history||[],n=(db.lists||[]).slice(0,j+1).filter(x=>(x.tipo||'plano')===(l.tipo||'plano')).length,feito=h.some(x=>x.id===l.id)
return`<div class="box spread wrap"><div><small>${rotuloLista[l.tipo]||'PLANO'} · LISTA ${n} · ${l.questoes.length} questões</small><h3>${esc(l.titulo)}</h3><small>${feito?'Concluída':runs[l.id]?'Em andamento':'Disponível'}</small></div>${btn('Abrir →','openList('+j+')','flat')}</div>`}
function escolherLista(v){selLista=+v;const c=document.querySelector('#cardLista');if(c)c.innerHTML=cardLista(selLista)}
function treinoListas(){return(db.treinos||[]).filter(t=>t.lista).map(t=>t.lista)}
function resumoTreino(t){if(t.folha)return`<p>Assunto: ${esc((t.assuntos||[]).join(', '))}${t.escopo==='mapa'?' · todo o mapa':''}</p><p>Nós: ${esc((t.nos_nomes||[]).map(n=>n.nome).join(' · '))}</p><p>${esc((catalogoTreino().folhas[t.folha]||'Folha '+t.folha).split(' · ')[0])} · ${t.quantidade} questões</p>`
return`${t.materias?.length?`<p>Matérias: ${esc(t.materias.join(', '))}</p>`:''}<p>Assuntos: ${esc((t.assuntos||[]).map(a=>typeof a==='string'?a:a.assunto).join(', '))}</p><p>Níveis: ${(t.niveis||[]).join(', ')} · ${t.quantidade} questões</p>`}
let selTreino=null
function statusTreino(t){if(t.status==='gerando')return'gerando com IA';if(t.status==='erro'||!t.lista)return'não foi gerado';const f=(db.history||[]).filter(x=>x.id===t.lista.id).at(-1);return runs[t.lista.id]?'em andamento':f?`feito · ${f.score}/${f.n}`:'pronto'}
function escolherTreino(v){selTreino=+v;const c=document.querySelector('#cardTreino');if(c)c.innerHTML=cardTreino((db.treinos||[]).find(t=>t.id===selTreino))}
// Treinos em cartões (auditoria de UX de 30/12, U23): os 3 últimos aparecem como cartões com Começar; os outros ficam em
// "Ver todos", com a busca e o menu de antes. Um treino aparece num lugar só, para os ids dos menus não repetirem.
function cardsTreinos(){const todos=(db.treinos||[]).filter(t=>!excluindo.has(t.id));if(!todos.length)return'<p>Você ainda não criou um treino livre.</p>'
const topo=todos.slice(0,3),ts=todos.slice(3),cartoes=topo.map(t=>`<div class="cartaoTreino" data-treino="${t.id}">${cardTreino(t)}</div>`).join('')
if(!ts.length)return`<h2 class="tituloTreinos">Seus treinos</h2>${cartoes}`
if(!ts.some(t=>t.id===selTreino))selTreino=ts[0].id
return`<h2 class="tituloTreinos">Seus treinos</h2>${cartoes}<details class="box verTodos"${ts.some(t=>t.id===selTreino)&&document.querySelector('.verTodos[open]')?' open':''}><summary>Ver todos (${todos.length})</summary>`+`<label class="section" for="selTreino">Mais treinos (${ts.length})</label>${campoBusca('selTreino','Digite o nome do treino ou um assunto')}<select id="selTreino" data-ao-change="escolherTreino(this.value)">${ts.map(t=>`<option value="${t.id}"${t.id===selTreino?' selected':''} data-busca="${esc([...(t.materias||[]),...(t.assuntos||[]).map(a=>typeof a==='string'?a:a.assunto),...(t.nos_nomes||[]).map(n=>n.id+' '+n.nome)].join(' '))}">${esc(t.titulo)} · ${statusTreino(t)}</option>`).join('')}</select><div id="cardTreino">${cardTreino(ts.find(t=>t.id===selTreino))}</div></details>`}
function cardTreino(t){const h=db.history||[];{if(t.status==='gerando')return`<div class="box cardTreino">${menuTreino(t)}<small>TREINO LIVRE · GERANDO COM IA</small><h3>${esc(t.titulo)}</h3>${resumoTreino(t)}<small><span class="pulso"></span>Leva de 1 a 4 minutos. Pode sair desta tela, o treino continua sendo gerado.</small></div>`
if(t.status==='erro'||!t.lista)return`<div class="box cardTreino">${menuTreino(t)}<small>TREINO LIVRE · NÃO FOI GERADO</small><h3>${esc(t.titulo)}</h3>${resumoTreino(t)}<p class="bad">${esc(t.erro||'Falha na geração.')}</p><div class="botoesTreino">${btn('Tentar de novo',"tentarTreino("+t.id+")",'flat')}</div></div>`
const l=t.lista,feito=h.filter(x=>x.id===l.id).at(-1),id=JSON.stringify(l.id)
return`<div class="box cardTreino">${menuTreino(t)}<small>TREINO LIVRE · ${l.questoes.length} questões</small><h3>${esc(t.titulo)}</h3><small>${runs[l.id]?'Em andamento':feito?`Feito · ${feito.score} de ${feito.n} acertos`:'Pronto para começar'}</small><div class="botoesTreino">${btn(runs[l.id]?'Retomar →':feito?'Refazer →':'Começar →',"openTrainById("+id+")",'cta')}${feito?btn('Ver resoluções',"verEntrega("+id+")",'flat'):''}</div></div>`}}
// Menu de 3 pontos no canto do card (layout A, César 28/12/2026): Renomear, Editar e gerar de novo e Excluir treino.
// Fecha ao tocar fora, numa opção, com Esc ou Tab; setas, Home e End andam entre as opções.
function menuTreino(t){const it=(acao,txt,cl='')=>`<button type="button" role="menuitem" tabindex="-1"${cl?` class="${cl}"`:''} data-ao-click="opcaoTreino('${acao}',${t.id})">${txt}</button>`
return`<div class="menuTreino"><button type="button" class="tresPontos" aria-label="Mais opções do treino" title="Mais opções" aria-haspopup="menu" aria-expanded="false" aria-controls="menuTreino${t.id}" data-ao-click="alternarMenuTreino(this)"><svg viewBox="0 0 24 24" width="22" height="22" fill="currentColor" aria-hidden="true"><circle cx="5" cy="12" r="2"/><circle cx="12" cy="12" r="2"/><circle cx="19" cy="12" r="2"/></svg></button><div class="menuTreinoLista" id="menuTreino${t.id}" role="menu" aria-label="Opções do treino" hidden>${it('renomear','Renomear')}${t.status!=='gerando'?it('editar','Editar e gerar de novo'):''}<div class="divisor" role="separator"></div>${it('excluir','Excluir treino','perigo')}</div></div>`}
function fecharMenusTreino(foco){document.querySelectorAll('.menuTreinoLista:not([hidden])').forEach(m=>{m.hidden=true;const b=m.parentElement.querySelector('.tresPontos');b?.setAttribute('aria-expanded','false');if(foco)b?.focus()})}
function alternarMenuTreino(b){const m=b.parentElement.querySelector('.menuTreinoLista'),abrir=m.hidden;fecharMenusTreino();if(!abrir)return
m.hidden=false;b.setAttribute('aria-expanded','true');m.querySelector('[role=menuitem]')?.focus()}
function opcaoTreino(acao,id){fecharMenusTreino();({renomear:renomearTreino,editar:editarTreino,excluir:excluirTreino})[acao]?.(id)}
document.addEventListener('click',e=>{if(!(e.target instanceof Element&&e.target.closest('.menuTreino')))fecharMenusTreino()})
document.addEventListener('keydown',e=>{const m=document.querySelector('.menuTreinoLista:not([hidden])');if(!m)return
if(e.key==='Escape'){e.preventDefault();fecharMenusTreino(true);return}
if(e.key==='Tab'){fecharMenusTreino();return}
const its=[...m.querySelectorAll('[role=menuitem]')],k=its.indexOf(document.activeElement),n=its.length
const novo={ArrowDown:(k+1)%n,ArrowUp:(k-1+n)%n,Home:0,End:n-1}[e.key];if(novo===undefined)return
e.preventDefault();its[novo].focus()})
function acharTreino(id){return(db.treinos||[]).find(t=>t.id===id)}
function renomearTreino(id){const t=acharTreino(id),c=document.querySelector(`[data-treino="${id}"]`)||document.querySelector('#cardTreino');if(!t||!c)return
c.innerHTML=`<form class="box" id="renomear"><label class="section" for="novoNome">Novo nome do treino</label><input id="novoNome" name="titulo" maxlength="120" required value="${esc(t.titulo)}"><div class="acoes">${btn('Cancelar','atualizarTreinos()')}<button class="cta">Salvar nome</button></div></form>`
const f=c.querySelector('#renomear'),i=f.titulo;i.focus();i.select()
f.onsubmit=async e=>{e.preventDefault();const titulo=i.value.trim();if(!titulo)return;const b=f.querySelector('.cta');b.disabled=true;try{const j=await chamarTreinos('/treinos/'+id+'/',{titulo});db.treinos=semExcluidos(j.treinos);atualizarTreinos()}catch(err){aviso(err.message);b.disabled=false}}}
// Excluir com Desfazer (auditoria de UX de 30/12, U13): o treino some da tela na hora e só é apagado no servidor depois
// de 7 s, se o aluno não tocar em Desfazer. Trocar de tela ou fechar o app no meio apaga na hora (pagehide).
const excluindo=new Map()
function excluirTreino(id){const t=acharTreino(id);if(!t)return
 db.treinos=(db.treinos||[]).filter(x=>x.id!==id);if(selTreino===id)selTreino=null;atualizarTreinos()
 excluindo.set(id,{t,timer:setTimeout(()=>apagarTreino(id),7000)})
 aviso(`Treino "${t.titulo}" excluído. Seus acertos nele continuam no Desempenho.`,{rotulo:'Desfazer',fn:()=>desfazerExclusao(id)})}
// A lista que vem do servidor nesses 7 s ainda traz o treino: ele fica fora até ser apagado, e o Desfazer não o põe duas
// vezes na tela (achado V23 da auditoria de 30/12).
const semExcluidos=ts=>(ts||[]).filter(t=>!excluindo.has(t.id))
function desfazerExclusao(id){const e=excluindo.get(id);if(!e)return;clearTimeout(e.timer);excluindo.delete(id);db.treinos=[e.t,...(db.treinos||[]).filter(x=>x.id!==id)];selTreino=id;atualizarTreinos()}
async function apagarTreino(id){const e=excluindo.get(id);if(!e)return;excluindo.delete(id);clearTimeout(e.timer)
 try{const r=await buscar('/treinos/'+id+'/',{method:'DELETE',headers:{'X-CSRFToken':token()},keepalive:true});const j=await r.json();if(!r.ok)throw Error(j.erro||'Não deu para excluir.');db.treinos=semExcluidos(j.treinos);if(e.t.lista)delete runs[e.t.lista.id];save();atualizarTreinos()}
 catch(err){db.treinos=[e.t,...(db.treinos||[]).filter(x=>x.id!==id)];atualizarTreinos();aviso(err.message)}}
window.addEventListener('pagehide',()=>{for(const id of [...excluindo.keys()])apagarTreino(id)})
let editando=null
// Rascunho do formulário de treino (29/12, César: "deveria voltar e encontrar tudo do jeito que eu deixei", só some
// ao fechar o app). Fica no sessionStorage: sobrevive à troca de aba do app e ao recarregar a página; some quando
// a aba do navegador ou o app instalado é fechado, e ao sair da conta. Um rascunho para o treino novo e outro para
// a edição (com o id do treino), para editar um treino não apagar o que ele deixou no treino novo.
const chaveRascunho=ed=>key+(ed?'rascunhoEdicao':'rascunhoTreino')
function lerRascunho(ed){try{const r=JSON.parse(sessionStorage.getItem(chaveRascunho(ed))||'null');return r&&(!ed||r.id===ed)?r:null}catch{return null}}
function apagarRascunho(ed){try{sessionStorage.removeItem(chaveRascunho(ed))}catch{}}
function guardarRascunho(f){try{sessionStorage.setItem(chaveRascunho(editando),JSON.stringify({id:editando||null,titulo:campoTreino(f,'titulo').value,escopo:escopoTreino(f),assuntos:[campoTreino(f,'assunto').value],escolhidos:[...f.querySelectorAll('[name=no]:checked')].map(x=>x.value),folha:f.querySelector('[name=folha]:checked')?.value||'',quantidade:campoTreino(f,'quantidade').value}))}catch{}}
// Texto digitado nas outras telas (dúvida da conversa com a IA, reporte de questão, dados do Perfil), mesmo
// sessionStorage: volta como ele deixou ao trocar de aba e some ao fechar o app, sair da conta ou enviar.
const chaveTexto=n=>key+'rascunho-'+n
function lerTexto(n){try{return sessionStorage.getItem(chaveTexto(n))||''}catch{return''}}
function guardarTexto(n,v){try{v?sessionStorage.setItem(chaveTexto(n),v):sessionStorage.removeItem(chaveTexto(n))}catch{}}
function guardarCampo(el){if(el?.id)guardarTexto(el.id,el.value)}
// Voltando à aba de treinos no meio de uma edição: volta para a edição, se o treino ainda existe.
function retomarEdicao(){if(editando!=null)return;try{const r=JSON.parse(sessionStorage.getItem(chaveRascunho(true))||'null');if(r?.id&&acharTreino(r.id))editando=r.id;else apagarRascunho(true)}catch{}}
function editarTreino(id){editando=id;go(2);document.querySelector('#freeTrain')?.closest('.box')?.scrollIntoView({behavior:'smooth'})}
function cancelarEdicao(){apagarRascunho(editando);editando=null;go(2)}
function preencherTreino(f,t){ligarTreino(f,t)}
async function chamarTreinos(url,data){const r=await buscar(url,{method:data===undefined?'GET':'POST',headers:{'X-CSRFToken':token(),'Content-Type':'application/json'},body:data===undefined?undefined:JSON.stringify(data)});let j={};try{j=await r.json()}catch{}if(!r.ok||r.redirected)throw Error(j.erro||'Não deu para falar com o servidor. Confira sua conexão.');return j}
async function pedirTreino(f,dados,id=null){const b=f.querySelector('button.cta');b.disabled=true;try{const j=await chamarTreinos(id?'/treinos/'+id+'/':'/treinos/',dados);db.treinos=semExcluidos(j.treinos);selTreino=j.id||null;apagarRascunho(id);editando=null;go(2);document.querySelector('#treinosBox')?.scrollIntoView({behavior:'smooth'})}catch(e){aviso(e.message)}finally{b.disabled=false}}
const tentandoTreino=new Set()  // dois toques em "Tentar de novo" davam um erro falso (achado Q70)
async function tentarTreino(id){if(tentandoTreino.has(id))return;tentandoTreino.add(id)
try{const j=await chamarTreinos('/treinos/'+id+'/tentar/',{});db.treinos=semExcluidos(j.treinos);atualizarTreinos()}catch(e){aviso(e.message)}finally{tentandoTreino.delete(id)}}
// A vigia redesenha os cards a cada 8 s enquanto um treino é gerado: o menu de 3 pontos aberto continua aberto.
function atualizarTreinos(){const box=document.querySelector('#treinosBox');if(box){const b=guardarBusca(box),m=box.querySelector('.menuTreinoLista:not([hidden])'),k=m?[...m.querySelectorAll('[role=menuitem]')].indexOf(document.activeElement):-1
box.innerHTML=cardsTreinos();voltarBusca(box,b)
const n=m&&box.querySelector('#'+m.id);if(n){n.hidden=false;n.parentElement.querySelector('.tresPontos')?.setAttribute('aria-expanded','true');if(k>=0)n.querySelectorAll('[role=menuitem]')[k]?.focus()}}vigiarTreinos()}
function vigiarTreinos(){clearTimeout(window._vigia);if(!server||!(db.treinos||[]).some(t=>t.status==='gerando'))return;window._vigia=setTimeout(async()=>{try{const j=await chamarTreinos('/treinos/');db.treinos=semExcluidos(j.treinos)}catch{}atualizarTreinos()},8000)}
// Na área do aluno, o Início e as Listas saíram (a Hoje ficou no lugar do Início e as listas fixas saíram do menu): go(0)
// e go(1) abrem a Hoje (achado V33 da auditoria de 30/12). Os textos dessas telas ficam só na prévia sem servidor.
function go(i=0){stop();if(typeof avisoCiclo!=='undefined')avisoCiclo='';if(server&&(i===0||i===1))i=6;if(i===2&&server)retomarEdicao()
let p=db.profile,h=db.history||[],ls=db.lists||[],ts=db.trains||[],done=l=>h.some(x=>x.id===l.id)
let target=ls.find(l=>!done(l))||ls.at(-1)
if(!(selLista>=0&&selLista<ls.length))selLista=Math.max(0,ls.indexOf(target))
let lists=ls.length?`<label class="section" for="selLista">Escolha a lista (${ls.length})</label>${campoBusca('selLista','Digite o número ou o nome da lista')}<select id="selLista" data-ao-change="escolherLista(this.value)">${Object.entries(gruposListas()).map(([g,itens])=>`<optgroup label="${g}">${itens.map(([l,j,n])=>`<option value="${j}"${j===selLista?' selected':''}>Lista ${n} · ${esc(l.titulo)}${done(l)?' ✓':runs[l.id]?' · em andamento':''}</option>`).join('')}</optgroup>`).join('')}</select><div id="cardLista">${cardLista(selLista)}</div>`:'<p>Sem listas liberadas.</p>'
const diag=ls.filter(l=>l.tipo==='diagnostico'),emDiag=!server&&diag.length&&!ls.some(l=>l.tipo==='plano');if(emDiag)lists+='<div class="box"><small>PLANO COMPLETO · BLOQUEADO</small><h3>Liberado ao terminar o diagnóstico</h3><p>Conclua as '+diag.length+' listas do diagnóstico. O plano vem com os assuntos em que você mais errou na frente.</p></div>'
let free=server?cardsTreinos():(ts.map(t=>`<div class="box spread wrap"><div><small>TREINO LIVRE · ${t.questoes.length} questões</small><h3>${esc(t.titulo)}</h3><small>${runs[t.id]?'Em andamento':'Ainda não iniciado'}</small></div>${btn(runs[t.id]?'Retomar →':'Começar →',"openTrain('"+t.id+"')",'flat')}</div>`).join('')||'<p>Na prévia não há treino livre: ele funciona na área do aluno.</p>')
let title=telas[i]||'Início'
let next=target?ls.indexOf(target):-1
let body=[
server?'':`<h1>Seu plano recomendado</h1><p>${esc(p.prova)} · ${esc(p.cargo)}</p>
<div class="box dark"><b class="tag" style="color:#18212b">METODOLOGIA VORTTE</b><h2>${esc(ls[next]?.titulo||'Material em preparação')}</h2><p class="copy">${esc(db.plan||'Seu plano aparecerá aqui assim que o material for publicado.')}</p>${btn(next>=0?(runs[ls[next].id]?'Retomar treino →':done(ls[next])?'Revisar lista →':p.entrada==='Do zero'?'Estudar teoria →':'Iniciar questões →'):'Atualizar',next>=0?'openList('+next+')':'atualizarApp()','cta')}</div>
<div class="box spread"><b>${emDiag?`${h.filter(x=>diag.some(l=>l.id===x.id)).length} de ${diag.length} listas do diagnóstico concluídas`:`${h.filter(x=>ls.some(l=>l.id===x.id)).length} de ${ls.length} listas concluídas`}</b><small>${Math.floor((+p.minutos+5)/30)*p.dias} pomodoros por semana</small></div>${cartaoBancoInicio()}${lists}`,
server?'':`<h1>Listas do plano</h1><p>Estas listas seguem a ordem recomendada pela metodologia.</p>${lists}`,
`<h1>Treinos livres</h1>${server&&!editando?cartaoTreinoRapido():'<p>Monte um treino escolhendo o assunto e a folha: A para o erro típico, B com as alternativas que pegam esse erro, C com cara de prova.</p>'}
${editando?'':`<div id="treinosBox">${free}</div>`}${server?`<div class="box${editando?' editando':''}"><h2>${editando?'Editar treino':'Montar do meu jeito'}</h2>${editando?'<p class="hint">Ao salvar, o app monta um treino novo com estas escolhas. Os acertos do treino antigo continuam no Desempenho.</p>':''}${formTreino()}</div>`:''}${editando?`<div id="treinosBox">${free}</div>`:''}`,
i===3?telaDesempenho():'',
telaPerfil(),
i===5?telaDuvidas():'',
i===6?telaMetodo():''
][i]||''
shell('<div class="narrow">'+body+(!server&&[0,4].includes(i)?'<details class="box"><summary>Teste do produtor · importar material de IA</summary><p>Importe um JSON no formato do exemplo. A lista local será substituída.</p><input type="file" accept=".json" data-ao-change="importPlan(this)"><a href="exemplo.json" download>Baixar exemplo JSON</a></details>':'')+'</div>',title)
if(i!==2)editando=null
if(i===5)carregarDuvidas()
if(i===6){if(typeof metRun!=='undefined')metRun=null;carregarMetodo()}
if(i===2){vigiarTreinos();const f=document.querySelector('#freeTrain');if(f)ligarTreino(f,lerRascunho(editando)||(editando&&acharTreino(editando)))}
}function resetDemo(){if(confirm('Apagar apenas o progresso desta prévia?')){run=null;runs={};db={};save();setup()}}
async function importPlan(el){try{const o=JSON.parse(await el.files[0].text());if(!o.plano||!o.listas.length||!o.listas.every(l=>l.titulo&&l.teoria&&l.questoes.length&&l.questoes.every(q=>typeof q.enunciado==='string'&&q.enunciado.trim()&&typeof q.resolucao==='string'&&q.resolucao.trim()&&['mecanismos','dimensoes'].every(k=>Array.isArray(q[k])&&q[k].length&&q[k].every(t=>typeof t==='string'&&t.trim()))&&q.opcoes.length<=5&&q.opcoes[q.correta]&&(!q.figura||validFigure(q.figura)))))throw Error()
if(confirm('Substituir material e histórico desta prévia?')){run=null;let id=Number(localStorage.getItem(key+'sequence')||10);const lists=o.listas.map((l,i)=>({...l,id:i+1,questoes:l.questoes.map(q=>({...q,localId:++id}))}));localStorage.setItem(key+'sequence',String(id));db={profile:db.profile,plan:o.plano,lists,history:[]};save();go()}}catch{aviso('Arquivo inválido. Confira o exemplo.')}}
function openList(i){return openTrainById(db.lists[i].id)}
function openTrain(id){return openTrainById(id)}
function openTrainById(id){stop();const all=[...(db.lists||[]),...(db.trains||[]),...treinoListas()],item=all.find(l=>l.id===id);if(!item)return;if(runs[id]&&runs[id].answers.length!==item.questoes.length)delete runs[id];run=runs[id]||{id:item.id,i:0,answers:item.questoes.map(()=>({pick:null,seconds:0,status:'Nova',note:''}))};runs[id]=run;save();(item.free||item.tipo==='livre'||db.profile.entrada!=='Do zero')?show(run.i):theory()}
const list=()=>[...(db.lists||[]),...(db.trains||[]),...treinoListas()].find(l=>l.id===run.id),cur=()=>run.answers[run.i]
function theory(){stop();shell('<div class="narrow"><div class="cap">Teoria</div><h1>'+esc(list().titulo)+'</h1><div class="box">'+rico(list().teoria)+'</div>'+btn('Ir para a questão →','show(run.i)','cta')+btn('Início','go()')+'</div>')}
function stop(){if(start&&run){cur().seconds+=(Date.now()-start)/1000;start=0}if(run){runs[run.id]=run;save()}}
function tick(){if(!start)return;const el=document.querySelector('#time'),t=clock(Math.floor(cur().seconds+(Date.now()-start)/1000));if(el&&el.textContent!==t)el.textContent=t}
setInterval(tick,300)
function pause(){stop();shell('<div class="narrow box"><h2>Treino pausado</h2>'+btn('Continuar','show(run.i)','cta')+btn('Ir ao início','go()')+'</div>')}
document.addEventListener('visibilitychange',()=>{if(document.hidden&&start)pause()})
window.addEventListener('pagehide',stop)
// Aba aberta desde antes de um deploy continua com o CSS e o JS antigos: ao voltar para a aba (ou a cada 5 min) confere a versão no ar e oferece atualizar
const versaoPagina=document.querySelector('meta[name=versao]')?.content
async function conferirVersao(){if(!versaoPagina||document.hidden||document.querySelector('.avisoVersao'))return;try{const j=await (await fetch('/versao/',{cache:'no-store'})).json();if(!j.versao||j.versao===versaoPagina)return;const d=document.createElement('div');d.className='avisoVersao';d.setAttribute('role','status');d.innerHTML='<span>Tem versão nova do app.</span><button type="button" data-ao-click="atualizarApp()">Atualizar</button>';document.body.appendChild(d)}catch{}}
function atualizarApp(){try{stop()}catch{}location.reload()}
document.addEventListener('visibilitychange',()=>{if(!document.hidden)conferirVersao()})
window.addEventListener('pageshow',e=>{if(e.persisted)conferirVersao()})
setInterval(conferirVersao,300000)
function mark(n){stop();Object.assign(cur(),{pick:n,status:'Respondida'});show(run.i)}
function advance(s){stop();if(s)Object.assign(cur(),{pick:null,status:s});save();run.i+1<run.answers.length?show(run.i+1):overview()}
function barChart(f){return !f?'':`<div class="graph"><b>${esc(f.titulo)}</b>${Object.entries(f.barras).map(([k,v])=>`<div>${esc(k)} · ${esc(v)}<i style="width:${100*v/Math.max(1,...Object.values(f.barras))}%"></i></div>`).join('')}</div>`}
function show(i){stop();run.i=i;const a=cur(),l=list(),q=l.questoes[i];if(a.status==='Nova')a.status='Iniciada';save()
shell(`<div class="narrow"><div class="spread wrap">${btn('☰ Questões','overview()','flat')}<div><b class="clock" id="time"></b> ${btn('Ⅱ Pausar','pause()')}</div></div><div class="box"><div class="spread"><span class="cap">Questão ${i+1} de ${l.questoes.length}</span>${btn('Ver teoria','theory()')}</div><div class="bar"><i style="width:${100*(i+1)/l.questoes.length}%"></i></div><h3 class="copy">${esc(q.enunciado)}</h3>${figuraQuestao(q)}${q.opcoes.map((x,j)=>btn('<b class="key">'+'ABCDE'[j]+'</b><span class="optTexto">'+opcaoTexto(q,'ABCDE'[j],esc(x))+'</span>','mark('+j+')','opt '+(a.pick===j?'chosen':''))).join('')}
<details><summary>Minha observação</summary><textarea maxlength="4000" aria-label="Sua observação sobre a questão" data-ao-input="salvarNota(this.value)">${esc(a.note)}</textarea></details>${botaoReporte(q)}</div>
<div class="acoes barraFixa">${i?btn('← Anterior','show('+(i-1)+')'):''}${btn('Não sei resolver',"advance('Não sei')")}${btn('Pular',"advance('Pulada')")}${btn(i===l.questoes.length-1?'Conferir →':'Próxima →','advance()','cta')}</div></div>`);start=Date.now();tick()}
// Reportar erro: a questão sai das listas de quem reportou na hora; de todos com 2 reportes, reporte da equipe ou erro confirmado.
const reportadas=new Set([lerLocal(key+'rep',[])].filter(Array.isArray).flat())
const reporteOk='<p class="reporteOk">Erro reportado. Obrigado! A questão fica fora das listas até a gente revisar.</p>'
function botaoReporte(q){if(!server||!q?.id)return'';if(reportadas.has(q.id))return reporteOk
const r=lerTexto('rep'+q.id)
return`<details class="reporte"${r?' open':''}><summary>Reportar erro</summary><label class="section" for="rep${q.id}">O que está errado? (opcional)</label><textarea id="rep${q.id}" maxlength="500" placeholder="Ex.: o gabarito deveria ser C" data-ao-input="guardarCampo(this)">${esc(r)}</textarea>${btn('Enviar reporte','reportar('+q.id+',this)','flat')}</details>`}
async function reportar(id,b){const box=b.closest('details'),comentario=box.querySelector('textarea').value.trim();b.disabled=true
try{const r=await buscar('/questoes/'+id+'/reportar/',{method:'POST',headers:{'X-CSRFToken':token(),'Content-Type':'application/json'},body:JSON.stringify({comentario})});let j={};try{j=await r.json()}catch{}
if(!r.ok||r.redirected)throw Error(j.erro||'Não deu para enviar. Confira sua conexão.');reportadas.add(id);gravarLocal(key+'rep',JSON.stringify([...reportadas]));guardarTexto('rep'+id,'');box.outerHTML=reporteOk}catch(e){aviso(e.message);b.disabled=false}}
function overview(){stop();shell(`<div class="narrow"><h1>Conferir respostas</h1><p>Toque em uma questão para voltar a ela.</p><div class="grid">${run.answers.map((a,j)=>btn('Q'+(j+1)+' · '+('ABCDE'[a.pick]||'–')+'<br><small>'+a.status+'<br>'+clock(Math.floor(a.seconds))+'</small>','show('+j+')',a.pick!==null?'active':'')).join('')}</div>${btn('Entregar lista','finish(this)','cta full')}${btn('Salvar e sair','go()')}</div>`)}
async function finish(b){if(run.answers.some(a=>a.pick===null)&&!confirm('Questões em branco contarão como erro. Entregar?'))return
b.disabled=true
try{let l=list(),r=server&&!l.free?await api('/entregar/'+l.id+'/',run.answers):l.questoes
let score=r.filter((q,i)=>q.correta===run.answers[i].pick).length
const time=run.answers.reduce((s,a)=>s+Math.floor(a.seconds),0)
// Resoluções recolhidas (pedido do César, 28/12): o aluno escolhe no menu qual questão quer ver.
let html=telaResultado(l,r,run.answers,`<p>${Math.round(score/r.length*100)}% de aproveitamento · ${clock(time)} em questões</p>${avisoBanco(r,run.answers)}`,btn('Voltar ao plano','go()','cta'))
db.history.push({id:l.id,title:l.titulo,score,n:r.length,time,...(server?{}:{items:run.answers.map((a,i)=>({hit:a.pick===r[i].correta,blank:a.pick===null}))})});delete runs[run.id];run=null;save();if(server&&!l.free){try{const t=db.trains,novo=await api('/dados/');db=novo;db.trains=t;save()}catch{}}shell(html)}finally{b.disabled=false}}
// Tela do resultado: serve à entrega (finish) e ao "Ver resoluções" do treino já feito (verEntrega).
// Um botão de voltar só, no topo: com as questões recolhidas, o de baixo ficava colado no menu (print do César, 28/12).
function telaResultado(l,r,answers,sub,voltar){const score=r.filter((q,i)=>q.correta===answers[i].pick).length
const situacao=i=>{const pick=answers[i].pick;return r[i].correta===pick?'Acertou':pick===null?'Em branco':'Errou'}
return`<div class="narrow"><h1>${score} de ${r.length} acertos</h1>${sub}${voltar}<label class="section" for="verResolucao">Ver a resolução</label><select id="verResolucao" data-ao-change="verResolucao(this.value)"><option value="">Escolha a questão</option>${r.map((q,i)=>`<option value="${i}">Q${i+1} · ${situacao(i)} · sua ${'ABCDE'[answers[i].pick]||'–'}, certa ${'ABCDE'[q.correta]}</option>`).join('')}</select>${r.map((q,i)=>{const pick=answers[i].pick,ok=q.correta===pick,certa=(l.questoes[i].opcoes||[])[q.correta]
return`<div class="box resultado" data-q="${i}" hidden><div class="spread"><b class="selo ${ok?'good':'bad'}">Q${i+1} · ${ok?'Acertou':pick===null?'Em branco':'Errou'}</b><small>Sua: ${'ABCDE'[pick]||'–'} · Gabarito: ${'ABCDE'[q.correta]}</small></div><p class="copy">${esc(l.questoes[i].enunciado)}</p>${figuraQuestao(l.questoes[i])}${certa?`<div class="gabarito"><b>${'ABCDE'[q.correta]}</b><span>${esc(certa)}</span></div>`:''}<div class="resolucao"><span class="cap">Resolução</span>${rico(q.resolucao)}</div>${botaoConversa(l.questoes[i],!ok)}${botaoReporte(l.questoes[i])}</div>`}).join('')}</div>`}
// Ver resoluções (pedido do César, 28/12): abre uma entrega do treino sem refazer e sem IA, a última de início;
// com mais de uma, o menu do topo troca de entrega (data, hora e acertos de cada uma).
const quandoEntrega=iso=>{const d=new Date(iso);return isNaN(d)?'':dataDia(iso)+' '+d.toLocaleTimeString('pt-BR',{hour:'2-digit',minute:'2-digit'})}
async function verEntrega(id,entrega=null){const t=(db.treinos||[]).find(x=>x.lista&&x.lista.id===id);if(!t)return
let e;try{e=await chamarTreinos('/entregas/'+id+'/'+(entrega?'?entrega='+encodeURIComponent(entrega):''))}catch(err){return aviso(err.message)}
const por={};(e.respostas||[]).forEach(x=>por[x.questao]=x)
const qs=t.lista.questoes.filter(q=>por[q.id]);if(!qs.length)return aviso('Não achei as questões desta entrega.')
const r=qs.map(q=>({correta:por[q.id].correta,resolucao:por[q.id].resolucao})),answers=qs.map(q=>({pick:por[q.id].pick,seconds:por[q.id].segundos,status:por[q.id].estado}))
const es=e.entregas||[],menu=es.length>1?`<label class="section" for="verEntregaSel">Entrega (${es.length})</label><select id="verEntregaSel" data-ao-change="verEntrega(${JSON.stringify(id)},this.value)">${es.map((x,k)=>`<option value="${x.id}"${x.id===e.entrega?' selected':''}>${quandoEntrega(x.data)} · ${x.acertos} de ${x.n}${k?'':' · última'}</option>`).join('')}</select>`:''
const sub=`<p>${esc(t.titulo)} · entrega de ${quandoEntrega(e.data).replace(' ',' às ')}</p>${menu}`
stop();shell(telaResultado({...t.lista,questoes:qs},r,answers,sub,btn('← Voltar aos treinos','go(2)','cta')))}
function verResolucao(v){document.querySelectorAll('.resultado[data-q]').forEach(b=>{b.hidden=b.dataset.q!==String(v)})}
// Achado B24: o andamento de listas e treinos guardado no aparelho é de quem entrou. Sair da conta apaga o do app
// e o tema escolhido neste aparelho (achado V29 da auditoria de 30/12: a política diz que tudo some), e ao entrar o app
// apaga o que sobrou de outra conta no mesmo navegador. Sair ou excluir também trava novas gravações (saindo, V22).
function chaveDeOutraConta(k){const m=/^vortte3-(\d+|demo)(?!\d)/.exec(k);return m&&m[1]!==String(server||'demo')}
function limparAparelho(tudo){if(tudo){saindo=true;run=null;runs={}}
 for(const s of['localStorage','sessionStorage'])try{const g=window[s];for(const k of Object.keys(g))if((k.startsWith('vortte3-')&&(tudo||chaveDeOutraConta(k)))||(tudo&&k==='vortte-tema'))g.removeItem(k)}catch{}}
document.addEventListener('submit',e=>{if(e.target.matches?.('form[action="/sair/"]'))limparAparelho(true)})
function recarregar(){location.reload()}
async function init(){if(server)limparAparelho(false)
if(server){try{db=await api('/dados/')}catch(e){app.innerHTML=`<header>${logo}</header><main class="aceite"><div class="box"><h1>Não deu para abrir o app</h1><p>${esc(e.message)}</p>${btn('Tentar de novo','recarregar()','cta')}</div></main>`;return}}
db=server?db:lerLocal(key,{});db.trains=server?lerLocal(key+'trains',[]):(db.trains||[]);runs=lerLocal(key+'runs',{});if(!runs||typeof runs!=='object')runs={};run=lerLocal(key+'run',null);if(run&&!Array.isArray(run.answers))run=null;if(!Array.isArray(db.trains))db.trains=[];if(run&&!([...db.lists||[],...db.trains,...treinoListas()].some(l=>run.id===l.id&&run.answers.length===l.questoes.length)))run=null;vigiarTreinos();if(server&&db.conta?.termos_pendente)return aceiteTermos()
if(server&&db.conta&&location.hash==='#perfil')return abrirTrocaSenha()
db.profile?go():setup()}
// A troca de senha do /painel/ manda para /#perfil (achado Q52): abre o Perfil com a troca de senha aberta (achado V25
// da auditoria de 30/12; antes abria a Hoje). O endereço volta para / para recarregar não abrir o Perfil de novo.
function abrirTrocaSenha(){try{history.replaceState(null,'',location.pathname+location.search)}catch{}
go(4);const d=document.querySelector('#seguranca');if(!d)return;d.open=true;d.scrollIntoView?.({block:'start'});d.querySelector('[name=atual]')?.focus()}

// Funções chamadas pelos botões e campos das telas (dist/eventos.js)
function salvarNota(v){cur().note=v;save()}
acoes({atualizarTreinos,treinoRapido,salvarRitmo,irPara,recarregar,guardarCampo,abrirMenu,alternarMenuTreino,opcaoTreino,advance,verResolucao,verEntrega,atualizarApp,cancelarEdicao,editarTreino,escolherLista,escolherTreino,excluirTreino,fecharMenu,filtrarSelect,finish,go,importPlan,irInicio,mark,openList,openTrain,openTrainById,overview,pause,renomearTreino,reportar,resetDemo,salvarNota,setup,show,tentarTreino,theory,voltarConta})
