<?php

include('../../../inc/includes.php');
require_once __DIR__ . '/../inc/backend.php';

resolveai_require_technician();

if (($_SERVER['REQUEST_METHOD'] ?? '') !== 'POST') {
    resolveai_json_response(405, ['error' => 'Use POST.']);
}

if (
    version_compare(GLPI_VERSION, '11.0', '<')
    && !Session::validateCSRF([
        '_glpi_csrf_token' => $_SERVER['HTTP_X_GLPI_CSRF_TOKEN'] ?? null,
    ])
) {
    resolveai_json_response(403, ['error' => 'Token de segurança inválido ou expirado. Recarregue o chamado.']);
}

$input = json_decode((string) file_get_contents('php://input'), true);
if (!is_array($input)) {
    resolveai_json_response(400, ['error' => 'Corpo JSON inválido.']);
}

$ticketId = filter_var($input['ticket_id'] ?? null, FILTER_VALIDATE_INT);
$supportLevel = $input['support_level'] ?? null;
$categoryRecommendation = $input['category_recommendation'] ?? null;
$impact = $input['impact'] ?? null;
$urgency = $input['urgency'] ?? null;

$impactValues = ['Baixo' => 2, 'Medio' => 3, 'Alto' => 4];
$urgencyValues = ['Baixa' => 2, 'Media' => 3, 'Alta' => 4];
$allowedCategories = [
    'Acessos',
    'Dúvidas',
    'Impressora',
    'Software Básico',
    'Hardware',
    'Rede Local',
    'Coletor de Dados',
    'Servidores',
    'Banco de Dados',
    'ERP',
    'Segurança',
];

if (
    !$ticketId
    || $ticketId < 1
    || !in_array($supportLevel, ['N1', 'N2', 'N3'], true)
    || !is_string($impact)
    || !array_key_exists($impact, $impactValues)
    || !is_string($urgency)
    || !array_key_exists($urgency, $urgencyValues)
    || (
        $categoryRecommendation !== null
        && (
            !is_string($categoryRecommendation)
            || !in_array($categoryRecommendation, $allowedCategories, true)
        )
    )
) {
    resolveai_json_response(400, ['error' => 'Dados de triagem inválidos. Refaça a análise.']);
}

$ticket = new Ticket();
if (!$ticket->getFromDB($ticketId) || !$ticket->can($ticketId, UPDATE)) {
    resolveai_json_response(403, ['error' => 'Sem permissão para atualizar este chamado.']);
}
if (!$ticket->canAssign()) {
    resolveai_json_response(403, ['error' => 'Sem permissão para atribuir este chamado.']);
}

$ticketEntity = (int) $ticket->fields['entities_id'];
$group = new Group();
if (!$group->getFromDBByCrit([
    'name' => $supportLevel,
    'entities_id' => $ticketEntity,
])) {
    error_log('[resolveai] Configured support group not found.');
    resolveai_json_response(
        422,
        ['error' => 'O grupo ' . $supportLevel . ' não está configurado para a entidade deste chamado.']
    );
}

$updates = [
    'id' => (int) $ticketId,
    '_groups_id_assign' => [(int) $group->fields['id']],
    'impact' => $impactValues[$impact],
    'urgency' => $urgencyValues[$urgency],
];

$categoryName = null;
if ($categoryRecommendation !== null) {
    $category = new ITILCategory();
    if (!$category->getFromDBByCrit([
        'name' => $categoryRecommendation,
        'entities_id' => $ticketEntity,
    ])) {
        resolveai_json_response(
            422,
            ['error' => 'A categoria sugerida não está cadastrada para a entidade deste chamado; nenhuma alteração foi aplicada.']
        );
    }

    $categoryId = (int) $category->fields['id'];
    if (!$category->can($categoryId, READ)) {
        resolveai_json_response(
            403,
            ['error' => 'A categoria sugerida não está disponível nesta entidade; nenhuma alteração foi aplicada.']
        );
    }

    $updates['itilcategories_id'] = $categoryId;
    $categoryName = (string) (
        $category->fields['completename']
        ?? $category->fields['name']
        ?? $categoryRecommendation
    );
}

if (!$ticket->update($updates)) {
    error_log('[resolveai] GLPI rejected a confirmed ticket triage update.');
    resolveai_json_response(409, ['error' => 'O GLPI não aplicou a triagem. Atualize o chamado e tente novamente.']);
}

if (!$ticket->getFromDB($ticketId)) {
    error_log('[resolveai] Could not reload ticket after confirmed triage update.');
    resolveai_json_response(500, ['error' => 'Triagem aplicada, mas não foi possível confirmar o estado atualizado.']);
}

$priorityName = Ticket::getPriorityName((int) $ticket->fields['priority']);
$categoryDescription = $categoryName === null
    ? 'a categoria atual foi preservada'
    : 'categoria ' . $categoryName;

resolveai_json_response(200, [
    'ok' => true,
    'message' => sprintf(
        'Triagem aplicada: grupo %s, %s, impacto %s, urgência %s e prioridade %s.',
        $supportLevel,
        $categoryDescription,
        $impact,
        $urgency,
        $priorityName
    ) . ' O SLA foi preservado; status, relato, solução, solicitante e fechamento não foram alterados.',
]);
