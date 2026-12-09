# Proteção de dados e governança do ResolveAI

**Status:** proposta inicial para validação; não é política aprovada nem parecer
jurídico.  
**Escopo:** aplicação ResolveAI, integração GLPI, importação CSV e indexação
RAG.  
**Revisão:** validar com o controlador dos dados, encarregado de dados,
Segurança da Informação e responsáveis pelo GLPI antes de uso em produção.

## 1. Objetivo e princípios

O ResolveAI deve tratar dados de chamados somente para apoiar a triagem e a
consulta de histórico técnico. A ferramenta produz recomendações; a decisão
permanece com uma pessoa autorizada. O uso deve observar finalidade,
necessidade, transparência, segurança, prevenção e responsabilização, conforme
as políticas da organização e a legislação aplicável, incluindo a LGPD quando
pertinente.

Este documento descreve controles pretendidos e o estado identificado no
código. A presença de um controle parcial não significa que o sistema esteja
pronto ou certificado para produção.

## 2. Inventário preliminar de dados

| Fluxo | Dados tratados | Finalidade | Persistência observada |
|---|---|---|---|
| Importação CSV local | ID, título, descrição e colunas opcionais, como status, data e solução | Visualizar e pesquisar chamados no aplicativo local | A importação cria um DataFrame para a sessão; não há gravação explícita do CSV no código examinado. Confirmar logs, temporários e configuração do ambiente Streamlit. |
| Análise pelo GLPI | ID, título e descrição do chamado | Sugerir setor, impacto, urgência, prioridade e SLA | O plugin encaminha os campos ao backend. O classificador atual é baseado em regras; não foi encontrado envio desse endpoint a um provedor de modelo de IA. |
| Decisões de recorrência | ID do chamado, chave, classificação, ator, justificativa, evidência, setor, ativo e período | Registrar decisões de manutenção/recorrência | SQLite nas tabelas `recurrence_decisions` e `audit_events`. O evento de auditoria também armazena o payload integral recebido. |
| Notificações | ID do chamado, setor, gestor, prioridade, motivo e prazo de SLA | Apoiar o acompanhamento de chamados de alta prioridade | SQLite na tabela `notifications`; inclui nome/e-mail informado para o gestor, quando fornecido. |
| Indexação RAG | Título, descrição, soluções, acompanhamentos, ID do chamado, entidade, status e data de modificação | Recuperar referências de chamados solucionados/fechados | Coleção persistente Chroma e arquivo local de watermark. A indexação inclui texto livre de soluções e acompanhamentos. |

Descrições, soluções, acompanhamentos, justificativas e evidências são campos de
texto livre: podem conter nomes, contatos, credenciais, dados de clientes,
informações de saúde ou outros dados pessoais/sensíveis não previstos no
esquema. O ResolveAI não deve assumir que esses campos contêm apenas informação
técnica.

## 3. Fluxos e limites de confiança

1. **CSV:** o usuário carrega o arquivo no Streamlit; os dados são validados e
   apresentados para pesquisa local. A aplicação não indica, por si só, a
   classificação de acesso do arquivo nem o prazo de descarte da sessão.
2. **GLPI:** o navegador chama um endpoint PHP do plugin. O endpoint verifica a
   sessão e o acesso de leitura ao chamado antes de encaminhar título e
   descrição ao `RESOLVEAI_API_URL`. A URL é configurada no ambiente do PHP e o
   token é opcional. O backend expõe endpoints de análise, auditoria e
   notificações.
3. **RAG:** um processo separado lê uma réplica GLPI, seleciona chamados
   solucionados/fechados com solução, transforma texto e grava documentos no
   Chroma. Existe filtro por entidade na função de busca; a aplicação desse
   filtro deve sempre usar a entidade obtida de contexto autorizado, nunca uma
   escolha livre do cliente.

O provedor, a região de processamento, os operadores/suboperadores, os
contratos aplicáveis e os fluxos de rede implantados precisam ser confirmados
no ambiente real. Não foi possível inferi-los apenas pelo repositório.

## 4. Controles mínimos propostos

### Acesso e segregação

- Manter o controle de acesso ao chamado no GLPI e aplicar autorização também
  aos endpoints do backend. Antes de disponibilizar `/audit`,
  `/notifications` ou ações relacionadas, exigir autenticação e autorização
  por função; não confiar apenas no fato de o endpoint não estar na interface.
- Restringir consultas e resultados RAG às entidades e permissões efetivas do
  usuário; testar explicitamente cenários multi-entidade.
- Separar permissões de operador, gestor, administrador e auditor. Conceder
  contas de serviço somente leitura no GLPI quando a função exigir leitura.
- Restringir rede, volumes, arquivos SQLite/Chroma, backups e credenciais a
  operadores autorizados. Usar TLS entre componentes fora de uma rede local
  confiável.

### Minimização e uso de IA

- Enviar somente os campos necessários à finalidade autorizada.
- Antes de indexar ou enviar texto livre a um serviço externo, remover ou
  mascarar identificadores e segredos que não sejam necessários. A regra deve
  ser testada com dados representativos e ter tratamento definido para casos
  em que a remoção não seja confiável.
- Não usar dados de chamados para treinamento de modelos ou finalidade
  secundária sem aprovação, transparência e base legal documentadas.
- Se um provedor externo vier a ser integrado, aprovar previamente região,
  retenção pelo provedor, subprocessadores, uso para treinamento, controles de
  exclusão e contrato de tratamento de dados.
- Manter a revisão humana das sugestões e não executar ações ou publicar
  respostas automaticamente com base apenas na saída do modelo.

