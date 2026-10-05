"""Integração S26 com direitos S22/S25, somente fixtures sintéticas existentes."""

import copy
from dataclasses import replace

import pytest
from test_annotation_packages import context as package_context  # noqa: F401
from test_provisional_labeling import source as machine_source  # noqa: F401

from aries.contracts import ContractError
from aries.machine_executor.executor import check_real_rights
from aries.preprocessing.contracts import fingerprint
from aries.provisional_labeling.contracts import build_request


@pytest.mark.parametrize(
    "permission", ["internal_storage", "internal_display", "annotation_display"]
)
@pytest.mark.parametrize("value", [None, False])
def test_unknown_or_false_rights_block_without_mutating_history(request, permission, value):
    source = request.getfixturevalue("machine_source")
    request = build_request(source, "machine-pass-A")
    check_real_rights(source, request, "machine-pass-A")
    before = fingerprint([source.context.mapping, source.packages, source.context.selection])
    mapping = copy.deepcopy(source.context.mapping)
    mapping["items"][0]["permission"][permission] = value
    corrupt = replace(source, context=replace(source.context, mapping=mapping))
    with pytest.raises(ContractError):
        check_real_rights(corrupt, request, "machine-pass-A")
    assert before == fingerprint(
        [source.context.mapping, source.packages, source.context.selection]
    )
