# Copyright (c) 2026 The kirimasim-regress Authors
# SPDX-License-Identifier: Apache-2.0 WITH LLVM-exception

"""Plan input for additional failure-signature normalization rules."""

import json
import re


def signature_rules(value):
    if isinstance(value, str):
        try:
            value = json.loads(value)
        except json.JSONDecodeError as error:
            raise ValueError(f"expected a JSON array of rules: {error.msg}") from None
    if not isinstance(value, list):
        raise ValueError("expected an array of rules")
    for number, rule in enumerate(value, 1):
        if (not isinstance(rule, dict) or rule.keys() != {"pattern", "replacement"}
            or not isinstance(rule["pattern"], str) or not rule["pattern"]
            or not isinstance(rule["replacement"], str)):
            raise ValueError(f"rule {number} needs a nonempty pattern and a string replacement")
        try:
            re.compile(rule["pattern"]).sub(rule["replacement"], "")
        except (re.error, IndexError) as error:
            raise ValueError(f"rule {number}: {error}") from None
    return [{"pattern": rule["pattern"], "replacement": rule["replacement"]} for rule in value]
