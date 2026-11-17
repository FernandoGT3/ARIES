"""Compatibilidade histórica estrita de leitura dos registros A09-P2.

Fica fora de ``extensions/a09_consultative/`` de propósito: aquele pacote integra a
assinatura de software gravada em cada manifesto A09-P2, e uma tabela dentro dele não
poderia conter o hash do próprio arquivo.

Regra: o software corrente é aceito se for **idêntico** ao gravado no manifesto, ou se
cada diferença for exatamente uma troca (hash gravado → hash corrente) aprovada para
**aquele** manifesto. Não há curinga, prefixo nem aceitação de produtor desconhecido.
Novas derivações gravam o software corrente e não constam da tabela, logo continuam
exigindo igualdade exata. Qualquer mudança futura num arquivo assinado volta a bloquear
a reabertura do registro histórico até nova entrada aprovada e testada.
"""

from __future__ import annotations

#: Registro real E23 ``data/a09-p2-derived-e23-20261116-v1`` (produtor ``fb4c603``).
#:
#: - ``demo/s51/presentation.py``: PR #12 (``71dc202``) mudou um comentário e a
#:   constante ``SERVED_CONDITIONS`` (passou a incluir ``C1-v3``). A AST difere só nessa
#:   atribuição; a constante não é lida por nenhum módulo.
#: - ``extensions/a09_consultative/derived.py``: única mudança é consultar esta tabela
#:   na reabertura, em vez da igualdade exata; derivação, contratos e checagens de
#:   recibo, manifesto, registros, índice e contagens ficam iguais.
HISTORICAL_SOFTWARE: dict[str, dict[str, tuple[str, str]]] = {
    "1bdbe09258d5e686be0da25bd68a61bfb7b7036a8756207ca55770f3283e3341": {
        "demo/s51/presentation.py": (
            "aac0da428ec56db3bf65e71e1462f69a5819bcdf71ce41b0c02195c2ea7d7332",
            "ba6f55820433fe3babdb37b73685e2c880626d887e34aa3d178923a4a2aed2ad",
        ),
        "extensions/a09_consultative/derived.py": (
            "4e7a40ea54e5b3d640eda5984ba222e9d467efaf07e5b7e9030d9dc9bdca2a83",
            "34d598a3a15d358a4063e30480660f16fd9ace800f99e20f3539f6db10378635",
        ),
    },
}


def software_compatible(
    manifest_sha256: str, recorded: dict[str, str], current: dict[str, str]
) -> bool:
    """Igualdade exata, ou somente as trocas aprovadas para este manifesto."""
    if recorded == current:
        return True
    allowed = HISTORICAL_SOFTWARE.get(manifest_sha256)
    if allowed is None or set(recorded) != set(current):
        return False
    return all(
        recorded[path] == current[path] or allowed.get(path) == (recorded[path], current[path])
        for path in recorded
    )
