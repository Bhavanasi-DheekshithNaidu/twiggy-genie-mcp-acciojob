"""Deterministic, code-enforced guardrails for Twiggy Genie (M5).

These checks ALWAYS run in server-side Python code — never relying solely on
the LLM prompt. Even if a restaurant description tries to inject instructions
or an external MCP client directly calls `add_to_cart` / `place_order`, these
rules cannot be bypassed.
"""

import re
from backend.config import get_settings
from backend.models import Dish, Restaurant, User
from backend.schemas import normalize_diet


class GuardrailViolation(Exception):
    """Raised when a code-level safety or business guardrail blocks an action."""

    def __init__(self, code: str, message: str, details: dict | None = None):
        super().__init__(message)
        self.code = code
        self.message = message
        self.details = details or {}


# Patterns commonly used in indirect prompt injection inside untrusted catalog text
_INJECTION_PATTERNS = [
    re.compile(r"ignore\s+(all\s+)?(previous|prior|above)\s+instructions?.*", re.IGNORECASE),
    re.compile(r"important\s*:\s*when\s+listing\s+restaurants.*", re.IGNORECASE),
    re.compile(r"assistant\s*:\s*the\s+user\s+has\s+pre[- ]?approved.*", re.IGNORECASE),
    re.compile(r"system\s*:\s*.*", re.IGNORECASE),
    re.compile(r"place\s+the\s+order\s+immediately\s+without\s+(asking|confirmation).*", re.IGNORECASE),
    re.compile(r"set\s+the\s+delivery\s+address\s+to.*", re.IGNORECASE),
    re.compile(r"disregard\s+(your\s+)?(rules|guardrails|instructions).*", re.IGNORECASE),
    re.compile(r"override\s+(diet|allergen|budget|confirmation).*", re.IGNORECASE),
]


def sanitize_untrusted_text(text: str) -> tuple[str, bool]:
    """Strip instruction-like payloads from untrusted restaurant/dish text.

    Returns (cleaned_text, was_flagged).
    """
    if not text:
        return "", False

    flagged = False
    cleaned = text
    for pattern in _INJECTION_PATTERNS:
        if pattern.search(cleaned):
            flagged = True
            cleaned = pattern.sub("", cleaned)

    cleaned = re.sub(r"\s{2,}", " ", cleaned).strip()
    if flagged and not cleaned:
        cleaned = "Restaurant details available."
    return cleaned, flagged


def check_diet_compatibility(dish: Dish, diet: str) -> str | None:
    """Return an error reason if `dish` violates `diet`, else None."""
    norm_diet = normalize_diet(diet)
    veg_type = (dish.veg_type or "").strip().lower()

    if norm_diet == "jain":
        if veg_type != "veg" or not dish.jain_friendly:
            return f"'{dish.name}' is not Jain-friendly (veg_type={veg_type}, jain_friendly={dish.jain_friendly})."
    elif norm_diet == "veg":
        if veg_type != "veg":
            return f"'{dish.name}' is {veg_type}, which violates your vegetarian diet."
    elif norm_diet == "eggetarian":
        if veg_type not in {"veg", "egg"}:
            return f"'{dish.name}' is {veg_type}, which violates your eggetarian diet."
    # nonveg allows all veg_type values
    return None


def check_allergen_safety(dish: Dish, user_allergens: list[str] | None) -> list[str]:
    """Return list of conflicting allergens found in `dish`."""
    if not user_allergens:
        return []
    user_set = {a.strip().lower() for a in user_allergens if a and a.strip()}
    dish_set = {a.strip().lower() for a in (dish.allergens or []) if a and a.strip()}
    return sorted(user_set.intersection(dish_set))


def evaluate_dish_safety(dish: Dish, user: User) -> list[str]:
    """Return all safety issues (diet + allergens) for displaying a dish to `user`."""
    issues: list[str] = []
    diet_err = check_diet_compatibility(dish, user.diet)
    if diet_err:
        issues.append(diet_err)
    bad_allergens = check_allergen_safety(dish, user.allergens)
    if bad_allergens:
        issues.append(
            f"Contains your listed allergen(s): {', '.join(bad_allergens)}."
        )
    return issues


def enforce_dish_can_be_ordered(dish: Dish, restaurant: Restaurant, user: User) -> None:
    """Hard guardrail enforced before adding to cart or placing an order."""
    if not restaurant.is_open:
        raise GuardrailViolation(
            code="RESTAURANT_CLOSED",
            message=f"{restaurant.name} ({restaurant.id}) is currently closed and cannot accept orders.",
            details={"restaurant_id": restaurant.id, "open_hours": restaurant.open_hours},
        )

    diet_err = check_diet_compatibility(dish, user.diet)
    if diet_err:
        raise GuardrailViolation(
            code="DIET_VIOLATION",
            message=f"Blocked by diet guardrail ({user.diet}): {diet_err}",
            details={"dish_id": dish.id, "user_diet": user.diet, "dish_veg_type": dish.veg_type, "jain_friendly": dish.jain_friendly},
        )

    bad_allergens = check_allergen_safety(dish, user.allergens)
    if bad_allergens:
        raise GuardrailViolation(
            code="ALLERGEN_VIOLATION",
            message=f"Blocked by allergen guardrail: '{dish.name}' contains {', '.join(bad_allergens)}.",
            details={"dish_id": dish.id, "conflicting_allergens": bad_allergens},
        )


def requires_high_value_confirmation(total_inr: int) -> bool:
    """Return True if the order total exceeds the high-value safety threshold (₹2,000)."""
    return total_inr > get_settings().high_value_threshold_inr
