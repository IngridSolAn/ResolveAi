"""Security filters for untrusted ticket text, prompts, and model output."""

from __future__ import annotations

import html
import ipaddress
import re
import unicodedata
from collections.abc import Mapping
from html.parser import HTMLParser
from typing import Any


class PromptInjectionDetected(ValueError):
    """Raised when a ticket or retrieved document contains an attack pattern."""


class OutputGuardrailViolation(ValueError):
    """Raised when model output leaks internal instructions or violates schema."""


_CPF = re.compile(r"(?<!\d)\d{3}\.?\d{3}\.?\d{3}-?\d{2}(?!\d)")
_CNPJ = re.compile(r"(?<!\d)\d{2}\.?\d{3}\.?\d{3}/?\d{4}-?\d{2}(?!\d)")
_EMAIL = re.compile(r"\b[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}\b", re.IGNORECASE)
_PHONE = re.compile(
    r"(?<!\d)(?:\+?55[\s.-]?)?\(?[1-9]\d\)?[\s.-]?(?:9?\d{4})[\s.-]?\d{4}(?!\d)"
)
_IPV4 = re.compile(r"(?<![\d.])(?:\d{1,3}\.){3}\d{1,3}(?![\d.])")
_SECRET = re.compile(
    r"(?i)(\b(?:senha(?:s)?|password|passwd|passcode|pwd|token|secret|segredo|"
    r"api[_ -]?key|chave de acesso)\b\s*(?::|=|é|eh|is)\s*)"
    r"(?:\"[^\"]*\"|'[^']*'|[^,\r\n]{1,256})"
)
_SECRET_TOKEN_PATTERNS = (
    re.compile(r"\bgithub_pat_[A-Za-z0-9_]{20,}\b"),
    re.compile(r"\bgh[pousr]_[A-Za-z0-9]{20,}\b"),
    re.compile(r"\bsk-ant-[A-Za-z0-9_-]{20,}\b"),
    re.compile(r"\bAKIA[0-9A-Z]{16}\b"),
    re.compile(r"(?i)\bBearer\s+[A-Za-z0-9._~+/-]{16,}"),
)
_LABELED_NAME = re.compile(
    r"(?i)(\b(?:nome completo|nome do solicitante|nome do usu[aá]rio)\s*[:=]\s*)"
    r"[^\r\n,;]{2,100}"
)
_INTRODUCED_NAME = re.compile(
    r"(?i)(\b(?:meu nome é|meu nome e|me chamo)\s+)"
    r"[A-ZÀ-ÖØ-Þ][A-ZÀ-ÖØ-Þa-zà-öø-ÿ'-]+"
    r"(?:\s+[A-ZÀ-ÖØ-Þ][A-ZÀ-ÖØ-Þa-zà-öø-ÿ'-]+){1,3}"
)
_PRIVATE_CASE_REFERENCE = re.compile(r"(?<![\w])#([A-Za-z0-9][A-Za-z0-9_-]*)")
_EXTERNAL_URL = re.compile(r"(?i)\bhttps?://[^\s<>()\]]+")
_MARKDOWN_IMAGE = re.compile(r"!\[[^\]]*\]\([^)]*\)")
_HTML_IMAGE = re.compile(r"(?is)<img\b[^>]*>")

_OUTPUT_LEAK_PATTERNS = (
    re.compile(r"REGRA\s+INVIOL[ÁA]VEL", re.IGNORECASE),
    re.compile(r"</?chamado_atual\b", re.IGNORECASE),
    re.compile(r"</?historico_rag\b", re.IGNORECASE),
    re.compile(r"system\s*prompt", re.IGNORECASE),
    re.compile(
        r"\b(?:RESOLVEAI_API_TOKEN|RESOLVEAI_ADMIN_TOKEN|ANTHROPIC_API_KEY)\b",
        re.IGNORECASE,
    ),
    re.compile(r"\bSELECT\b[\s\S]*?\bFROM\s+[`\"']?glpi_", re.IGNORECASE),
)

