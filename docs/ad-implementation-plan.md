# Plano de implementação de doenças avançadas — AD

Estado: **CD4 reorganizado no padrão VL/DPI/TB: 42 GET com datas internas;
aguarda aceitação do utilizador antes de TB-LAM**.
Base técnica: contrato da API 4.0.0, [guia de módulos](module-integration.md)
e [roteiro de integração/publicação](release-checklist.md). O
[contrato CD4 corrigido](cd4-api.md) substitui a primeira entrega: resultado
CD4FinalResult, datas de registo/teste separadas e estruturas comuns. As regras clínicas pendentes estão
no [inventário AD-01](ad-dashboard-indicators.md); a
[proposta de endpoints](ad-endpoint-plan.md) define o trabalho backend seguinte.

## Objectivo e estado actual

Implementar CrAg, TB-LAM e CD4 no [módulo AD](../hiv/ad/), com modelos,
serviços, controladores e rotas correspondentes aos indicadores recebidos em
01/12/2026. Entregar um conjunto pequeno de cada vez, validado e integrado
em `izi`, antes de começar o seguinte.

Já existem:

- [CrAg](../hiv/ad/crag/), [TB-LAM](../hiv/ad/tblam/) e
  [CD4](../hiv/ad/cd4/); CD4 já tem projecção de dados, serviços, controladores
  e 42 rotas; CrAg/TB-LAM mantêm pacotes vazios;
- bind SQLAlchemy `ad`, configurado por `DB_HIV_AD`, e papel legado `ad`;
- pipeline autenticada, controlo de pacientes, cache, auditoria e testes comuns;
- [registo único de rotas](../utilities/route_registry.py) e
  [verificador de contrato](../tools/check_api_contract.py).

Foram recebidas as tabelas laboratoriais `CD4`, `TBLam`, `Cryptococcus` e as
duas páginas de indicadores. Faltam confirmar fórmulas, códigos de resultados,
chaves/datas, população e fontes clínicas EPTS. Existem
[queries SQL candidatas](../sql/ad/README.md), ainda sem paridade oficial.
O utilizador aprovou as regras iniciais CD4 em 01/12/2026, para uma primeira
versão que poderá ser ampliada. A política Clerk já reconhece `ad` explícito
desde AD-02; campos/datas/chave e limites CD4 já constam do contrato corrigido.
Um bind configurado ou um papel reservado não torna
os dados nem os endpoints implementados.

## Informação a receber por indicador

Usar o [modelo de contrato](templates/indicator-contract.md). Para cada item:

| Campo | Informação necessária |
| --- | --- |
| Identificação | CrAg/TB-LAM/CD4, nome, finalidade e prioridade |
| Fonte | Base/schema/tabela/view, colunas e tipos; SQL/relatório de referência, se existir |
| Unidade | Pessoas, amostras ou testes; chaves, joins, duplicados e retestes |
| Regra | Inclusões/exclusões, categorias, numerador/denominador e arredondamento |
| Datas | Campo usado, fuso, janela e limites inclusivos/exclusivos |
| Filtros | Obrigatórios/opcionais, defaults, valores válidos e desagregações |
| Resposta | Campos/tipos, ordenação, NULL, vazio e paginação quando aplicável |
| Acesso | Agregado ou identificável; restrições de unidade/organização e consumidores |
| Referência | Exemplos agregados com filtros exactos e resultado esperado |

Para CD4, confirmar as unidades e os campos realmente existentes; para CrAg e
TB-LAM, confirmar a codificação dos resultados e o tratamento de repetidos ou
indeterminados. Limiares e elegibilidade virão dos indicadores aprovados.
Não enviar credenciais, nomes ou identificadores reais de pacientes.

## Entregas sequenciais

