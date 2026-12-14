# Registro de alterações — 10/12/2026

## Objetivo

Registrar as proteções adicionadas ao backend do ResolveAI para reduzir a
exposição de dados pessoais, mitigar prompt injection e permitir a suspensão
emergencial das análises por IA.

## O que foi implementado

### Proteção dos dados e das entradas

- Criado `backend/app/security.py` para concentrar a limpeza de texto,
  mascaramento de dados reconhecidos, detecção de padrões conhecidos de prompt
  injection e validação da saída da IA.
- Na indexação do GLPI, o conector remove conteúdo HTML oculto, comentários e
  caracteres Unicode invisíveis antes de preparar os documentos para o Chroma.
- Dados pessoais reconhecidos por padrões, como CPF, CNPJ, e-mail, telefone e
  IPv4 privado, são mascarados nos fluxos de indexação, recuperação e análise.
- A análise é bloqueada antes de chamar o modelo quando padrões conhecidos de
  prompt injection aparecem no chamado. Casos recuperados do RAG também são
  verificados.
- O prompt delimita chamado e histórico RAG em tags XML e trata esse conteúdo
  como dado não confiável; o texto é escapado antes de ser incorporado.
- Permanecem os limites da API para título (1.000 caracteres) e descrição
  (50.000 caracteres).

### Validação da saída

- A saída passa por schema estrito compatível com o contrato já consumido pelo
  plugin GLPI.
- O guardrail bloqueia padrões conhecidos de vazamento de instruções internas,
  nomes de variáveis secretas e consultas SQL; mascara dados reconhecidos e
  remove links externos e imagens.
- A resposta mantém os campos esperados pelo GLPI, sem adotar o schema
  alternativo sugerido durante a discussão.
- Erros de análise são registrados sem incluir o texto integral do chamado.

### Kill Switch

- Criado `backend/app/killswitch.py`.
- O bloqueio pode ser ativado pela variável `RESOLVEAI_KILLSWITCH` (`1`,
  `true`, `yes` ou `on`) ou pela presença do arquivo
  `data/KILLSWITCH_ACTIVE`.
- O endpoint `/analyze` verifica o estado antes de executar a análise. Com o
  bloqueio ativo, responde HTTP 503 e não chama a IA.
- Foram adicionadas rotas administrativas, protegidas por
  `RESOLVEAI_ADMIN_TOKEN`:
  - `GET /admin/killswitch`: consulta o estado e sua origem;
  - `POST /admin/killswitch/activate`: ativa o arquivo sentinela;
  - `POST /admin/killswitch/deactivate`: remove o arquivo sentinela.
- Se a variável de ambiente estiver ativa, remover o arquivo não desliga o
  Kill Switch. A rota informa que o bloqueio permanece ativo.
- No container, o diretório de trabalho é `/app` e o volume persistente já
  montado em `/app/data` guarda o arquivo padrão entre reinícios.

## Documentação e testes

- Atualizados `README.md`, `.env.example` e
  `PROTECAO-DADOS-GOVERNANCA.md`.
- Adicionados testes para o Kill Switch, os guardrails de saída, os fluxos de
  análise e a integração com o conector GLPI.
- Última execução do conjunto do backend: **69 testes passaram, 4 foram
  ignorados**. Foi exibido um aviso de depreciação do `TestClient`/Starlette;
  não houve falhas.
- `git diff --check` não apontou problemas de whitespace.

## Limitações e pontos de atenção

- A detecção e a anonimização são heurísticas; padrões não identificam todos
  os nomes, segredos ou dados pessoais e não garantem anonimização completa.
- Documentos existentes no Chroma não são corrigidos automaticamente. Uma
  reindexação controlada é necessária para aplicar as novas regras ao conteúdo
  já persistido.
- O `docker-compose.yml` já continha marcadores de conflito antes deste
  trabalho e não foi alterado. O arquivo sentinela usa o volume existente, mas
  a variável `RESOLVEAI_KILLSWITCH` precisa ser repassada ao ambiente do
  serviço pelo mecanismo de implantação; o `.env` não é passado
  automaticamente pelo Compose sem configuração explícita.
