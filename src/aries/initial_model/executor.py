"""Adapter MachineExecutor S29: probe opt-in, tokenização exata, passes reais bloqueados."""

from copy import deepcopy
from pathlib import Path
from typing import Any

from aries.annotation.response_io import no_symlinks
from aries.candidate_provisioning.local import file_digest, runtime_files
from aries.initial_model import transport
from aries.initial_model.control import (
    DECISION,
    MODEL,
    canonical,
    capacity,
    configuration,
    digest,
    require,
    validate_environment,
)
from aries.initial_model.harmony import (
    PROBE_INPUT,
    PROBE_SCHEMA,
    PROBE_TASK,
    probe_response,
    render,
)
from aries.initial_model.profile import artifact_identity
from aries.initial_model.semantics import applicability, selection_readiness
from aries.machine_executor.executor import MachineInferenceRequest, RawMachineResponse


class GptOssExecutor:
    """Port preservado; descritor próprio S29 não se faz passar pelo schema S26."""

    def __init__(
        self,
        artifact: dict[str, Any],
        runtime: Path,
        model: Path,
        runtime_manifest: dict[str, str],
        environment: dict[str, Any],
        inventory: dict[str, Any],
        *,
        confirm_artificial_probe: bool = False,
    ) -> None:
        require(artifact == artifact_identity(), "S29_ARTIFACT_IDENTITY")
        validate_environment(environment)
        require(environment["host_inventory_sha256"] == digest(inventory), "S29_HOST_BINDING")
        require(
            artifact["model"] == MODEL and artifact["runtime_version"] == "b11429",
            "S29_NO_MODEL_RUNTIME_FALLBACK",
        )
        self.artifact = deepcopy(artifact)
        self.runtime, self.model = runtime.absolute(), model.absolute()
        self.runtime_manifest = deepcopy(runtime_manifest)
        self.environment, self.inventory = deepcopy(environment), deepcopy(inventory)
        self.confirm = confirm_artificial_probe

    def describe(self) -> dict[str, Any]:
        return {
            "schema_version": "s29-initial-model-descriptor-v2",
            **selection_readiness(),
            "resource_applicability": applicability(configuration()),
            "model": MODEL,
            "selection_basis": DECISION,
            "s28_participant": False,
            "artifact": deepcopy(self.artifact),
            "configuration": configuration(),
            "environment": deepcopy(self.environment),
            "native_grammar": "UNSUPPORTED_IN_THIS_ADAPTER",
            "hard_reasoning_budget": "UNSUPPORTED_IN_THIS_ADAPTER",
            "reasoning_effort": "HARMONY_HEADER_NOT_ENFORCED_TOKEN_BUDGET",
            "real_pass_authorized": False,
        }

    def verify_artifacts(self) -> None:
        no_symlinks(self.model)
        no_symlinks(self.runtime)
        require(
            self.model.stat().st_size == self.artifact["size_bytes"]
            and file_digest(self.model) == self.artifact["sha256"],
            "S29_MODEL_ARTIFACT_CHANGED",
        )
        require(
            digest(self.runtime_manifest) == self.artifact["runtime_tree_sha256"]
            and runtime_files(self.runtime) == self.runtime_manifest,
            "S29_RUNTIME_CHANGED",
        )

    def preflight(self) -> dict[str, Any]:
        result = capacity(self.inventory, self.artifact["size_bytes"])
        if result["status"] != "BLOCKED_CAPACITY":
            self.verify_artifacts()
            result["status"] = "ARTIFACTS_VERIFIED_PROBE_REQUIRED"
        return result

    def probe_request(self) -> MachineInferenceRequest:
        return MachineInferenceRequest(
            "S29_ARTIFICIAL_PREFLIGHT_ONLY",
            "s29-transport-probe-v1",
            deepcopy(PROBE_INPUT),
            digest(PROBE_INPUT),
            render(PROBE_TASK, PROBE_INPUT, PROBE_SCHEMA),
            configuration(),
            {"descriptor_sha256": digest(self.describe())},
            11,
            0,
        )

    def infer(self, request: MachineInferenceRequest) -> RawMachineResponse:
        require(self.confirm is True, "S29_EXPLICIT_PROBE_OPTIN_REQUIRED")
        require(request == self.probe_request(), "S29_REAL_PASSES_NOT_AUTHORIZED")
        require(
            self.preflight()["status"] == "ARTIFACTS_VERIFIED_PROBE_REQUIRED",
            "S29_CAPACITY_BLOCKED",
        )
        value, observation = transport.run(
            self.runtime, self.model, request.prompt, configuration()
        )
        require(isinstance(value, dict), "S29_PROBE_RESULT")
        assert isinstance(value, dict)
        probe_response(value)
        return RawMachineResponse(
            canonical(value).decode(),
            {
                "schema_version": "s29-artificial-probe-provenance-v2",
                "status": "PASS",
                "descriptor_sha256": digest(self.describe()),
                "configuration_sha256": digest(configuration()),
                "prompt_sha256": digest(request.prompt),
                "input_sha256": request.input_sha256,
                "schema_sha256": digest(PROBE_SCHEMA),
                "model_sha256": self.artifact["sha256"],
                "runtime_tree_sha256": self.artifact["runtime_tree_sha256"],
                "environment_sha256": digest(self.environment),
                "final_sha256": digest(value),
                **observation,
                "scientific_evaluation": False,
                "s21_access": False,
            },
        )

    def count_tokens(self, prompt: str) -> int:
        # Vocab-only path loads no tensor weights. Does not call infer/preflight.
        self.verify_artifacts()
        count, _ = transport.run(self.runtime, self.model, prompt, configuration(), tokenize=True)
        require(type(count) is int and count > 0, "S29_EXACT_TOKENIZER_REQUIRED")
        assert isinstance(count, int)
        return count
