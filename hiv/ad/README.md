# Doenças avançadas — AD

Estrutura inicial de [CrAg](crag/), [TB-LAM](tblam/) e [CD4](cd4/).
Os pacotes actuais são placeholders: não há modelos de dados ou rotas AD
registadas na aplicação. O bind `ad` existente não define por si as tabelas,
os indicadores ou o acesso.

O [plano de implementação AD](../../docs/ad-implementation-plan.md) organiza
as entregas a partir dos indicadores recebidos em 01/12/2026. O
[inventário das duas páginas](../../docs/ad-dashboard-indicators.md) liga os
indicadores às fontes e às [queries candidatas](../../sql/ad/README.md).
A [proposta de endpoints](../../docs/ad-endpoint-plan.md) detalha os métodos,
rotas, filtros, respostas e responsabilidades de serviços/controladores.
O trabalho é backend; as imagens servem de referência aos dados a expor.
Antes de implementar, preencher o
[contrato do indicador](../../docs/templates/indicator-contract.md) e seguir a
[integração AD/EPTS](../../docs/module-integration.md). A primeira entrega deve
fechar as fontes e regras dos indicadores. A preparação AD-02 na versão 2.1.6
já reconhece a capacidade Clerk `ad` explícita, sem concedê-la na migração
inicial nem a serviços. Não há ainda rotas clínicas AD publicadas.

Adicionar cada conjunto pequeno, testar a paridade e o acesso HTTP e integrar
em `izi` antes de avançar para o seguinte. O
[registo partilhado](../../utilities/route_registry.py) é o ponto de entrada
futuro para o agregador de rotas AD; não registar placeholders como endpoints.