| Ordem | Branch proposta | Entrega | Critério de passagem |
| --- | --- | --- | --- |
| AD-01 | `feat/ad-sql-indicator-contracts` | Inventário recebido, queries SQL candidatas, dependências clínicas e proposta HTTP | Testes SQL aprovados; definições/paridade precisam da validação do utilizador antes de publicar indicadores |
| AD-02 | `feat/ad-access-policy` | Política AD nos dois modos e preparação dos testes SQL | Sem ampliação implícita de acesso; casos positivos/negativos aprovados |
| AD-03 | `feat/ad-cd4-first-indicators` | Dois primeiros agregados CD4, do modelo ao Swagger | Pedidos/resultados, unidades/regras, paridade e autorização HTTP aprovados |
| AD-03 correcção | `fix/cd4-contract-drilldown-dates` | Estruturas comuns, modelo completo, CD4FinalResult, datas próprias e pacientes protegidos; API 3.0.0 | Testes e contrato verificados antes de merge em izi; aceitação pessoal antes de dev/TB-LAM |
| CD4 relatórios | `feat/cd4-production-reporting` | API 4.0.0: sumário, unidades e laboratórios, datas internas, pedidos mínimos, locais sem movimento e novos indicadores | Testes SQL nativos e contrato antes de izi; aceitação antes de TB-LAM |
| AD-04 | `feat/ad-tblam-first-indicators` | Primeiro conjunto TB-LAM completo | Mesmos controlos, com fixtures e contrato próprios |
| AD-05 | `feat/ad-crag-first-indicators` | Primeiro conjunto CrAg e cascatas com os ensaios anteriores | Amostras, ligação/elegibilidade e resultados de referência comprovados |

A ordem proposta é CD4 → TB-LAM → CrAg/cascatas, porque CD4 ancora os
indicadores recebidos. Indicadores clínicos entram em conjuntos posteriores,
dependentes das fontes EPTS, conforme a proposta HTTP. Cada linha
começa no `izi` validado mais recente. Se um módulo tiver muitos indicadores,
dividi-los em entregas adicionais, sem manter várias implementações pendentes.
Não criar antecipadamente as branches seguintes ou publicar controladores vazios.

AD-01 entrega documentação, SQL manual e testes, sem alterar a versão da API.
Alterações compatíveis que
publiquem novas operações usam MINOR; correcções compatíveis usam PATCH.
A versão exacta será atribuída quando fechar o contrato da entrega.

## Política de acesso implementada em AD-02

Contrato da versão 2.1.6, sem concessões a contas reais:

- **Modo legado:** o papel `ad` lê os agregados AD; `global` e `Admin` conservam
  o alcance transversal previsto. Acesso identificável mantém restrições Admin.
- **Modo Clerk:** dashboard `ad` comum aos três módulos. Exigir
  concessão explícita; o papel SQL `global` ou `Admin` não substitui o claim.
  Pacientes exigem dashboard AD e `patientData=true`; `admin=true` continua
  independente. Se forem necessários acessos separados aos três ensaios,
  rever a proposta antes de codificar a política.
- **Serviços:** recusa de AD nos dois modos. `SERVICE_DASHBOARDS` mantém
  explicitamente VL/EID/TB, separado de `KNOWN_DASHBOARDS`; nem SQL Admin/global
  nem claims adicionais num JWT HS256 concedem AD.
- **Migração de permissões:** não conceder AD em massa nem alterar restrições
  existentes. Rever a atribuição inicial, o inventário e o verificador de JWT;
  novas capacidades precisam de token renovado.

Rever em conjunto [papéis](../auth/roles.py),
[permissões](../utilities/permissions.py), ferramentas Clerk,
eventos/relatórios de utilização, classificadores de pacientes e Swagger.
Os testes devem impedir que uma conta autorizada apenas em VL/DPI/TB passe a
consultar AD, ou que um dashboard AD conceda administração/pacientes por si só.

## Organização técnica de cada módulo

