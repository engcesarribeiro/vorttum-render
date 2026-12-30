function validFigure(f){
 const text=s=>typeof s==='string'&&s.trim().length&&s.length<=20000
 const num=x=>Number.isFinite(x)&&Math.abs(x)<=1e12
 const arr=(v,n)=>Array.isArray(v)&&v.length>0&&v.length<=n
 if(!f||!text(f.titulo))return false
 const {linhas:l,pontos:p,segmentos:e,barras:b}=f
 switch(f.tipo??'barras'){
 case 'barras':return b&&typeof b==='object'&&!Array.isArray(b)&&arr(Object.keys(b),10)&&Object.entries(b).every(([k,v])=>text(k)&&num(v)&&v>=0)
 case 'matriz':case 'tabela':return arr(l,20)&&l.every(r=>arr(r,12)&&r.length===l[0].length&&r.every(v=>text(v)||num(v)))
 case 'sistema':return arr(l,10)&&l.every(text)
 case 'latas':return arr(l,8)&&l.every(v=>Number.isInteger(v)&&v>=0&&v<=999)
 case 'diagrama':return arr(p,30)&&p.every(v=>Array.isArray(v)&&v.length===3&&num(v[0])&&v[0]>=15&&v[0]<=305&&num(v[1])&&v[1]>=24&&v[1]<=185&&text(v[2]))&&arr(e,60)&&e.every(v=>Array.isArray(v)&&v.length===2&&v.every(i=>Number.isInteger(i)&&i>=0&&i<p.length))
 default:return false
 }
}
function graph(f){
 if(!f)return ''
 if(!validFigure(f))return '<p>Confira os dados da figura.</p>'
 if(!f.tipo||f.tipo==='barras')return barChart(f)
 const {linhas:l,pontos:p,segmentos:e}=f
 let inner=''
 if(f.tipo==='sistema')inner=`<div class="eqs"><svg width="19" height="${l.length*36}" viewBox="0 0 20 100" preserveAspectRatio="none" aria-hidden="true"><path d="M18 1 Q8 1 10 26 T2 50 Q12 50 10 74 T18 99" fill="none" stroke="currentColor" stroke-width="1.8" vector-effect="non-scaling-stroke"/></svg><div>${l.map(a=>`<div>${esc(a)}</div>`).join('')}</div></div>`
 if(['tabela','matriz'].includes(f.tipo)){
 const matrix=f.tipo==='matriz'
 inner=`<table aria-label="${esc(f.titulo)}" class="${matrix?'matrix':'tableData'}">${l.map((r,i)=>`<tr>${r.map(v=>!matrix&&!i?`<th scope="col">${esc(v)}</th>`:`<td>${esc(v)}</td>`).join('')}</tr>`).join('')}</table>`
 }
 if(f.tipo==='latas')inner=`<div class="cans">${l.map(n=>`<svg viewBox="0 0 62 88" width="58" role="img" aria-label="${n} objetos"><path d="M4 13V73C4 87 58 87 58 73V13Z" fill="#dbedb2" stroke="#18212b" stroke-width="1.6"/><ellipse fill="#f7ffec" stroke="#18212b" stroke-width="1.6" cx="31" cy="13" rx="27" ry="10"/><text x="31" y="58" font-size="19" text-anchor="middle" font-weight="700">${n}</text></svg>`).join('')}</div>`
 if(f.tipo==='diagrama')inner=`<svg viewBox="0 0 320 200" class="diagram" role="img" aria-label="${esc(f.titulo)}">${e.map(([i,j])=>`<line x1="${p[i][0]}" y1="${p[i][1]}" x2="${p[j][0]}" y2="${p[j][1]}" stroke="#445844" stroke-width="2"/>`).join('')}${p.map(([x,y,t])=>`<circle cx="${x}" cy="${y}" r="5" stroke="#18212b" fill="#c8f542"/><text x="${x}" y="${y>140?y+20:y-10}" text-anchor="middle" font-size="16">${esc(t)}</text>`).join('')}</svg>`
 return `<figure class="visual"><figcaption>${esc(f.titulo)}</figcaption><div class="visualInside" tabindex="0">${inner}</div><button type="button" data-ao-click="ampliar(this)">Ampliar</button></figure>`
}
function ampliar(button){
 const dialog=document.createElement('dialog')
 dialog.className='zoomBB'
 dialog.innerHTML='<button type="button" data-ao-click="fecharDialogo(this)">Fechar</button>'
 dialog.append(button.parentElement.querySelector('.visualInside').cloneNode(true))
 document.body.append(dialog)
 dialog.addEventListener('close',()=>{dialog.remove();button.focus()})
 dialog.showModal()
}
function painelVisual(){
 const exemplos=[
 {tipo:'matriz',titulo:'Matriz · BB 2023 C, questão 17',linhas:[[0,5,3],[4,0,2],[1,6,0]]},
 {tipo:'sistema',titulo:'Sistema · BB 2021 C, questão 16',linhas:['2X + 5Y + 4Z = 690','5X + 2Y + 4Z = 720','3X + 3Y + 2Z = 540']},
 {tipo:'tabela',titulo:'Tabela · BB 2023 C, questão 19',linhas:[['Peças','Vitórias','Empates','Derrotas'],['Pretas','50%','10%','40%'],['Brancas','60%','5%','35%']]},
 {tipo:'latas',titulo:'Ilustração · BB 2023 C, questão 18',linhas:[21,16,14,27,13]},
 {tipo:'diagrama',titulo:'Diagrama · BB 2023 B, questão 20',pontos:[[40,160,'A1'],[116,42,'A2'],[280,160,'A3']],segmentos:[[0,1],[1,2],[2,0]]},
 {titulo:'Barras · exemplo autoral',barras:{Janeiro:200,Fevereiro:430,Março:290}}]
 return `<details class="box" id="figuras"><summary>Ver exemplos de figuras e expressões</summary><p>As figuras são redesenhadas a partir dos dados das questões.</p><div class="visualGrid">${exemplos.map(graph).join('')}</div></details>`
}

