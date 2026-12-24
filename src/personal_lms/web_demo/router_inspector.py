"""Interactive inspector over the real PersonalLMS DeterministicRouter policy engine.

Registers strictly offline synthetic provider capability profiles (zero network I/O)
so visitors can test Tier 0 -> Tier 1 Local -> Tier 2 Hosted routing, privacy
ceilings (``restricted_local_only`` fail-closed), and budget/approval gates live.
"""

from __future__ import annotations

from decimal import Decimal
from typing import Any

from personal_lms.domain.budgets import BudgetPolicy
from personal_lms.domain.enums import CostClass, LatencyClass
from personal_lms.domain.models import ModelCapabilityProfile, ModelRequest, ModelResult
from personal_lms.domain.privacy import PrivacyClassification
from personal_lms.policies.errors import RoutingError
from personal_lms.policies.router import DeterministicRouter
from personal_lms.providers.registry import ProviderRegistry


class _SyntheticDemoProvider:
    """Offline capability stub for routing inspection; never executes network calls."""

    def __init__(
        self,
        provider_id: str,
        *,
        is_local: bool,
        profiles: tuple[ModelCapabilityProfile, ...],
    ) -> None:
        self._provider_id = provider_id
        self._is_local = is_local
        self._profiles = profiles

    @property
    def provider_id(self) -> str:
        return self._provider_id

    @property
    def is_local(self) -> bool:
        return self._is_local

    @property
    def capability_profiles(self) -> tuple[ModelCapabilityProfile, ...]:
        return self._profiles

    async def generate(self, request: ModelRequest) -> ModelResult:  # pragma: no cover
        raise RuntimeError("Synthetic routing inspector never invokes live model generation.")


def _build_registry(*, include_local: bool, include_hosted: bool) -> ProviderRegistry:
    registry = ProviderRegistry()
    if include_local:
        registry.register(
            _SyntheticDemoProvider(
                "local-ollama-synthetic",
                is_local=True,
                profiles=(
                    ModelCapabilityProfile(
                        profile_id="local_general_8b",
                        supports_reasoning=False,
                        supports_vision=False,
                        supports_structured_output=True,
                        max_context_tokens=16_384,
                        is_local=True,
                        max_privacy_classification=PrivacyClassification.RESTRICTED_LOCAL_ONLY,
                        latency_class=LatencyClass.INTERACTIVE,
                        cost_class=CostClass.FREE,
                    ),
                    ModelCapabilityProfile(
                        profile_id="local_reasoning_14b",
                        supports_reasoning=True,
                        supports_vision=False,
                        supports_structured_output=True,
                        max_context_tokens=32_768,
                        is_local=True,
                        max_privacy_classification=PrivacyClassification.RESTRICTED_LOCAL_ONLY,
                        latency_class=LatencyClass.STANDARD,
                        cost_class=CostClass.FREE,
                    ),
                ),
            )
        )
    if include_hosted:
        registry.register(
            _SyntheticDemoProvider(
                "hosted-frontier-synthetic",
                is_local=False,
                profiles=(
                    ModelCapabilityProfile(
                        profile_id="hosted_frontier_reasoning",
                        supports_reasoning=True,
                        supports_vision=True,
                        supports_structured_output=True,
                        max_context_tokens=128_000,
                        is_local=False,
                        max_privacy_classification=PrivacyClassification.INTERNAL,
                        latency_class=LatencyClass.STANDARD,
                        cost_class=CostClass.HIGH,
                    ),
                ),
            )
        )
    return registry


def evaluate_route_policy(
    *,
    privacy_classification: str,
    deterministic_capable: bool,
    requires_reasoning: bool,
    requires_vision: bool,
    local_provider_available: bool,
    hosted_provider_available: bool,
    daily_limit_usd: str,
    auto_call_limit_usd: str,
    local_only: bool,
) -> dict[str, Any]:
    """Run ``DeterministicRouter.route()`` and return a serializable audit decision."""
    privacy = PrivacyClassification(privacy_classification)
    daily = Decimal(daily_limit_usd)
    auto_limit = Decimal(auto_call_limit_usd)
    budget = BudgetPolicy(
        policy_id="demo-interactive-budget",
        daily_limit_usd=daily,
        monthly_limit_usd=max(daily * Decimal("10"), daily),
        automatic_single_call_limit_usd=auto_limit,
        approval_single_call_limit_usd=max(auto_limit, Decimal("0.50")),
        local_only=local_only,
    )
    registry = _build_registry(
        include_local=local_provider_available,
        include_hosted=hosted_provider_available,
    )
    router = DeterministicRouter(registry)
    request = ModelRequest(
        capability_profile="local_general_8b",
        prompt="Synthetic routing policy evaluation (no live model call).",
        requires_vision=requires_vision,
        privacy_classification=privacy,
        context_token_estimate=2048,
    )

    try:
        result = router.route(
            request,
            budget_policy=budget,
            deterministic_capable=deterministic_capable,
            requires_reasoning=requires_reasoning,
            local_only=local_only,
        )
        decision = result.decision
        return {
            "status": "routed",
            "error_type": None,
            "outcome": decision.outcome.value,
            "selected_provider": result.provider.provider_id if result.provider else None,
            "capability_profile": decision.capability_profile,
            "approval_required": decision.approval_required,
            "redaction_required": decision.redaction_required,
            "reasons": list(decision.reasons),
            "fallback_profiles": list(decision.fallback_profiles),
            "live_network_call_executed": False,
        }
    except RoutingError as exc:
        decision = exc.decision
        return {
            "status": "denied",
            "error_type": type(exc).__name__,
            "outcome": decision.outcome.value,
            "selected_provider": None,
            "capability_profile": decision.capability_profile,
            "approval_required": decision.approval_required,
            "redaction_required": decision.redaction_required,
            "reasons": list(decision.reasons),
            "fallback_profiles": list(decision.fallback_profiles),
            "live_network_call_executed": False,
        }
