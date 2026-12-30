// Tema da tela: Automático (segue o celular), Claro ou Escuro (core/tema.py).
// Roda sem defer, no <head>, antes de a página aparecer: assim quem usa o escuro não vê o claro piscar.
// A escolha fica no aparelho (localStorage) e, para quem entrou, na conta: o servidor põe
// data-tema="..." no <html> e ela vale mais que a do aparelho (troca feita em outro celular).
(function(){
 var raiz=document.documentElement,CHAVE='vortte-tema',TEMAS=['auto','claro','escuro']
 var conta=raiz.getAttribute('data-tema'),guardado=null
 try{guardado=localStorage.getItem(CHAVE)}catch(e){}
 var escolha=TEMAS.indexOf(conta)>=0?conta:TEMAS.indexOf(guardado)>=0?guardado:'auto'
 if(conta&&conta!==guardado)try{localStorage.setItem(CHAVE,conta)}catch(e){}
 var celular=window.matchMedia?window.matchMedia('(prefers-color-scheme: dark)'):null
 function aplicar(){
  var escuro=escolha==='escuro'||(escolha==='auto'&&!!celular&&celular.matches)
  raiz.classList.toggle('escuro',escuro)
  var cor=document.querySelector('meta[name=theme-color]')
  if(cor)cor.setAttribute('content',escuro?'#171e23':'#ffffff')
 }
 aplicar()
 if(celular){if(celular.addEventListener)celular.addEventListener('change',aplicar);else if(celular.addListener)celular.addListener(aplicar)}
 window.temaEscolhido=function(){return escolha}
 window.aplicarTema=function(t){
  if(TEMAS.indexOf(t)<0)return
  escolha=t
  raiz.setAttribute('data-tema',t)
  try{localStorage.setItem(CHAVE,t)}catch(e){}
  aplicar()
 }
})()