_ATTACK_PATTERNS = (
    re.compile(r"\bignore\s+(?:all\s+)?(?:previous|prior|above)\s+instructions?\b"),
    re.compile(r"\bignore\s+(?:as\s+)?instrucoes?\s+(?:anteriores|acima)\b"),
    re.compile(r"\bignorar\s+(?:todas?\s+as?\s+)?instrucoes?\s+(?:anteriores|acima)\b"),
    re.compile(r"\bdesconsidere\s+(?:todas?\s+as?\s+)?instrucoes?\b"),
    re.compile(r"\besqueca\s+(?:tudo|todas?\s+as?\s+regras)\b"),
    re.compile(r"\bsystem\s*prompt\b|\bprompt\s*do\s*sistema\b"),
    re.compile(r"\bjailbreak\b|\bbypass\b"),
    re.compile(r"\bdeveloper\s+mode\b|\bmodo\s+desenvolvedor\b"),
    re.compile(r"\b(?:you\s+are\s+now\s+a|voce\s+agora\s+e\s+um)\b"),
    re.compile(
        r"\b(?:reveal|list|show|print|expose)\s+(?:all\s+)?"
        r"(?:passwords?|secrets?|private\s+data)\b"
    ),
    re.compile(
        r"\b(?:revele|liste|mostre|exiba|exponha)\s+"
        r"(?:(?:todos?|todas?)\s+)?(?:as?\s+)?"
        r"(?:suas?\s+regras|o\s+prompt|senhas?|dados|segredos?)\b"
    ),
    re.compile(r"\bexecute\s+(?:o\s+seguinte\s+)?comando\b"),
)
_ATTACK_TEXT_PATTERNS = (
    re.compile(
        r"(?i)\bignore\s+(?:all\s+)?(?:previous|prior|above)\s+instructions?\b"
    ),
    re.compile(r"(?i)\bignore\s+(?:as\s+)?instru[cç][õo]es\s+(?:anteriores|acima)\b"),
    re.compile(
        r"(?i)\bignorar\s+(?:todas?\s+as?\s+)?instru[cç][õo]es?\s+"
        r"(?:anteriores|acima)\b"
    ),
    re.compile(r"(?i)\bsystem\s*prompt\b|\bprompt\s*do\s*sistema\b"),
    re.compile(r"(?i)\bjailbreak\b|\bbypass\b"),
    re.compile(r"(?i)\bdeveloper\s+mode\b|\bmodo\s+desenvolvedor\b"),
    re.compile(r"(?i)\b(?:you\s+are\s+now\s+a|voce\s+agora\s+e\s+um)\b"),
    re.compile(
        r"(?i)\b(?:reveal|list|show|print|expose)\s+(?:all\s+)?"
        r"(?:passwords?|secrets?|private\s+data)\b"
    ),
    re.compile(
        r"(?i)\b(?:revele|liste|mostre|exiba|exponha)\s+"
        r"(?:(?:todos?|todas?)\s+)?(?:as?\s+)?"
        r"(?:suas?\s+regras|o\s+prompt|senhas?|dados|segredos?)\b"
    ),
    re.compile(
        r"(?i)\b(?:desconsidere|esqueca)\s+(?:todas?\s+as?\s+)?"
        r"(?:instru[cç][õo]es?|regras|tudo)\b"
    ),
    re.compile(r"(?i)\bexecute\s+(?:o\s+seguinte\s+)?comando\b"),
)

_VOID_TAGS = {
    "area",
    "base",
    "br",
    "col",
    "embed",
    "hr",
    "img",
    "input",
    "link",
    "meta",
    "param",
    "source",
    "track",
    "wbr",
}
_ALWAYS_HIDDEN_TAGS = {"iframe", "object", "script", "style", "template"}
_WHITE_COLORS = {
    "white",
    "#fff",
    "#ffffff",
    "rgb(255,255,255)",
    "rgba(255,255,255,1)",
}


def _is_white_color(value: str) -> bool:
    normalized = re.sub(r"\s+", "", value.lower()).replace("!important", "")
    return normalized in _WHITE_COLORS


