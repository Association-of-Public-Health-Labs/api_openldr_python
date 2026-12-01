# Doenças avançadas — AD

Estrutura inicial de [CrAg](crag/), [TB-LAM](tblam/) e [CD4](cd4/).
Os pacotes actuais são placeholders: não há modelos de dados ou rotas AD
registadas na aplicação. O bind `ad` existente não define por si as tabelas,
os indicadores ou o acesso.

O [plano de implementação AD](../../docs/ad-implementation-plan.md) organiza
as entregas a partir dos indicadores que o utilizador irá fornecer.
Antes de implementar, preencher o
[contrato do indicador](../../docs/templates/indicator-contract.md) e seguir a
[integração AD/EPTS](../../docs/module-integration.md). A primeira entrega deve
fechar as fontes e as permissões AD nos dois modos; a capacidade Clerk `ad`
ainda não é reconhecida pela política publicada.

Adicionar cada conjunto pequeno, testar a paridade e o acesso HTTP e integrar
em `izi` antes de avançar para o seguinte. O
[registo partilhado](../../utilities/route_registry.py) é o ponto de entrada
futuro para o agregador de rotas AD; não registar placeholders como endpoints.
