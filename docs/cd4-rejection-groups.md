# CD4 — motivos de rejeição agrupados (API 5.0.0)

## Operações e compatibilidade

- `/hiv/ad/cd4/laboratories/rejection_reasons/`
- `/hiv/ad/cd4/facilities/rejection_reasons/`

O mesmo mapa aplica-se às duas operações para permitir reconciliação. Mantêm
GET, HTTP 200 com array, erros 400/401/403/500, datas, filtros e permissões.
Não se acrescentam rotas ou parâmetros. A API continua com 215 operações.

**Alteração incompatível limitada a estes dois relatórios:** antes havia uma
linha por local e par código/descrição; agora existe uma por local e família.
`rejection_group` é a chave estável. `rejection_code` e `rejection_reason`
passam a ser o código representativo e nome da família. Os pares originais
aparados e respectivas contagens estão em `source_reasons`. Consumidores que
precisem dos códigos originais devem percorrer esse array; não comparar o
código representativo com códigos individuais da fonte. Por isso a versão
global passa de 4.1.0 para **5.0.0**, começando pelo Swagger.

Os pacientes autenticados mantêm os campos originais de rejeição, sem este
agrupamento. Outros relatórios CD4/VL/DPI/TB conservam os seus contratos.

## População, pedidos e resposta

Conta linhas CD4 registadas, não utentes ou amostras físicas únicas. A data
interna é **RegisteredDateTime**; início e fim inclusivos, com limite exclusivo
no dia seguinte. AnalysisDateTime e AuthorisedDateTime não substituem registo.
Mantêm-se `interval_dates`, `province`, `district`, `health_facility` e, só em
laboratories, `lab_code`. Sem província seleccionada são incluídos todos os
locais da fonte; facilities agrupa por província e desce para distrito/US
conforme os filtros. Laboratories agrupa por código e nome de laboratório.
Geografia usa Testing em laboratories e Requesting em facilities.

Há rejeição apenas quando o código **ou** descrição é não vazio após aparar
espaços. NULL/NULL e vazio/vazio não provam rejeição e não entram no total.
Local sem rejeições no intervalo mantém a linha zero existente: grupo
`unknown`, código e motivo `Unknown`, `total: 0`, `source_reasons: []`.
Fonte/localização sem qualquer linha devolve `[]`. Não se fabricam eventos
com o grupo unknown.

Cada família conta todas as suas linhas uma única vez. A soma dos pares em
`source_reasons` é igual ao seu `total`; a soma das famílias por local é igual
ao relatório `rejected_samples/` com os mesmos filtros/intervalo. Não somar
níveis de geografia ou janelas sobrepostos.

```text
/hiv/ad/cd4/laboratories/rejection_reasons/?interval_dates=2026-10-01,2026-10-31&lab_code=LAB1
```

Exemplo inteiramente sintético, abreviado:

```json
[{
  "testing_facility_code": "LAB1",
  "testing_facility": "Laboratório de teste",
  "rejection_group": "clotted_specimen",
  "rejection_code": "COA",
  "rejection_reason": "Amostra coagulada",
  "total": 3,
  "source_reasons": [
    {"rejection_code": "CLOT", "rejection_reason": "Clotted anti coagulated sample", "total": 1},
    {"rejection_code": "COA", "rejection_reason": "Amostra Coagulada", "total": 2}
  ],
  "start_date": "2026-10-01",
  "end_date": "2026-10-31"
}]
```

## Mapa explícito

| rejection_group | Código representativo | Nome | Códigos da fonte |
| --- | --- | --- | --- |
| expired_specimen | 48HRS | Amostra fora do prazo | 48HRS, OLD48, DAY3, OLD30, AM30D, 15DIA |
| missing_specimen | NSRP | Amostra ausente ou recipiente vazio | NSRP, RSA, EMPT |
| clotted_specimen | COA | Amostra coagulada | COA, CLOT |
| technical_failure | MACH | Falha de equipamento ou erro técnico | MACH, ERRTC |
| laboratory_accident | ACC | Acidente de laboratório | ACC |
| repeat_collection | REPIT | Repetir colheita | REPIT, SPUN2, REJOL |
| reagent_shortage | FDR | Falta de reagentes | FDR, OS |
| duplicate_registration | DUPRG | Registo duplicado | DUPRG |
| insufficient_specimen | INS | Amostra insuficiente | INS |
| haemolysed_specimen | HAEM | Amostra hemolisada | HAEM |
| inadequate_label | INLS | Rotulagem inadequada | INLS |
| unlabelled_specimen | AMONR | Amostra sem rótulo | AMONR, SPUN |
| wrong_container | ERR | Tubo ou recipiente incorrecto | ERR, INCT |
| name_mismatch | NAME | Nomes não correspondentes | NAME |
| contaminated_specimen | CONU | Amostra contaminada | CONU, AMCON |
| dry_specimen | DRY | Amostra seca | DRY |
| missing_clinical_details | NOCD | Sem informação clínica | NOCD |
| other | OUTR | Outros motivos | OUTR e restantes códigos/descrições não mapeados |

A família de prazo é deliberadamente ampla: não significa que todos os seus
registos excederam 48 horas. Limites diferentes continuam distinguíveis nos
pares originais. Rotulagem inadequada, ausência de rótulo e nomes divergentes
continuam famílias distintas, como solicitado.

Comparações de código ignoram espaços exteriores e capitalização; descrições
ignoram também acentos. Um código conhecido determina a família, mesmo com
descrição divergente; esta é preservada no detalhe para revisão. **Só se o
código estiver ausente**, uma descrição exacta listada no mapa pode determinar
a família. Um código desconhecido fica em other mesmo quando a descrição se
assemelha à de outra família. Sem pesquisa fuzzy, prefixos ou inferência clínica.

