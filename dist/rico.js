// Texto rico de resolução, explicação, teoria e conversa: Markdown restrito + LaTeX.
// Tudo é escapado antes; o único HTML que sai é o que esta função monta.
// Aceita: parágrafos (linha vazia entre eles), quebra de linha simples, listas "1." e "-",
// **negrito**, fórmula em destaque \[ \] numa linha própria e fórmula na linha \( \).
// Parágrafo que começa com "Resposta:" vira a caixa da resposta final; "Erro comum:",
// "Cuidado:", "Atenção:" ou "Armadilha:" viram aviso; linha só em negrito vira subtítulo.
(function(){
  const esc=s=>String(s??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]))
  const ABRE='\u0000',FECHA='\u0001'
  const RE_FORMULA=/\\\[[\s\S]*?\\\]|\\\([\s\S]*?\\\)/g
  const RE_SO_FORMULA=new RegExp('^'+ABRE+'(\\d+)'+FECHA+'$')
  const RE_ITEM_NUM=/^\s*(\d{1,3})[.)]\s+(.*)$/
  const RE_ITEM=/^\s*[-•*]\s+(.*)$/
  const RE_RESPOSTA=/^(?:\*\*)?\s*(resposta(?: final)?|gabarito)\s*(?::|\*\*\s*:)/i
  const RE_ALERTA=/^(?:\*\*)?\s*(erro comum|cuidado|aten[çc][ãa]o|armadilha|pegadinha)\s*(?::|\*\*\s*:)/i
  const ROTULO=/^(resposta(?: final)?|gabarito|erro comum|cuidado|aten[çc][ãa]o|armadilha|pegadinha|ideia(?: principal)?|passo a passo|conclus[ãa]o)\s*:/i

  function rico(texto){
    const formulas=[]
    const bruto=String(texto??'').replace(/\r\n?/g,'\n').replace(/[\u0000\u0001]/g,'').trim()
    if(!bruto)return''
    const t=bruto.replace(RE_FORMULA,m=>{formulas.push(m);return ABRE+(formulas.length-1)+FECHA})
    const volta=s=>s.replace(new RegExp(ABRE+'(\\d+)'+FECHA,'g'),(_,i)=>esc(formulas[+i]))
    const destaque=l=>{const m=l.trim().match(RE_SO_FORMULA);return m&&formulas[+m[1]].startsWith('\\[')?m[1]:null}
    // Linha de texto: escapa, troca **negrito** e põe as fórmulas de volta.
    const linha=s=>{let h=esc(s.trim())
      if(!/^\*\*/.test(s.trim())&&ROTULO.test(s.trim()))h=h.replace(/^([^:]+:)/,'<strong>$1</strong>')
      return volta(h.replace(/\*\*([^*\n]+?)\*\*/g,'<strong>$1</strong>'))}

    const blocos=[]
    let par=null,lista=null,item=null,vazia=false
    const fecharPar=()=>{if(par){blocos.push(paragrafo(par));par=null}}
    const fecharLista=()=>{if(lista){blocos.push(lista.tipo==='ol'?`<ol${lista.ini!==1?` start="${lista.ini}"`:''}>${lista.itens.map(fazItem).join('')}</ol>`:`<ul>${lista.itens.map(fazItem).join('')}</ul>`);lista=null;item=null}}
    const fazItem=partes=>'<li>'+juntar(partes)+'</li>'
    // Junta as linhas de um item ou parágrafo: texto com <br>, fórmula em destaque em bloco próprio.
    function juntar(partes){let h='',txt=[]
      const solta=()=>{if(txt.length){h+=`<span class="ricoTxt">${txt.map(linha).join('<br>')}</span>`;txt=[]}}
      for(const p of partes){const f=destaque(p);if(f!==null){solta();h+=`<div class="ricoFx">${esc(formulas[+f])}</div>`}else txt.push(p)}
      solta();return h}
    function paragrafo(linhas){
      const so=linhas.length===1?destaque(linhas[0]):null
      if(so!==null)return`<div class="ricoFx">${esc(formulas[+so])}</div>`
      const primeira=linhas[0].trim()
      let cls=''
      if(RE_RESPOSTA.test(primeira))cls='ricoResposta'
      else if(RE_ALERTA.test(primeira))cls='ricoAlerta'
      else if(linhas.length===1&&/^\*\*[^*]+\*\*:?$/.test(primeira)&&primeira.length<=60)return`<p class="ricoSub">${volta(esc(primeira.replace(/^\*\*|\*\*:?$/g,'')))}</p>`
      return`<div class="ricoPar${cls?' '+cls:''}">${juntar(linhas)}</div>`}

    for(const l of t.split('\n')){
      if(!l.trim()){fecharPar();vazia=true;continue}
      const mn=l.match(RE_ITEM_NUM),mu=mn?null:l.match(RE_ITEM)
      if(mn||mu){
        fecharPar()
        const tipo=mn?'ol':'ul'
        if(lista&&lista.tipo!==tipo)fecharLista()
        if(!lista)lista={tipo,ini:mn?+mn[1]:1,itens:[]}
        item=[mn?mn[2]:mu[1]];lista.itens.push(item);vazia=false;continue}
      // Continuação do item: linha recuada, ou qualquer linha logo abaixo sem linha vazia.
      if(lista&&item&&(!vazia||/^\s{2,}|\t/.test(l))){item.push(l);vazia=false;continue}
      fecharLista()
      if(!par)par=[]
      par.push(l);vazia=false}
    fecharPar();fecharLista()
    return blocos.join('')}

  window.textoRico=rico
  // Atalho para o HTML: <div class="rico">…</div>
  window.rico=(texto,extra='')=>`<div class="rico${extra?' '+extra:''}">${rico(texto)}</div>`
})();
