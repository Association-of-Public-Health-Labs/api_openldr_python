# Doenças avançadas — AD

[CD4](cd4/) publica dois GET agregados na API **2.2.0**: indicadores do período
e série mensal. Ver o [contrato CD4 v1](../../docs/cd4-api.md), com exemplos,
filtros, campos da fonte e regras aprovadas. A fonte é `dbo.CD4` no bind `ad`.
[CrAg](crag/) e [TB-LAM](tblam/) continuam em preparação.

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
inicial nem a serviços. Apenas os dois agregados laboratoriais CD4 estão
publicados; não há pesquisas de pacientes ou indicadores clínicos EPTS.

Adicionar cada conjunto pequeno, testar a paridade e o acesso HTTP e integrar
em `izi` antes de avançar para o seguinte. O
[registo partilhado](../../utilities/route_registry.py) inclui uma vez o
[agregador AD](routes.py), que regista apenas CD4; não publicar placeholders.