COM, AREGM, PRTLA, AMLIP, FOSUJ, REJMF, AMMC, TUBE, NPRE, SSOB, UNS, AMCEN,
AMCOL, ASI, SBR, SOIL, entre outros, mantêm os detalhes em other. Não se presume
o significado de abreviaturas opacas. Um nome semelhante não prova que estes
códigos partilhem uma causa; acrescentar equivalências exige rever o mapa/testes.

## Evidência de fonte e implementação

Em 02/12/2026, inspecção **só de leitura** do bind AD configurado, confirmando
o nome da base antes da consulta. GROUP BY LIMSRejectionCode/LIMSRejectionDesc
em toda a tabela encontrou 51 pares: dois vazios/NULL e 49 com informação.
Confirmados os aliases solicitados, MACH com espaço final e equivalências
adicionais DAY3/OLD30/AM30D/15DIA, FDR/OS, AMONR/SPUN, ERR/INCT e CONU/AMCON.
O prazo amplo, ausência de amostra/recipiente vazio e falhas técnicas seguem
os grupos aprovados; estas famílias não constituem diagnóstico clínico.

A expressão final foi executada na fonte, também só em leitura: 49 pares com
informação produziram 18 famílias, conservando a população e o detalhe. Esta
é uma observação pontual, não certificação de desempenho ou de todos os
futuros códigos. Não se seleccionaram campos identificáveis de pacientes,
nem se alteraram dados, tabelas ou configurações da fonte.

Mapa partilhado em [cd4_rejection_groups.py](../hiv/ad/cd4/services/cd4_rejection_groups.py),
versão interna `cd4-rejections-v1`. SQL Server 2014 calcula a família e as
contagens por par/local; Python combina apenas estes agregados compactos.
Não carrega registos individuais para contar. CASE/GROUP BY usa literais
apenas do dicionário estático para evitar o erro pyodbc 8120; filtros continuam
parametrizados. Não se alteram o modelo completo CD4 ou a tabela clínica.

## Validação e ordem de publicação

Testes sintéticos usam exclusivamente o alvo SQL descartável explícito
`OpenLDR_API_test_deactivation_validation`, major 12/compatibilidade 120,
com rollback do DDL/dados. Nunca usam credenciais clínicas como alvo de escrita.

- Dirigidos: **100 aprovados**, incluindo **55 casos SQL nativos**.
- Suite completa: **3 724 aprovados, um ignorado**, em **86,63 segundos**.
  Skip anterior: `tests/hiv/test_eid_summary.py:72`, single-row route.
- Gate: **122/122 SQL nativos aprovados**; Swagger **5.0.0, 215 operações/215
  caminhos, zero problemas**.
- Casos novos exercitam todos os aliases indicados e adicionais, normalização,
  acentos, fallback sem código, conflito código/descrição, motivos desconhecidos,
  detalhe e reconciliação, NULL/vazios, locais zero, datas independentes e fim
  inclusivo, filtros/drill-down, permissões e JWT de conta desactivada.
- Inspecção posterior confirmou **zero tabelas de utilizador** no alvo de teste.
  O diff foi verificado e não introduziu ocorrências novas das credenciais
  configuradas. As consultas à fonte real acima foram separadas e só de leitura.

1. Verificar as migrações anteriores de contas/utilização antes da nova API;
   esta entrega não acrescenta migração SQL.
2. Validar em teste aliases, contagens, datas, filtros e adaptações do consumidor
   para `rejection_group`/`source_reasons`, com conta AD activa. As permissões
   Clerk/legadas mantêm-se; serviços continuam sem AD.
3. Após testes/revisão, integrar a branch isolada localmente em izi; a aceitação
   pessoal e integração em dev são feitas pelo utilizador.
4. Reiniciar os workers e confirmar Swagger 5.0.0 no perfil do ambiente.
   Estas operações CD4 não usam cache; não se acrescenta invalidação nova.

### Ficheiros desta entrega

- [CHANGELOG.md](../CHANGELOG.md)
- [CLAUDE.md](../CLAUDE.md)
- [README.md](../README.md)
- [docs/api-contract.md](api-contract.md)
- [docs/cd4-api.md](cd4-api.md)
- [docs/cd4-rejection-groups.md](cd4-rejection-groups.md)
- [docs/release-checklist.md](release-checklist.md)
- [docs/update-plan-2026-11.md](update-plan-2026-11.md)
- [hiv/ad/cd4/controllers/cd4_controller_facilities.py](../hiv/ad/cd4/controllers/cd4_controller_facilities.py)
- [hiv/ad/cd4/controllers/cd4_controller_laboratory.py](../hiv/ad/cd4/controllers/cd4_controller_laboratory.py)
- [hiv/ad/cd4/services/cd4_rejection_groups.py](../hiv/ad/cd4/services/cd4_rejection_groups.py)
- [hiv/ad/cd4/services/cd4_reporting.py](../hiv/ad/cd4/services/cd4_reporting.py)
- [hiv/ad/cd4/swagger.py](../hiv/ad/cd4/swagger.py)
- [tests/test_cd4_rejections.py](../tests/test_cd4_rejections.py)
- [tests/test_sqlserver_cd4_rejections.py](../tests/test_sqlserver_cd4_rejections.py)
- [tests/test_sqlserver_cd4_reporting.py](../tests/test_sqlserver_cd4_reporting.py)
- [utilities/api_version.py](../utilities/api_version.py)
- [utilities/swagger.py](../utilities/swagger.py)