- As alterações estão no worktree local, sem commit ou push. A branch `main`
  estava dois commits atrás de `origin/main` na verificação.

## Arquivos principais

- `backend/app/security.py`
- `backend/app/killswitch.py`
- `backend/app/main.py`
- `backend/app/core/models.py`
- `backend/app/core/service.py`
- `backend/app/connectors/glpi.py`
- `backend/app/knowledge/chroma.py`
- `backend/app/prompts.py`
- `backend/tests/test_privacy.py`
- `backend/tests/test_killswitch.py`
- `backend/tests/test_main.py`


## Registro de alterações — 14/12/2026

### Gestor de chamados com supervisão assistida

- A API passou a receber categoria, impacto, urgência e indicação de escalonamento pelo N1. A resposta inclui nível de suporte N1/N2/N3, categoria recomendada e motivo do encaminhamento.
- O classificador operacional recomenda setor, impacto, urgência, prioridade, nível de suporte e prazo de referência. A prioridade efetiva continua sendo calculada pela matriz do GLPI.
- O plugin do GLPI mostra o encaminhamento e uma prévia de triagem. Após confirmação, o endpoint aplica grupo, categoria, impacto e urgência; preserva o SLA, status, relato, solução, solicitante e fechamento.
- A interface e o prompt descrevem o ResolveAI como copiloto de um gestor sênior. Sugestões baseadas no histórico continuam sujeitas à validação humana.

### Uso do histórico e proteção contra transferência indevida

- Chamados solucionados e fechados seguem sendo recuperados por similaridade dentro da mesma entidade e enviados ao modelo como referências.
- O prompt reforça que localizações e parâmetros de um caso histórico não podem ser tratados como fatos do chamado atual.
- O backend detecta números técnicos presentes nos passos sugeridos que aparecem somente nos casos recuperados. Nessa situação, substitui os passos por verificações observacionais e reduz a confiança para 45%.

### Integração do plugin e conflitos

- O proxy do plugin envia categoria, impacto e urgência atuais ao backend e valida os campos de encaminhamento.
- Foi adicionado o endpoint apply_recommendation.php. Ele exige sessão GLPI, permissão de atualização e de atribuição, valida grupo e categoria na entidade do chamado e aplica a triagem somente após confirmação.
- Os marcadores de conflito foram removidos de docker-compose.yml e do README do plugin, consolidando a documentação do contrato atual.

### Validação realizada

- Suíte do backend: 81 testes passaram em container descartável, com os tokens do ambiente removidos para reproduzir o cenário sem autenticação administrativa.
- node --check passou para o JavaScript. PHP -l passou para insights.php, apply_recommendation.php e feedback.php. git diff --check não apontou problemas de whitespace; apenas avisos de finais de linha.
- GLPI local: plugin ResolveAI ativo na versão 0.3.0, assets JS/CSS servidos com HTTP 200 e backend saudável. A análise do chamado de teste #7 recuperou os casos #1 e #6; a proteção substituiu passos que reutilizavam parâmetros numéricos históricos.
- Nenhuma alteração foi aplicada ao chamado de teste. A interface autenticada não foi validada porque as contas de demonstração não autenticaram e as credenciais temporárias ainda não foram fornecidas.

### Limitações e pendências

- A confirmação exclusiva para supervisores N1/N2/N3 foi solicitada, mas ainda não implementada. No estado registrado, o botão está disponível para analistas da interface central que tenham permissões UPDATE e canAssign no chamado; o endpoint repete essas validações.
- A entidade 0 do banco de teste não possui categorias de suporte cadastradas. Uma recomendação como Rede Local será recusada sem alterar o chamado até que exista uma categoria correspondente.
- Um container antigo resolveai-backend-1 permanece como órfão do Compose na porta 8000; o backend atual está na porta 8002.
