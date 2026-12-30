// Renderiza LaTeX escrito entre \( ... \) (na linha) e \[ ... \] (em destaque).
// O cifrão fica de fora de propósito: "R$ 100" aparece em quase toda questão bancária.
(function(){
  const opcoes={
    delimiters:[{left:'\\[',right:'\\]',display:true},{left:'\\(',right:'\\)',display:false}],
    throwOnError:false,
    // Achado B23 da auditoria de 28/12: sem limite, \rule{9999em}{9999em} ou uma macro que se repete
    // cobria a tela. maxSize corta tamanhos em em; maxExpand corta macros em laço; trust:false (o padrão)
    // segura \href e \includegraphics.
    maxSize:20,
    maxExpand:200,
    trust:false,
    ignoredTags:['script','noscript','style','textarea','pre','code','option','input'],
    // Texto digitado pelo aluno nas telas da equipe (nome, reporte, título do treino, concurso): fica como texto
    // (achado Q65 da auditoria de 30/12).
    ignoredClasses:['semFormula']
  };
  const PONTUACAO=/^[.,;:!?)\]%]+/;

  // Vírgula ou ponto logo depois da fórmula não pode cair sozinho no começo da linha.
  function colarPontuacao(raiz){
    raiz.querySelectorAll('.katex:not(.katex-display .katex)').forEach(k=>{
      // o auto-render embrulha cada fórmula num <span> próprio
      const fora=k.parentNode&&k.parentNode.childNodes.length===1?k.parentNode:k;
      const t=fora.nextSibling;
      if(!t||t.nodeType!==3)return;
      const m=t.data.match(PONTUACAO);
      if(!m)return;
      const bases=k.querySelectorAll('.katex-html>.base');
      const ultima=bases[bases.length-1];
      if(!ultima)return;
      const p=document.createElement('span');
      p.className='pontuacao';
      p.textContent=m[0];
      ultima.appendChild(p);
      t.data=t.data.slice(m[0].length);
    });
  }

  // O KaTeX deixa quebrar linha depois de + e ×. Juntamos esses trechos para a linha
  // só quebrar depois de =, ≈, ≤ (como num caderno), nunca no meio de "0,30 × 0,4".
  function quebrarSoNaRelacao(raiz){
    raiz.querySelectorAll('.katex-html').forEach(h=>{
      if(h.dataset.juntado)return;
      h.dataset.juntado='1';
      let b=h.firstElementChild;
      while(b&&b.nextElementSibling){
        const prox=b.nextElementSibling;
        const ultimo=[...b.children].reverse().find(c=>!c.classList.contains('mspace'));
        if(b.classList.contains('base')&&prox.classList.contains('base')&&ultimo&&ultimo.classList.contains('mbin')){
          while(prox.firstChild)b.appendChild(prox.firstChild);
          prox.remove();
        }else b=prox;
      }
    });
  }

  // Em texto com quebra de linha preservada, o \n em volta da fórmula em destaque vira linha vazia.
  function aparar(raiz){
    raiz.querySelectorAll('.katex-display').forEach(d=>{
      const fora=d.parentNode&&d.parentNode.childNodes.length===1?d.parentNode:d;
      const antes=fora.previousSibling,depois=fora.nextSibling;
      // Só grava quando muda: gravar o mesmo texto avisava o observador e a página era varrida de novo (achado Q66).
      if(antes&&antes.nodeType===3){const t=antes.data.replace(/[ \t]*\n[ \t]*$/,'');if(t!==antes.data)antes.data=t}
      if(depois&&depois.nodeType===3){const t=depois.data.replace(/^[ \t]*\n/,'');if(t!==depois.data)depois.data=t}
    });
  }

  // O maxSize do KaTeX só corta tamanho positivo: \raisebox{-9999em} ou \kern-9999em empurravam a tela ou
  // escreviam por cima de outro texto (achado Q64 da auditoria de 30/12). Aqui todo valor em em fica entre -20 e 20.
  const EM=/(-?\d*\.?\d+)em/g;
  function limitar(raiz){
    raiz.querySelectorAll('.katex [style]').forEach(el=>{
      const st=el.getAttribute('style');
      if(!st||!st.includes('em'))return;
      const novo=st.replace(EM,(m,n)=>{const v=parseFloat(n);return Math.abs(v)>20?(v<0?'-20em':'20em'):m});
      if(novo!==st)el.setAttribute('style',novo);
    });
  }

  // Fórmula na linha mais larga que a tela (soma comprida sem "=", que não quebra): ganha rolagem lateral só nela,
  // em vez de a página inteira rolar para os lados no celular (achado Q73 da auditoria de 30/12).
  function rolar(raiz){
    raiz.querySelectorAll('.katex:not(.katex-display .katex)').forEach(k=>{
      if(k.dataset.rolagem)return;
      const caixa=k.parentElement&&k.parentElement.closest('p,li,td,h3,div,.optTexto');
      const largura=caixa&&caixa.clientWidth;
      if(largura&&k.scrollWidth>largura+1){
        k.dataset.rolagem='1';
        Object.assign(k.style,{display:'inline-block',maxWidth:'100%',overflowX:'auto',overflowY:'hidden',verticalAlign:'middle'});
      }
    });
  }

  // Desenha só onde mudou, e não onde só o relógio mudou (achado Q66 da auditoria de 30/12: cada tique do relógio
  // varria a página inteira, umas 3 vezes por segundo numa questão de treino).
  let pendente=false,raizes=new Set();
  function renderizar(){
    pendente=false;
    const lista=raizes.has(document.body)?[document.body]:[...raizes].filter(r=>r.isConnected);
    raizes=new Set();
    if(typeof renderMathInElement!=='function')return;
    for(const raiz of lista){
      if(lista.some(o=>o!==raiz&&o.contains(raiz)))continue;
      try{
        renderMathInElement(raiz,opcoes);
        quebrarSoNaRelacao(raiz);
        colarPontuacao(raiz);
        aparar(raiz);
        limitar(raiz);
        rolar(raiz);
      }catch(e){console.warn('Falha ao renderizar fórmula',e)}
    }
  }
  function agendar(raiz){raizes.add(raiz||document.body);if(!pendente){pendente=true;requestAnimationFrame(renderizar)}}
  window.renderizarFormulas=()=>{raizes.add(document.body);renderizar()};
  const RELOGIO='.clock,[role=timer],#time,#tempoDuvida';
  function iniciar(){
    new MutationObserver(ms=>{
      for(const m of ms){
        const alvo=m.target.nodeType===1?m.target:m.target.parentElement;
        if(!alvo||!alvo.closest)continue;
        // Ignora as mudanças feitas pelo próprio KaTeX (para não entrar em ciclo) e as do relógio.
        if(alvo.closest('.katex')||alvo.closest(RELOGIO))continue;
        agendar(m.type==='characterData'?(alvo.parentElement||alvo):alvo);
      }
    }).observe(document.body,{childList:true,subtree:true,characterData:true});
    agendar();
  }
  if(document.readyState==='loading')document.addEventListener('DOMContentLoaded',iniciar);else iniciar();
})();
