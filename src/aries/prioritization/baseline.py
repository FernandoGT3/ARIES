"""Composição da política com os contratos de evidência existentes."""

from aries.classification.contracts import ClassificationResult, PreparedReference
from aries.contracts import ContractError
from aries.extraction.contracts import ExtractionResult
from aries.preprocessing import PreparedDocument
from aries.prioritization.contracts import PriorityAssessment
from aries.prioritization.policy import METHOD, VERSION, decide
from aries.summarization.contracts import SummaryResult


class ConservativePrioritizer:
    method = METHOD
    version = VERSION

    def assess(
        self,
        document: PreparedDocument,
        classification: ClassificationResult,
        extraction: ExtractionResult,
        summary: SummaryResult,
        *,
        authorized: bool,
    ) -> PriorityAssessment:
        if authorized is not True:
            raise ContractError("priority: direitos insuficientes")
        summary.validate(document, classification, extraction, authorized=True)
        result = PriorityAssessment(
            PreparedReference.of(document),
            classification.result_sha256,
            extraction.to_mapping()["result_sha256"],
            summary.to_mapping()["result_sha256"],
            decide(extraction),
        )
        result.validate(document, classification, extraction, summary, authorized=True)
        return result
