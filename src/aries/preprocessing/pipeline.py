"""Preparação conservadora, sem conhecimento de fonte, inferência ou I/O."""

import platform
import re
import unicodedata
from datetime import datetime, timezone
from html.parser import HTMLParser

from aries.contracts import ContractError, RawDocument
from aries.preprocessing.contracts import PreparedDocument, raw_fingerprint

# Subset deliberado: markup científico/tabelas/scripts permanece literal com warning.
_INLINE = {"b", "strong", "i", "em", "a", "span"}
_BLOCK = {"p", "div", "li", "ul", "ol", "blockquote", "h1", "h2", "h3", "h4", "h5", "h6"}
_MARKUP = re.compile(r"<[!/a-zA-Z]")


class _TextMarkup(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.parts: list[str] = []
        self.stack: list[str] = []
        self.unsupported = False
        self.saw_tag = False

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        self.saw_tag = True
        if tag == "br":
            self.parts.append("\n")
        elif tag in _INLINE | _BLOCK:
            self.stack.append(tag)
            if tag in _BLOCK:
                self.parts.append("\n")
        else:
            self.unsupported = True

    def handle_startendtag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag != "br":
            self.unsupported = True
        self.handle_starttag(tag, attrs)

    def handle_endtag(self, tag: str) -> None:
        if not self.stack or self.stack[-1] != tag:
            self.unsupported = True
        else:
            self.stack.pop()
            if tag in _BLOCK:
                self.parts.append("\n")

    def handle_data(self, data: str) -> None:
        self.parts.append(data)

    def handle_comment(self, data: str) -> None:
        self.unsupported = True

    def handle_decl(self, decl: str) -> None:
        self.unsupported = True

    def handle_pi(self, data: str) -> None:
        self.unsupported = True

    def unknown_decl(self, data: str) -> None:
        self.unsupported = True


def _prepare_text(value: str | None, field: str) -> tuple[str | None, list[str], list[str]]:
    if value is None:
        return None, [], [f"{field}:missing"]
    operations: list[str] = []
    warnings: list[str] = []
    if _MARKUP.search(value):
        parser = _TextMarkup()
        try:
            parser.feed(value)
            parser.close()
        except (AssertionError, ValueError):
            parser.unsupported = True
        if parser.unsupported or parser.stack or not parser.saw_tag:
            warnings.append(f"{field}:markup_preserved")
        else:
            value = "".join(parser.parts)
            operations.append(f"{field}:html_subset_to_text")
    value = unicodedata.normalize("NFC", value)
    value = value.replace("\r\n", "\n").replace("\r", "\n")
    # Não usa NFKC; preserva case/símbolos/acentos/stopwords. Só whitespace é padronizado.
    value = re.sub(r"[^\S\n]+", " ", value)
    value = "\n".join(line.strip(" ") for line in value.split("\n"))
    value = re.sub(r"\n{3,}", "\n\n", value).strip(" \n")
    operations.extend((f"{field}:unicode_nfc", f"{field}:line_endings", f"{field}:whitespace"))
    if not value:
        warnings.append(f"{field}:empty")
    return value, operations, warnings


def _language(value: str | None) -> tuple[str | None, str | None]:
    if value is None:
        return None, "language:unknown"
    # Somente casing de código simples idioma[-região]. Não valida registro ISO/BCP completo.
    match = re.fullmatch(r"([A-Za-z]{2,3})(?:-([A-Za-z]{2}|[0-9]{3}))?", value.strip())
    if not match:
        return value, "language:unmapped"
    language, region = match.groups()
    return language.lower() + (f"-{region.upper()}" if region else ""), None


class Preprocessor:
    """Política fixa e versionada; RawDocument nunca é alterado."""

    version = "preprocessing-v1"
    configuration_version = "preparation-default-v1"

    def prepare(
        self, document: RawDocument, *, created_at: datetime | None = None
    ) -> PreparedDocument:
        if not isinstance(document, RawDocument):
            raise ContractError("document: RawDocument obrigatório")
        text, text_ops, text_warnings = _prepare_text(document.original_text, "text")
        title, title_ops, title_warnings = _prepare_text(document.title, "title")
        language, language_warning = _language(document.language)
        return PreparedDocument(
            source_document_id=document.document_id,
            source_document_version=document.document_version,
            input_sha256=raw_fingerprint(document),
            prepared_text=text,
            normalized_title=title,
            language=language,
            language_original=document.language,
            transformation_version=self.version,
            configuration_version=self.configuration_version,
            created_at=created_at if created_at is not None else datetime.now(timezone.utc),
            operations=tuple(text_ops + title_ops + ["language:declared_metadata"]),
            warnings=tuple(
                text_warnings + title_warnings + ([language_warning] if language_warning else [])
            ),
            runtime_version=f"{platform.python_implementation()} {platform.python_version()}",
            unicode_version=unicodedata.unidata_version,
        )
