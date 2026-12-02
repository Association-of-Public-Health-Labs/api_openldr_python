# VL — testes por tipo de amostra e equipamento (API 4.1.0)

Seis GET novos, sem alterar os contratos dos relatórios existentes:

| Área | Tipo de amostra | Equipamento |
| --- | --- | --- |
| Sumário | `/hiv/vl/summary/tested_samples_by_specimen_type/` | `/hiv/vl/summary/tested_samples_by_equipment/` |
| Província/distrito/US | `/hiv/vl/facilities/tested_samples_by_specimen_type/` | `/hiv/vl/facilities/tested_samples_by_equipment/` |
| Laboratório | `/hiv/vl/laboratories/tested_samples_by_specimen_type/` | `/hiv/vl/laboratories/tested_samples_by_equipment/` |

## População e requests

Contam **linhas de VlData com AnalysisDateTime no intervalo**, como o relatório
VL de número de análises. Não são utentes, pedidos ou amostras físicas únicas;
versões/repetições presentes na fonte continuam a contar. Não é exigido um
resultado disponível. A data de registo/validação não substitui a de análise.

`interval_dates` segue o parser comum, duas datas ISO, CSV ou repetidas;
omissão usa a janela comum dos últimos 12 meses. A comparação usa o helper
VL de dias inteiros: ambos os dias são incluídos, até ao fim do último dia.
Os relatórios antigos que conservam BETWEEN com fim à meia-noite não foram
alterados; numa reconciliação, usar os mesmos limites efectivos.

Filtros comuns relevantes: `province`, `district`, `health_facility`,
`lab_code`, `age_range`. Sem localização, o sumário devolve os totais nacionais
por grupo; facilities devolve um array por província e grupo; laboratories,
por laboratório e grupo. Não há exclusão implícita de laboratórios PoC ou
códigos que não começam por P.

Localização no sumário/facilities usa Requesting; laboratório usa Testing.
Os filtros de província, distrito e unidade são combinados por intersecção;
`lab_code` sempre filtra TestingFacilityCode. A unidade é seleccionada pelo
nome. Em facilities, `facility_type`/`disaggregation` seguem os helpers VL
existentes para descer província → distrito → US. Os outros dois grupos têm
o agrupamento fixo do respectivo endpoint.

Não existem parâmetros para escolher o mapeamento ou a coluna da data.
Requests de dados exigem o Bearer verificado e conta local activa. Capacidade
VL sob Clerk enforcement, papel VL/global/Admin no modo legado; o acesso por
US (`facility_type=health_facility`) conserva a restrição Admin legada.
Serviços VL autorizados seguem a política comum. Desactivação recusa o JWT
no pedido seguinte, antes do cache. Respostas de erro seguem o pipeline comum,
sem SQL/credenciais ou campos de pacientes.

## Grupos de amostras

Campos: `LIMSSpecimenSourceCode` e `LIMSSpecimenSourceDesc`. Aparar espaços,
uniformizar capitalização; a comparação de descrições ignora acentos.

| specimen_group | Nome de apresentação | Regra |
| --- | --- | --- |
| plasma | Plasma | PL, PSC; SAT com descrição Plasma/Plasma Seco |
| dried_blood_spot | Sangue seco em papel de filtro | DBS, descrições Sangue Seco em Papel de Filtro/Mancha de sangue seco |
| whole_blood | Sangue total | SA; SAT com descrição Sangue/Sangue Total |
| ambiguous | Ambíguo/inconsistente | SAT sem descrição resolúvel; código conhecido com descrição contraditória/não reconhecida |
| other | Outros tipos de amostra | Código não mapeado ou descrição não reconhecida sem código |
| unknown | Não informado | Código e descrição vazios/NULL |

Um código não ambíguo PL/PSC/DBS/SA sem descrição mantém o seu grupo. Se faltar
o código, uma descrição exacta reconhecida pode classificar a amostra. Código
não reconhecido, mesmo com descrição conhecida, fica em `other`, para não
inventar uma equivalência. SAT só se resolve pela descrição: não é convertido
automaticamente todo para plasma ou sangue. Uma combinação como PL/Sangue
Total fica em `ambiguous`.

