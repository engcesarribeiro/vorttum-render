"""Formatos fechados. Nenhuma entrada é interpretada como código HTML ou SVG."""
def valido(f):
    def texto(s):
        return isinstance(s,str) and 0<len(s.strip())<=20000
    def numero(n):
        return type(n) in (int,float) and -1e12<=n<=1e12
    def vetor(v,tam):
        return isinstance(v,list) and 1<=len(v)<=tam
    if not isinstance(f,dict) or not texto(f.get("titulo")):return False
    t=f.get("tipo","barras")
    if t=="barras":
        b=f.get("barras")
        return isinstance(b,dict) and 1<=len(b)<=10 and all(texto(k) and numero(v) and v>=0 for k,v in b.items())
    l=f.get("linhas")
    if t in ("matriz","tabela"):
        return vetor(l,20) and all(vetor(r,12) and len(r)==len(l[0]) and all(texto(c) or numero(c) for c in r) for r in l)
    if t=="sistema":return vetor(l,10) and all(texto(x) for x in l)
    if t=="latas":return vetor(l,8) and all(type(n)==int and 0<=n<=999 for n in l)
    if t=="diagrama":
        pts=f.get("pontos")
        links=f.get("segmentos")
        return vetor(pts,30) and all(isinstance(p,list) and len(p)==3 and numero(p[0]) and 15<=p[0]<=305 and numero(p[1]) and 24<=p[1]<=185 and texto(p[2]) for p in pts) and vetor(links,60) and all(isinstance(e,list) and len(e)==2 and all(type(i)==int and 0<=i<len(pts) for i in e) for e in links)
    return False

INSTRUCAO="""Em figura use null ou um objeto com titulo e tipo. Para barras use barras como mapa de rótulos e valores não negativos. Para matriz ou tabela, use linhas como array retangular de números ou textos (primeira linha da tabela contém os cabeçalhos). Para sistema use linhas como lista de equações em texto. Para diagrama use pontos no formato [[40,150,"A"],[160,35,"B"],[280,150,"C"]] em uma tela de 320 por 200 (x entre 15 e 305 e y entre 24 e 185), e segmentos como pares de índices [[0,1],[1,2],[2,0]]. Para latas, use linhas como lista de até oito inteiros entre 0 e 999. Descreva no enunciado tudo que é necessário para interpretar a figura. Não envie HTML ou SVG. """
