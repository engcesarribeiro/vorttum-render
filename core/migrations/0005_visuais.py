from django.db import migrations

# Complementos visuais da redação adaptada, identificados pela aplicação e pelo item.
FIGURAS={
 (2021,'C',16):dict(tipo="sistema",titulo="Metas regionais em milhares de reais",linhas=["2X + 5Y + 4Z = 690","5X + 2Y + 4Z = 720","3X + 3Y + 2Z = 540"]),
 (2021,'A',27):dict(tipo="tabela",titulo="Aportes no início de janeiro",linhas=[["Ano","Valor aplicado"],*[ [ano,"R$ 10.000"] for ano in range(2018,2022)], [2022,"A determinar"]]),
 (2023,'A',18):dict(tipo="tabela",titulo="Distribuição inicial",linhas=[list("1234567"),[1,2,3,4,5,6,"·"],["·",7,8,9,10,11,12],[13,14,15,16,17,18,"·"]]),
 (2023,'A',19):dict(tipo="tabela",titulo="Compra de móveis",linhas=[["Agência","A","B","C","Total (R$)"],["X",4,7,10,7500],["Y",1,2,3,2080],["Z",2,2,2,"?"]]),
 (2023,'B',20):dict(tipo="diagrama",titulo="Agências ligadas por trajetos diretos",pontos=[[40,160,"A1"],[116,42,"A2"],[280,160,"A3"]],segmentos=[[0,1],[1,2],[0,2]]),
 (2023,'C',17):dict(tipo="matriz",titulo="Transferências entre bancos",linhas=[[0,5,3],[4,0,2],[1,6,0]]),
 (2023,'C',18):dict(tipo="latas",titulo="Objetos por lata",linhas=[21,16,14,27,13]),
 (2023,'C',19):dict(tipo="tabela",titulo="Resultados das partidas",linhas=[["Peças","Vitórias","Empates","Derrotas"],["Pretas","50%","10%","40%"],["Brancas","60%","5%","35%"]]),
}
def executar(apps,schema_editor):
    for (ano,codigo,num),f in FIGURAS.items():
        apps.get_model('core','Questao').objects.using(schema_editor.connection.alias).filter(referencia__caderno__edicao__concurso__instituicao="Banco do Brasil",referencia__caderno__edicao__concurso__cargo="Escriturário • Agente Comercial",referencia__caderno__edicao__data__year=ano,referencia__caderno__codigo=codigo,referencia__numero=num,figura__isnull=True).update(figura=f)

class Migration(migrations.Migration):
    dependencies=[('core','0004_bb')]
    operations=[migrations.RunPython(executar)]
