"""S24: apresentação prospectiva; nunca seleciona, anota ou autoriza uso humano."""

from copy import deepcopy
from typing import Any, Sequence

from aries.annotation.checkpoint import Context, IntegrationError, seal, validate_checkpoint
from aries.annotation.review import REVIEWERS
from aries.classification.contracts import object_fields
from aries.preprocessing.contracts import fingerprint

ORDER_VERSION = "reviewer-presentation-sha256-v1"
SEED = "aries-calibration-presentation-v1"
PACKAGE_SCHEMA = "calibration-annotation-package-v2"
PLAN_SCHEMA = "reviewer-presentation-plan-v1"
RATIONALE = (
    "O checkpoint é rejeitado para liberação humana nesta configuração porque os "
    "pacotes Reviewer A e Reviewer B preservam a mesma ordem estruturada herdada da "
    "seleção S21. Antes do primeiro uso humano, devem ser geradas ordens de apresentação "
    "determinísticas, reproduzíveis e distintas por reviewer, preservando integralmente "
    "membership, conteúdo, identidade, direitos, mapping, protocolo e lineage. A alteração "
    "é prospectiva e busca reduzir risco de efeitos de sequência e exposição indireta da "
    "estrutura amostral. Nenhuma anotação humana ocorreu sob a configuração rejeitada."
)
GOVERNANCE = {
    "policy_version": "preannotation-human-governance-s24-v1",
    "status": "PENDING HUMAN CONFIRMATION",
    "reviewer_slots": ["A", "B"],
    "pending_confirmations": [
        "REVIEWER_B_OPERATIONAL_IDENTITY",
        "INDEPENDENT_FIRST_PASS",
        "NO_SHARED_ANSWERS_OR_CASE_DISCUSSION_BEFORE_INDIVIDUAL_CLOSURE",
        "NO_LLM_CLASSIFIER_PREDICTION_OR_AUTOMATIC_ASSISTANCE",
        "SAME_ORIENTATION_COMPLETED_WITHOUT_S21_TRAINING_EXAMPLES",
        "TECHNICAL_ENGLISH_COMPREHENSION",
        "PRIVATE_SEPARATE_DELIVERY_AND_RESPONSES",
        "TEAM_MEMBERSHIP_AND_INSTITUTIONAL_ETHICS_IF_APPLICABLE",
    ],
    "institutional_acl": "NOT IMPLEMENTED",
    "institutional_ethics_decision": "NOT DETERMINED BY SOFTWARE",
    "absolute_blinding": "NOT GUARANTEED",
}


def presentation_order(example_ids: Sequence[str], slot: str) -> list[str]:
    if slot not in {"A", "B"} or len(set(example_ids)) != len(example_ids):
        raise IntegrationError("PRESENTATION_INPUT_INVALID")
    return sorted(
        example_ids, key=lambda value: (fingerprint([ORDER_VERSION, SEED, slot, value]), value)
    )


def predecessor(rejected: object, context: Context) -> dict[str, Any]:
    gate = validate_checkpoint(rejected, context)
    if gate["status"] != "REJECTED" or gate["decision"]["rationale"] != RATIONALE:
        raise IntegrationError("S23_RELEASE_REJECTION_REQUIRED")
    return {
        "pending_checkpoint_sha256": gate["decision"]["pending_checkpoint_sha256"],
        "rejected_checkpoint_sha256": gate["checkpoint_sha256"],
        "scope": "S22_CONFIGURATION_HUMAN_RELEASE_ONLY",
        "decision": gate["decision"],
    }