### Retenção e descarte

- Definir prazos distintos para CSV/sessão, documentos RAG, watermark,
  decisões operacionais, notificações e trilhas de auditoria.
- Até a aprovação desses prazos, não configurar exclusão automática que possa
  apagar registros necessários; restringir o acesso e não ampliar a retenção
  por conveniência.
- O RAG precisa de processo documentado para refletir correções e exclusões
  feitas no GLPI, inclusive remoção de documentos vetoriais e cópias de backup.
- Toda rotina de descarte deve registrar execução e resultado sem copiar o
  conteúdo eliminado para o próprio log.

### Auditoria, transparência e incidentes

- Registrar acessos administrativos, consultas relevantes, exportações,
  alterações de configuração, decisões humanas e operações de descarte com
  ator, data/hora, ação e justificativa quando apropriado.
- Proteger os registros contra alteração indevida, limitar quem pode consultá-
  los e evitar incluir conteúdo integral do chamado quando metadados bastarem.
- Informar aos usuários internos quais dados são usados, para qual finalidade,
  quais componentes os recebem e como solicitar correção ou revisão.
- Integrar o ResolveAI ao processo institucional de resposta a incidentes:
  contenção, preservação de evidências, avaliação de impacto, escalonamento ao
  encarregado e comunicações exigidas pela organização.

## 5. Lacunas observadas no repositório

- A API FastAPI não mostra autenticação/autorização nas rotas de auditoria e
  notificações; `RESOLVEAI_API_TOKEN` aparece como opcional no plugin GLPI.
- `audit_events.payload` persiste o payload integral da decisão, incluindo
  evidência e outros campos livres recebidos.
- Não há política nem mecanismo de retenção/descarte para SQLite, notificações,
  auditoria ou índice Chroma.
- O pipeline RAG indexa texto de chamados, soluções e acompanhamentos sem
  anonimização visível. O filtro por entidade existe na função de busca, mas
  precisa ser aplicado pela camada que autentica e autoriza cada consulta.
- Não há, no código examinado, fluxo para atender pedidos de acesso, correção
  ou eliminação de dados de ponta a ponta.
- A autenticação, os perfis de auditoria e a segregação de funções não estão
  descritos como controles implementados no backend.
- Não há evidência no repositório sobre localização dos dados, gestão de
  backups, monitoramento de acesso a volumes, avaliação de fornecedor ou
  processo de resposta a incidentes.

As lacunas acima são observações do código e da documentação disponíveis; a
implantação pode ter controles externos que ainda precisam ser inventariados.

## 6. Papéis de governança propostos

- **Controlador/responsável pelo GLPI:** organização que define finalidades,
  base legal, transparência, retenção e atendimento aos titulares. Confirmar a
  entidade responsável formalmente.
- **Dono do produto ResolveAI:** aprova finalidade, campos, usuários, critérios
  de qualidade e mudanças de uso.
- **Encarregado e Jurídico/Privacidade:** validam bases legais, avisos,
  avaliação de riscos e resposta a solicitações/incidentes.
- **Segurança da Informação/Operações:** controla identidades, segredos, rede,
  logs, backups, atualizações e resposta técnica.
- **Gestor de chamados:** valida decisões operacionais sugeridas e justifica
  decisões de recorrência ou manutenção.
- **Auditoria interna:** verifica acessos, trilhas, aderência aos prazos e
  eficácia dos controles, sem alterar decisões auditadas.

Uma mesma pessoa pode acumular funções apenas quando a segregação necessária e
os conflitos de interesse tiverem sido avaliados.

## 7. Decisões necessárias antes de produção

| Decisão | Responsável sugerido | Estado |
|---|---|---|
| Identificar controlador, encarregado e dono de cada conjunto de dados | Privacidade/Jurídico e negócio | Pendente |
| Confirmar finalidades, base legal e aviso de privacidade aplicável | Controlador e Privacidade/Jurídico | Pendente |
| Definir prazos de retenção por classe de dado, inclusive auditoria e RAG | Controlador, Jurídico e Segurança | Pendente |
| Definir campos proibidos e regra de mascaramento para texto livre | Segurança, Privacidade e suporte | Pendente |
| Confirmar perfis, autorização por endpoint e isolamento multi-entidade | Dono do produto e Segurança | Pendente |
| Confirmar ambiente, localização, backups, operadores e fornecedores externos | Operações e Privacidade/Jurídico | Pendente |
| Aprovar procedimento de direitos dos titulares e de incidentes | Encarregado e Segurança | Pendente |
| Testar descarte, exclusão no índice RAG e restauração de backup | Operações e auditoria | Pendente |

## 8. Critérios de liberação

Não liberar para produção com dados reais até que os itens pendentes acima
tenham responsáveis e decisões registradas; os endpoints estejam protegidos;
as regras de acesso por chamado/entidade tenham testes; os prazos de retenção e
descarte estejam implementados e verificados; e os processos de transparência,
solicitações e incidentes estejam aprovados pela organização.

## 9. Referências internas

- Integração e requisitos GLPI: [`glpi/plugins/resolveai/README.md`](glpi/plugins/resolveai/README.md)
- Rotas da API: [`backend/app/main.py`](backend/app/main.py)
- Persistência xação e filtro por entidade do RAG: [`src/glpi_rag.py`](src/glpi_rag.py)
- Importação local de CSV: [`src/importacao.py`](src/importacao.py) e
  [`app.py`](app.py)
de auditoria, decisões e notificações:
  [`backend/app/ticket_manager.py`](backend/app/ticket_manager.py)
- Extração, inde