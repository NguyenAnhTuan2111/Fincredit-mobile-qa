"""Shared fail-closed result aggregation for local QA runners."""
def outcome_exit_code(statuses, expected_count):
    return 0 if expected_count > 0 and len(statuses) == expected_count and all(s == 'PASS' for s in statuses) else 1
