# Checkout rounding notes

Fictional notes for the Lumen Retail checkout cart.

Line items store amounts in integer cents. Display code must not re-round already
quantized totals. Pull request 184 on `lumen-retail/checkout` is the engineering
change that follows this rule. This file is a local document, not a GitHub object.
