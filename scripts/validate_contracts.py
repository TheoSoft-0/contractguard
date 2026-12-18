import json
import sys
from pathlib import Path

import yaml
from jsonschema.validators import validator_for


# Find the project directory.
PROJECT_ROOT = Path(__file__).resolve().parents[1]

# Locate the official ODCS schema.
SCHEMA_PATH = (
    PROJECT_ROOT
    / "contracts"
    / "schemas"
    / "odcs-json-schema-v3.2.0.json"
)

# List the contracts that must be validated.
CONTRACT_PATHS = [
    PROJECT_ROOT / "contracts" / "orders.odcs.yaml",
    PROJECT_ROOT / "contracts" / "customers.odcs.yaml",
]


def main() -> int:
    """Validate all registered contracts against the ODCS schema."""

    schema = json.loads(
        SCHEMA_PATH.read_text(encoding="utf-8")
    )

    validator_class = validator_for(schema)

    # Check that the JSON Schema itself is valid.
    validator_class.check_schema(schema)

    validator = validator_class(schema)

    all_passed = True

    for path in CONTRACT_PATHS:
        print(f"\nChecking: {path.relative_to(PROJECT_ROOT)}")

        contract = yaml.safe_load(
            path.read_text(encoding="utf-8")
        )

        errors = sorted(
            validator.iter_errors(contract),
            key=lambda error: list(
                map(str, error.absolute_path)
            ),
        )

        if errors:
            all_passed = False

            for error in errors:
                location = ".".join(
                    str(part) for part in error.absolute_path
                ) or "<root>"

                print(f"FAILED: {location}")
                print(f"Reason: {error.message}")

        else:
            print("PASSED")
            print(f"Contract: {contract['name']}")
            print(f"Version: {contract['version']}")

    if not all_passed:
        print("\nVALIDATION FAILED")
        return 1

    print("\nALL CONTRACTS PASSED")
    return 0


if __name__ == "__main__":
    sys.exit(main())