Os seis grupos são mutuamente exclusivos e cobrem todas as linhas analisadas.
Outros, ambíguos e não informados não são descartados. O código HL7, vazio no
recorte inspeccionado, não é usado como fallback não validado.

## Grupos de equipamentos

Campo: `LIMSAnalyzerCode`, aparado e normalizado para maiúsculas.

| equipment_group | Nome de apresentação | Códigos |
| --- | --- | --- |
| cobas_6800 | cobas 6800 | C680A, C6800 |
| alinity | Alinity | ALNTY, ALNTA, ALNTB, ALINK |
| panther | Panther | PNTHA, PNTHC, PNTHR |
| m2000 | m2000 | M2000, M200A, M200B |
| mpima_pima | m-PIMA/PIMA | MPIMA, PIMA |
| genexpert | GeneXpert | GENEX, GENED |
| other | Outros equipamentos | Restantes códigos |
| unknown | Não informado | NULL/vazio |

São os agrupamentos solicitados, não uma inferência do fabricante ou do ensaio
realizado. `COBAS` genérico, por exemplo, não prova que o modelo é 6800.

## Respostas

Array JSON com `total` (COUNT_BIG), `start_date`, `end_date` e:

- Amostras: `specimen_group` (chave estável) e `specimen_type` (nome).
- Equipamentos: `equipment_group` e `equipment`.
- Facilities: também `requesting_facility`, província por defeito.
- Laboratories: também `testing_facility`.

Sem dados no recorte, `[]`. A soma dos grupos da mesma localização/pedido
conserva o total de linhas analisadas. Não somar respostas de níveis ou filtros
sobrepostos para obter um total nacional. Nenhum nome, contacto ou identificador
de paciente é seleccionado. Só as linhas já agregadas chegam ao Python.

```text
/hiv/vl/summary/tested_samples_by_specimen_type/?interval_dates=2026-10-01,2026-10-31
/hiv/vl/facilities/tested_samples_by_equipment/?interval_dates=2026-10-01,2026-10-31&province=Niassa&facility_type=province
/hiv/vl/laboratories/tested_samples_by_equipment/?interval_dates=2026-10-01,2026-10-31&lab_code=LAB1
```

Exemplo sintético abreviado de equipamentos por província:

```json
[{"requesting_facility":"Niassa","equipment_group":"cobas_6800","equipment":"cobas 6800","total":100,"start_date":"2026-10-01","end_date":"2026-10-31"}]
```

## Inspecção da fonte — 02/12/2026

Foi consultado apenas o schema e contagens por códigos/descrições, no bind VL
configurado do domínio cdr. Recorte de AnalysisDateTime:
**2025-12-02 a 2026-12-03 exclusivo**, incluindo 02/12/2026. Sem SELECT de dados
identificáveis, alterações de tabelas/dados ou de configurações de ligação.

Confirmados os tipos datetime/varchar do modelo, os dois usos de SAT, códigos
com espaços finais, ambos os grupos principais e códigos adicionais. Exemplos:
LP/Líquido pleural, EXP/Expectoração, S/Soro, misturas e descrições atípicas;
FACSC, BC-AU, EIC73, VISTC, LN01, PREST, MANUA, AB400, COBAS, XS1KI, entre outros.
Não existe tabela de dicionário de analisadores/amostras visível no schema
inspeccionado. Esses valores ficam em `other`, sem atribuir modelos ou grupos
por semelhança de prefixo. Não se publica aqui uma frequência de grupos raros.

As expressões finais de classificação também foram executadas, em leitura,
sobre a mesma janela da fonte. Ambas conservaram a mesma população total.
É uma verificação pontual de execução, não certificação de desempenho em
produção ou de completude dos códigos fora desse recorte.

## Publicação e manutenção