// Figuras recortadas da prova original (sem reconstrução). alvo: 'enunciado', 'resolucao' ou letra da alternativa.
function originais(q,alvo='enunciado'){
 const ims=(q&&q.imagens||[]).filter(m=>(m.alvo||'enunciado')===alvo)
 if(!ims.length)return ''
 return ims.map(m=>`<figure class="original${alvo.length===1?' naAlternativa':''}"><button type="button" class="abrirFigura" data-ao-click="ampliarOriginal(this)" aria-label="Ampliar figura: ${esc(m.legenda)}"><img src="${esc(m.src)}" width="${m.largura}" height="${m.altura}" alt="${esc(m.legenda)}" loading="lazy" decoding="async"></button>${alvo.length===1?'':'<figcaption>Figura da prova original · toque para ampliar</figcaption>'}</figure>`).join('')
}
// Alternativa com figura da prova: a figura é a alternativa; o texto fica só para leitor de tela.
function opcaoTexto(q,letra,html){const f=originais(q,letra);return f?`<span class="soLeitor">${html}</span>${f}`:html}
// Quando há figura original, a reconstruída não aparece.
function figuraQuestao(q){return (q&&q.imagens&&q.imagens.some(m=>(m.alvo||'enunciado')==='enunciado'))?originais(q):graph(q&&q.figura)}
function ampliarOriginal(botao){
 const img=botao.querySelector('img'),dialog=document.createElement('dialog')
 dialog.className='zoomOriginal'
 dialog.innerHTML=`<div class="zoomBarra"><span>${esc(img.alt)}</span><button type="button">Fechar</button></div><div class="zoomArea"><img src="${esc(img.src)}" alt="${esc(img.alt)}"></div>`
 dialog.querySelector('button').onclick=()=>dialog.close()
 dialog.addEventListener('click',e=>{if(e.target===dialog)dialog.close()})
 document.body.append(dialog)
 dialog.addEventListener('close',()=>{dialog.remove();botao.focus()})
 dialog.showModal()
}
// Funções chamadas pelos botões e campos das telas (dist/eventos.js)
function fecharDialogo(el){el.closest('dialog').close()}
acoes({ampliar,ampliarOriginal,fecharDialogo})
