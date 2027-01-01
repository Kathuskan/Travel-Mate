from dataclasses import dataclass, field
from decimal import Decimal
from typing import Any

from pipelines.cleaner import VALID_CATEGORY_SLUGS

REQUIRED_FIELDS: tuple[str, ...] = (
    "name",
    "district",
    "lat",
    "lng",
    "source_name",
    "license",
)
VALID_FEE_STATUSES: frozenset[str] = frozenset({"free", "paid", "unknown"})
SRI_LANKA_LAT_RANGE: tuple[float, float] = (5.85, 9.90)
SRI_LANKA_LNG_RANGE: tuple[float, float] = (79.50, 81.95)


@dataclass(frozen=True)
class ValidationIssue:
    record_index: int
    name: str | None
    field: str
    message: str
    severity: str = "error"


@dataclass
class ValidationResult:
    valid_records: list[dict[str, Any]] = field(default_factory=list)
    invalid_records: list[dict[str, Any]] = field(default_factory=list)
    errors: list[ValidationIssue] = field(default_factory=list)
    warnings: list[ValidationIssue] = field(default_factory=list)


def _is_number(value: Any) -> bool:
    return isinstance(value, (int, float, Decimal)) and not isinstance(value, bool)


def validate_record(
    record: dict[str, Any],
    index: int = 0,
) -> tuple[list[ValidationIssue], list[ValidationIssue]]:
    """Validate a cleaned destination record and return (errors, warnings)."""
    errors: list[ValidationIssue] = []
    warnings: list[ValidationIssue] = []
    name = record.get("name")

    for req_field in REQUIRED_FIELDS:
        val = record.get(req_field)
        if val is None or (isinstance(val, str) and not val.strip()):
            errors.append(
                ValidationIssue(
                    record_index=index,
                    name=name,
                    field=req_field,
                    message=f"Missing required field '{req_field}'.",
                )
            )

    lat = record.get("lat")
    lng = record.get("lng")
    coords_valid = True

    if lat is not None:
        if not _is_number(lat) or not (-90.0 <= float(lat) <= 90.0):
            coords_valid = False
            errors.append(
                ValidationIssue(
                    record_index=index,
                    name=name,
                    field="lat",
                    message=f"Invalid latitude '{lat}'; must be within [-90, 90].",
                )
            )
    else:
        coords_valid = False

    if lng is not None:
        if not _is_number(lng) or not (-180.0 <= float(lng) <= 180.0):
            coords_valid = False
            errors.append(
                ValidationIssue(
                    record_index=index,
                    name=name,
                    field="lng",
                    message=f"Invalid longitude '{lng}'; must be within [-180, 180].",
                )
            )
    else:
        coords_valid = False

    if coords_valid:
        lat_f = float(lat)
        lng_f = float(lng)
        if not (
            SRI_LANKA_LAT_RANGE[0] <= lat_f <= SRI_LANKA_LAT_RANGE[1]
            and SRI_LANKA_LNG_RANGE[0] <= lng_f <= SRI_LANKA_LNG_RANGE[1]
        ):
            warnings.append(
                ValidationIssue(
                    record_index=index,
                    name=name,
                    field="location",
                    message=(
                        f"Coordinates ({lat_f}, {lng_f}) are outside the Sri Lanka bounding box."
                    ),
                    severity="warning",
                )
            )

    fee_status = record.get("fee_status")
    if fee_status not in VALID_FEE_STATUSES:
        errors.append(
            ValidationIssue(
                record_index=index,
                name=name,
                field="fee_status",
                message=f"Invalid fee_status '{fee_status}'.",
            )
        )

    fee_amount = record.get("fee_amount_lkr")
    if fee_amount is not None:
        if not _is_number(fee_amount):
            errors.append(
                ValidationIssue(
                    record_index=index,
                    name=name,
                    field="fee_amount_lkr",
                    message=f"Invalid fee_amount_lkr '{fee_amount}'; must be numeric.",
                )
            )
        elif Decimal(str(fee_amount)) < 0:
            errors.append(
                ValidationIssue(
                    record_index=index,
                    name=name,
                    field="fee_amount_lkr",
                    message=f"Negative fee_amount_lkr '{fee_amount}' is not allowed.",
                )
            )
        elif fee_status == "unknown" and Decimal(str(fee_amount)) == 0:
            errors.append(
                ValidationIssue(
                    record_index=index,
                    name=name,
                    field="fee_amount_lkr",
                    message="fee_amount_lkr must be null (never 0) when fee_status is 'unknown'.",
                )
            )

    categories = record.get("categories")
    if not isinstance(categories, list) or len(categories) == 0:
        errors.append(
            ValidationIssue(
                record_index=index,
                name=name,
                field="categories",
                message="At least one valid category slug is required.",
            )
        )
    else:
        for slug in categories:
            if slug not in VALID_CATEGORY_SLUGS:
                errors.append(
                    ValidationIssue(
                        record_index=index,
                        name=name,
                        field="categories",
                        message=f"Unknown category slug '{slug}'.",
                    )
                )

    return errors, warnings


def validate_records(records: list[dict[str, Any]]) -> ValidationResult:
    result = ValidationResult()
    for idx, record in enumerate(records):
        rec_errors, rec_warnings = validate_record(record, index=idx)
        result.warnings.extend(rec_warnings)
        if rec_errors:
            result.errors.extend(rec_errors)
            result.invalid_records.append(record)
        else:
            result.valid_records.append(record)
    return result