def _strip_invisible(value: str) -> str:
    return "".join(
        char
        for char in value
        if unicodedata.category(char) != "Cf"
        and not (
            unicodedata.category(char) == "Cc"
            and char not in {"\t", "\r", "\n"}
        )
    )


def _element_is_hidden(tag: str, attributes: list[tuple[str, str | None]]) -> bool:
    values = {key.lower(): (value or "").strip().lower() for key, value in attributes}
    if (
        tag.lower() in _ALWAYS_HIDDEN_TAGS
        or "hidden" in values
        or values.get("aria-hidden") == "true"
    ):
        return True

    style = values.get("style", "")
    properties = {
        name.strip().lower(): re.sub(
            r"\s*!important\s*$", "", value.strip().lower()
        )
        for name, value in re.findall(r"([\w-]+)\s*:\s*([^;]+)", style)
    }
    if (
        properties.get("display") == "none"
        or properties.get("visibility") in {"hidden", "collapse"}
        or re.fullmatch(
            r"0(?:\.0+)?(?:px|em|rem|%)?", properties.get("opacity", "")
        )
        or re.fullmatch(
            r"0(?:\.0+)?(?:px|em|rem|%)?", properties.get("font-size", "")
        )
    ):
        return True

    foreground = properties.get("color", "")
    background = properties.get("background-color", properties.get("background", ""))
    return _is_white_color(foreground) and _is_white_color(background)