def build(context: Context, rejected: object) -> tuple[dict[str, Any], dict[str, Any]]:
    context.binding()  # Revalida S22, S21, direitos e evidências antes da projeção.
    predecessor(rejected, context)
    canonical = [row["example_id"] for row in context.mapping["items"]]
    orders = {reviewer: presentation_order(canonical, reviewer[-1]) for reviewer in REVIEWERS}
    if orders["reviewer-A"] == orders["reviewer-B"]:
        raise IntegrationError("IDENTICAL_REVIEWER_ORDERS")
    packages = {}
    for reviewer in REVIEWERS:
        original = context.packages[reviewer]
        by_id = {item["example_id"]: item for item in original["items"]}
        payload = {k: deepcopy(v) for k, v in original.items() if k != "package_sha256"}
        payload["schema_version"] = PACKAGE_SCHEMA
        payload["items"] = [deepcopy(by_id[key]) for key in orders[reviewer]]
        packages[reviewer] = seal(payload, "package_sha256")
    plan = seal(
        {
            "schema_version": PLAN_SCHEMA,
            "selection_sha256": context.selection["manifest_sha256"],
            "mapping_sha256": context.mapping["manifest_sha256"],
            "presentation_order_version": ORDER_VERSION,
            "presentation_seed": SEED,
            # Lista S21 preservada no mapping; hash da lista canônica vincula o membership.
            "canonical_s21_membership_sha256": fingerprint(canonical),
            "ordered_example_ids": orders,
            "package_sha256": {r: packages[r]["package_sha256"] for r in REVIEWERS},
        },
        "plan_sha256",
    )
    return plan, packages


def verify(plan: object, packages: object, context: Context, rejected: object) -> dict[str, Any]:
    """Independente de build/presentation_order: confere permutation/adjacências e projeção."""
    binding = context.binding()
    previous = predecessor(rejected, context)
    data = object_fields(
        plan,
        {
            "schema_version",
            "selection_sha256",
            "mapping_sha256",
            "presentation_order_version",
            "presentation_seed",
            "canonical_s21_membership_sha256",
            "ordered_example_ids",
            "package_sha256",
            "plan_sha256",
        },
    )
    canonical = [row["example_id"] for row in context.mapping["items"]]
    expected_constants = {
        "schema_version": PLAN_SCHEMA,
        "selection_sha256": binding["selection_sha256"],
        "mapping_sha256": binding["mapping_sha256"],
        "presentation_order_version": ORDER_VERSION,
        "presentation_seed": SEED,
        "canonical_s21_membership_sha256": fingerprint(canonical),
    }
    for key, value in expected_constants.items():
        if data[key] != value:
            raise IntegrationError("PRESENTATION_PLAN_MISMATCH")
    if data["plan_sha256"] != fingerprint({k: v for k, v in data.items() if k != "plan_sha256"}):
        raise IntegrationError("PRESENTATION_PLAN_HASH_MISMATCH")
    received = object_fields(packages, set(REVIEWERS))
    orders = object_fields(data["ordered_example_ids"], set(REVIEWERS))
    hashes = object_fields(data["package_sha256"], set(REVIEWERS))
    for reviewer in REVIEWERS:
        order = orders[reviewer]
        if (
            not isinstance(order, list)
            or any(not isinstance(x, str) for x in order)
            or len(order) != 60
            or len(set(order)) != 60
            or set(order) != set(canonical)
        ):
            raise IntegrationError("PRESENTATION_MEMBERSHIP_MISMATCH")
        # Não usa a função de ordenação do builder; prova monotonicidade estrita.
        keys = [
            (
                fingerprint(
                    [
                        "reviewer-presentation-sha256-v1",
                        "aries-calibration-presentation-v1",
                        reviewer[-1],
                        value,
                    ]
                ),
                value,
            )
            for value in order
        ]
        if any(left >= right for left, right in zip(keys, keys[1:])):
            raise IntegrationError("PRESENTATION_ORDER_MISMATCH")
        original = context.packages[reviewer]
        package = object_fields(received[reviewer], set(original))
        if package["schema_version"] != PACKAGE_SCHEMA:
            raise IntegrationError("PRESENTATION_PACKAGE_SCHEMA")
        for key, value in original.items():
            if key not in {"schema_version", "items", "package_sha256"} and fingerprint(
                package[key]
            ) != fingerprint(value):
                raise IntegrationError("PRESENTATION_PACKAGE_BINDING")
        rows = package["items"]
        if not isinstance(rows, list) or len(rows) != 60:
            raise IntegrationError("PRESENTATION_MEMBERSHIP_MISMATCH")
        by_id = {row["example_id"]: row for row in original["items"]}
        for key, row in zip(order, rows, strict=True):
            if fingerprint(row) != fingerprint(by_id[key]):
                raise IntegrationError("PRESENTATION_CONTENT_OR_ORDER_MISMATCH")
        checksum = fingerprint({k: v for k, v in package.items() if k != "package_sha256"})
        if package["package_sha256"] != checksum or hashes[reviewer] != checksum:
            raise IntegrationError("PRESENTATION_PACKAGE_HASH_MISMATCH")
    if orders["reviewer-A"] == orders["reviewer-B"]:
        raise IntegrationError("IDENTICAL_REVIEWER_ORDERS")
    return {
        "schema_version": "reviewer-presentation-readiness-v1",
        "status": "PRESENTATION_VERIFIED_LOCALLY",
        "presentation_engineering_readiness": "YES",
        "selected_count": 60,
        "selected_components": 60,
        "reviewer_counts": {"A": 60, "B": 60},
        "same_membership": True,
        "same_projected_content": True,
        "distinct_orders": True,
        "rights_and_lineage_verified": True,
        "selection_metadata_not_exposed": True,
        "selection_sha256": binding["selection_sha256"],
        "mapping_sha256": binding["mapping_sha256"],
        "plan_sha256": data["plan_sha256"],
        "package_sha256": dict(hashes),
        "source_margins": context.selection["achieved_source_margins"],
        "acquisition_stratum_margins": context.selection["achieved_acquisition_stratum_margins"],
        "s23_predecessor": previous,
        "human_governance": "PENDING HUMAN CONFIRMATION",
        "human_checkpoint": "PENDING",
        "ready_for_human_annotation": "NO",
        "human_annotation": "NOT PERFORMED",
        "imported_human_responses": "NONE",
        "agreement": "NOT CALCULATED",
        "consensus": "NOT PERFORMED",
        "scientific_evaluation": "NOT PERFORMED",
        "gold_splits_freeze": "NOT CREATED",
        "label_guide": "READY FOR CALIBRATION / NOT FROZEN",
        "s19_verdict": context.lineage["s19_verdict"],
    }


