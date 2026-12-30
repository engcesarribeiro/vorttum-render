// Botão Mostrar ao lado de cada senha nas páginas de entrar, cadastro e nova senha (auditoria de UX de 30/12, U9):
// com ele, a senha é digitada uma vez só no cadastro e dá para conferir o que foi digitado no celular.
document.querySelectorAll('input[type=password]').forEach(i=>{
 const b=document.createElement('button');b.type='button';b.className='mostrarSenha';b.textContent='Mostrar'
 b.setAttribute('aria-label','Mostrar a senha');b.setAttribute('aria-pressed','false')
 b.addEventListener('click',()=>{const ver=i.type==='password';i.type=ver?'text':'password';b.textContent=ver?'Esconder':'Mostrar'
  b.setAttribute('aria-label',ver?'Esconder a senha':'Mostrar a senha');b.setAttribute('aria-pressed',String(ver));i.focus()})
 const caixa=document.createElement('span');caixa.className='campoSenha';i.parentNode.insertBefore(caixa,i);caixa.appendChild(i);caixa.appendChild(b)})