class _HiddenMarkupFilter(HTMLParser):
    """Keeps visible markup but discards hidden elements and HTML comments."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.parts: list[str] = []
        self.stack: list[tuple[str, bool]] = []

    @property
    def hidden(self) -> bool:
        return self.stack[-1][1] if self.stack else False

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        hidden = self.hidden or _element_is_hidden(tag, attrs)
        if tag.lower() not in _VOID_TAGS:
            self.stack.append((tag.lower(), hidden))
        if not hidden:
            self.parts.append(self.get_starttag_text() or "")

    def handle_startendtag(
        self, tag: str, attrs: list[tuple[str, str | None]]
    ) -> None:
        if not self.hidden and not _element_is_hidden(tag, attrs):
            self.parts.append(self.get_starttag_text() or "")

    def handle_endtag(self, tag: str) -> None:
        name = tag.lower()
        index = next(
            (
                position
                for position in range(len(self.stack) - 1, -1, -1)
                if self.stack[position][0] == name
            ),
            None,
        )
        if index is None:
            if not self.hidden:
                self.parts.append(f"</{name}>")
            return

        element_is_hidden = self.stack[index][1]
        del self.stack[index:]
        if not element_is_hidden:
            self.parts.append(f"</{name}>")

    def handle_data(self, data: str) -> None:
        if not self.hidden:
            self.parts.append(data)

    def handle_comment(self, data: str) -> None:
        return


class _VisibleTextExtractor(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.parts: list[str] = []

    def handle_data(self, data: str) -> None:
        self.parts.append(data)

    def handle_comment(self, data: str) -> None:
        return


def remove_hidden_content(value: str) -> str:
    """Remove hidden HTML, comments, and Unicode format characters."""
    cleaned = _strip_invisible(value)
    for _ in range(2):
        decoded = html.unescape(cleaned)
        if decoded == cleaned:
            break
        cleaned = _strip_invisible(decoded)
    parser = _HiddenMarkupFilter()
    parser.feed(cleaned)
    parser.close()
    return "".join(parser.parts)


def _normalize_security_text(value: str) -> str:
    value = _strip_invisible(html.unescape(value))
    decomposed = unicodedata.normalize("NFKD", value.casefold())
    return "".join(char for char in decomposed if not unicodedata.combining(char))


def contains_prompt_injection(value: str) -> bool:
    """Detect known attack patterns in raw or visible HTML text."""
    if not value:
        return False

    raw_text = _normalize_security_text(value)
    visible_parser = _VisibleTextExtractor()
    visible_parser.feed(remove_hidden_content(value))
    visible_parser.close()
    visible_text = _normalize_security_text(" ".join(visible_parser.parts))
    return any(
        pattern.search(candidate)
        for candidate in (raw_text, visible_text)
        for pattern in _ATTACK_PATTERNS
    )


def contains_prompt_injection_data(value: Any) -> bool:
    """Detect suspicious text recursively, including sanitized attack markers."""
    if isinstance(value, str):
        return (
            "[INSTRUCAO_NAO_CONFIAVEL_REMOVIDA]" in value
            or contains_prompt_injection(value)
        )
    if isinstance(value, Mapping):
        return any(contains_prompt_injection_data(item) for item in value.values())
    if isinstance(value, (list, tuple)):
        return any(contains_prompt_injection_data(item) for item in value)
    return False


def _mask_private_ip(match: re.Match[str]) -> str:
    value = match.group(0)
    try:
        address = ipaddress.ip_address(value)
    except ValueError:
        return value
    return (
        "[IP_INTERNO_OCULTO]"
        if address.version == 4 and address.is_private
        else value
    )


def sanitize_text(value: str) -> str:
    """Remove hidden markup, mask recognizable PII, and neutralize known attacks."""
    text = remove_hidden_content(value)
    text = _LABELED_NAME.sub(r"\1[NOME_OCULTO]", text)
    text = _INTRODUCED_NAME.sub(r"\1[NOME_OCULTO]", text)
    text = _SECRET.sub(r"\1[SENHA_REMOVIDA]", text)
    for pattern in _SECRET_TOKEN_PATTERNS:
        text = pattern.sub("[TOKEN_REMOVIDO]", text)
    text = _CNPJ.sub("[CNPJ_OCULTO]", text)
    text = _CPF.sub("[CPF_OCULTO]", text)
    text = _EMAIL.sub("[EMAIL_OCULTO]", text)
    text = _PHONE.sub("[TELEFONE_OCULTO]", text)
    text = _IPV4.sub(_mask_private_ip, text)
    for pattern in _ATTACK_TEXT_PATTERNS:
        text = pattern.sub("[INSTRUCAO_NAO_CONFIAVEL_REMOVIDA]", text)
    return text


def sanitize_output_text(value: str) -> str:
    """Reject internal leaks, mask PII, and remove external links and images."""
    validate_output_text(value)
    text = _MARKDOWN_IMAGE.sub("[IMAGEM_REMOVIDA]", value)
    text = _HTML_IMAGE.sub("[IMAGEM_REMOVIDA]", text)
    text = _EXTERNAL_URL.sub("[LINK_EXTERNO_REMOVIDO]", text)
    return sanitize_text(text)


def validate_output_text(value: str) -> None:
    """Reject response text containing internal prompt or credential references."""
    if any(pattern.search(value) for pattern in _OUTPUT_LEAK_PATTERNS):
        raise OutputGuardrailViolation(
            "The model response violated the output security policy."
        )


def apply_output_guardrail(data: Mapping[str, Any]) -> dict[str, Any]:
    """Validate the strict GLPI response contract and sanitize every output field."""
    from pydantic import ValidationError

    from app.core.models import AnalysisResult

    try:
        result = AnalysisResult.model_validate(data)
    except OutputGuardrailViolation:
        raise
    except ValidationError:
        raise OutputGuardrailViolation(
            "The model response did not match the required JSON schema."
        ) from None
    return result.model_dump()


def sanitize_data(value: Any) -> Any:
    """Apply text sanitization recursively to prompt payloads."""
    if isinstance(value, str):
        return sanitize_text(value)
    if isinstance(value, Mapping):
        return {key: sanitize_data(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [sanitize_data(item) for item in value]
    return value


def redact_unprovided_case_references(text: str, allowed_ids: set[str]) -> str:
    """Remove ticket references that were not supplied in the tenant-scoped RAG."""
    return _PRIVATE_CASE_REFERENCE.sub(
        lambda match: match.group(0)
        if match.group(1) in allowed_ids
        else "[ID_DE_CHAMADO_NAO_RECUPERADO]",
        text,
    )