def pending_checkpoint(
    plan: object, packages: object, context: Context, rejected: object
) -> dict[str, Any]:
    report = verify(plan, packages, context, rejected)
    binding = {
        key: report[key]
        for key in (
            "selection_sha256",
            "mapping_sha256",
            "plan_sha256",
            "package_sha256",
            "s23_predecessor",
        )
    }
    binding.update(
        {
            "s22": context.binding(),
            "presentation_order_version": ORDER_VERSION,
            "presentation_seed": SEED,
            "human_governance": deepcopy(GOVERNANCE),
        }
    )
    return seal(
        {
            "schema_version": "preannotation-human-checkpoint-v2",
            "binding": binding,
            "status": "PENDING",
            "decision": None,
        },
        "checkpoint_sha256",
    )


def dossier(plan: object, packages: object, context: Context, rejected: object) -> dict[str, Any]:
    report = verify(plan, packages, context, rejected)
    return {
        "schema_version": "reviewer-presentation-dossier-v1",
        "facts": report,
        "human_governance": deepcopy(GOVERNANCE),
        "visible_fields": list(context.packages["reviewer-A"]["items"][0]),
        "contextual_clues": "TITLE_TEXT_ATTRIBUTION_REFERENCE_MAY_REVEAL_EDITORIAL_CONTEXT",
        "ready_for_human_annotation": "NO",
    }