Mapeamento partilhado [vl_dimension_groups.py](../hiv/vl/services/vl_dimension_groups.py),
versão interna `vl-test-dimensions-v1`, reutilizado nas três áreas. SQL GROUP BY
usa literais apenas do mapa estático; filtros de clientes permanecem bind
parameters. Testes nativos exercitam o SQL real do SQL Server 2014, incluindo
o erro 8120 que placeholders repetidos em CASE/GROUP BY poderiam causar.

API **4.1.0**, MINOR com seis rotas novas. Sem migração e sem alterar regras dos
relatórios anteriores, AD, DPI ou TB. O modelo VL já contém os campos necessários.
Aplicar/verificar as migrações anteriores de contas/utilização antes da API;
validar em teste, integrar em izi, reiniciar os workers e conferir Swagger.
O utilizador integra dev pessoalmente após aceitação. As regras/cache comuns
VL aplicam-se; entradas já consultadas no período default são aquecidas pelo
processo existente. Alterações futuras dos mapas exigem rever a versão interna
e invalidar/recalcular os respectivos caches.

## Evidência de validação — 02/12/2026

- Dirigidos: **115 aprovados**, incluindo **14 casos SQL nativos**.
- Suite completa: **3 714 aprovados, um ignorado**, em **115,33 segundos**.
  Skip anterior: `tests/hiv/test_eid_summary.py:72`, single-row route.
- Gate: **113/113 SQL nativos aprovados**. Contrato Swagger: **4.1.0,
  215 operações/215 caminhos, sem problemas**.
- Depois dos destaques finais no Swagger: **38 testes de contrato/Swagger
  aprovados**. Inspecção posterior confirmou zero tabelas de utilizador no
  alvo descartável; verificação do diff não encontrou credenciais novas.
- Alvo SQL nativo explicitamente vazio/descartável, major 12/compatibilidade
  120; DDL/dados revertidos. Não se usam credenciais da aplicação como alvo
  de escrita de testes. As consultas à fonte real descritas acima são separadas
  dessa validação e foram exclusivamente de leitura.

### Ficheiros alterados nesta entrega

- [CHANGELOG.md](../CHANGELOG.md)
- [CLAUDE.md](../CLAUDE.md)
- [README.md](../README.md)
- [docs/api-contract.md](../docs/api-contract.md)
- [docs/cd4-api.md](../docs/cd4-api.md)
- [docs/release-checklist.md](../docs/release-checklist.md)
- [docs/update-plan-2026-11.md](../docs/update-plan-2026-11.md)
- [docs/vl-test-dimensions.md](../docs/vl-test-dimensions.md)
- [hiv/vl/controllers/vl_controller_facility.py](../hiv/vl/controllers/vl_controller_facility.py)
- [hiv/vl/controllers/vl_controller_laboratory.py](../hiv/vl/controllers/vl_controller_laboratory.py)
- [hiv/vl/controllers/vl_controller_summary.py](../hiv/vl/controllers/vl_controller_summary.py)
- [hiv/vl/routes.py](../hiv/vl/routes.py)
- [hiv/vl/services/vl_dimension_groups.py](../hiv/vl/services/vl_dimension_groups.py)
- [hiv/vl/services/vl_services_facilities.py](../hiv/vl/services/vl_services_facilities.py)
- [hiv/vl/services/vl_services_laboratory.py](../hiv/vl/services/vl_services_laboratory.py)
- [hiv/vl/services/vl_services_summary.py](../hiv/vl/services/vl_services_summary.py)
- [hiv/vl/services/vl_test_dimensions.py](../hiv/vl/services/vl_test_dimensions.py)
- [hiv/vl/swagger_dimensions.py](../hiv/vl/swagger_dimensions.py)
- [tests/test_cd4_reporting.py](../tests/test_cd4_reporting.py)
- [tests/test_sqlserver_vl_test_dimensions.py](../tests/test_sqlserver_vl_test_dimensions.py)
- [tests/test_vl_test_dimensions.py](../tests/test_vl_test_dimensions.py)
- [utilities/api_version.py](../utilities/api_version.py)
- [utilities/swagger.py](../utilities/swagger.py)