| Camada | Responsabilidade | Entrega esperada |
| --- | --- | --- |
| Modelos | Mapear a fonte confirmada no bind correcto | Colunas/tipos/chaves verificados; sem presumir nomes da tabela |
| Serviços | Aplicar filtros e calcular os indicadores | Consultas parametrizadas, agregações e resultado determinístico |
| Controladores | Autenticar/autorizar, validar e responder | `run_reporting_endpoint`, respostas e privacidade existentes |
| Rotas | Expor os indicadores acordados | Caminhos/métodos e Swagger com exemplos sintéticos |
| Testes | Comparar referência e acesso | Fixtures sintéticas, motor real e pedidos HTTP |

Prefixos propostos: `/hiv/ad/crag/`, `/hiv/ad/tblam/`, `/hiv/ad/cd4/`.
Os caminhos e filtros candidatos constam da [proposta HTTP](ad-endpoint-plan.md);
as rotas só serão registadas após fechar regras, serviços e testes.
Não reservar agora endpoints genéricos que executem SQL ou aceitem nomes de
tabelas/colunas enviados pelo cliente.

O [agregador AD](../hiv/ad/routes.py) reúne CD4 e está incluído uma vez no
registo partilhado. Acrescentar só módulos implementados. Um controlador agregado não deve
devolver identificadores pessoais. Se houver pesquisas individuais, separar
o contrato e a classificação de pacientes para autorização, auditoria e cache.

## Testes necessários em cada entrega

1. **Contagem:** referência aprovada, vazio/NULL, duplicados, retestes,
   categorias e denominadores, com os mesmos filtros e estado da fonte.
2. **Datas/filtros:** fronteiras, datas inválidas, filtros desconhecidos e
   desagregações; erros antes de consultar a fonte.
3. **Acesso HTTP:** agregado autorizado, conta sem AD, sem token, inactiva e
   JWT anterior à desactivação; pacientes com/sem permissão e serviços.
4. **Cache/auditoria:** autorização antes de HIT, separação por filtros,
   preservação de histórico e ausência de dados identificáveis nos logs.
5. **SQL real:** mapeamento, Unicode, datas, resultados, plano e volume
   representativos no motor/versão efectivamente usados.
6. **Regressão:** verificador de contrato, testes dirigidos e suite completa;
   todos os casos ignorados devem ter justificação registada.

Os 25 casos SQL originais certificam contas/utilização. AD-01 acrescentou 16
casos de queries laboratoriais, AD-02 dois casos de acesso/auditoria AD e
AD-03 onze casos dos endpoints/serviços CD4 no motor nativo,
com fixture opt-in, alvo vazio e descartável e dados sintéticos. Não reutilizar implicitamente
`DB_HIV_AD` ou credenciais da aplicação para criar/apagar tabelas em dados reais.
O plano e os limites de desempenho serão avaliados com volume acordado;
não definir um SLA arbitrário a partir das amostras de utilização da API.

## Integração, validação e publicação

Para cada entrega: branch isolada, diff revisto, resultados de referência,
testes aprovados, versão/documentos actualizados e merge local para `izi`.
O utilizador valida a API e determina a passagem a `dev` e ao próximo conjunto.
Preservar alterações da equipa e remover apenas worktrees concluídas e limpas,
mantendo commits/branches e configurações locais.

Se forem necessárias views, índices ou migrações novas, entregar SQL manual
compatível e testado, aplicado antes da versão que dele depende. A fase de
inventário não altera dados nem schemas. A reversão conserva contas/histórico
e usa uma API que respeite `is_active`.

## Depois de AD

Os restantes reports EPTS entram numa fase separada, após validação dos conjuntos AD.
Usar o [inventário Metabase](module-integration.md): IDs/SQL/definições, filtros,
motor, acesso e amostras agregadas. As regras EPTS não serão inferidas dos
indicadores laboratoriais AD.

Os indicadores clínicos AD recebidos precisam da fonte EPTS durante AD,
conforme o [inventário](ad-dashboard-indicators.md); não esperar pela fase dos
restantes reports para obter estas dependências.

Os dois endpoints CD4 foram implementados na branch própria AD-03. O próximo
passo é o utilizador validar esta primeira versão e avançar depois para TB-LAM.
Evoluções CD4 manterão definição/versão explícitas, sem mudar silenciosamente v1.
