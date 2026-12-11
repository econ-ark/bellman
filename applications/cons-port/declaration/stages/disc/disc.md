---
title: "The discount stage (disc.bl)"
audience: developer
type: model-note
topic: [applications]
---
# The discount stage (disc.bl)

The discount stage follows the consumption stage in both recipes. When consumption comes first, the portfolio choice follows discounting in the same period. When the portfolio choice comes first, discounting ends the period. Only the discount stage applies the discount factor β. The decision value is `V = β*V[>]`, and the arrival value is `V[<] = V`.

## Notes

- The state passes through unchanged: `a_d = a` on the way in, `a[>] = a_d` on the way out, so the same name `a` appears at the arrival and continuation perches with perch marks.
- The stage writes no derivative line. The laws between its perches are the identity, so the derivative values stored with the value pass through by the same map as the value, multiplication by β; the application's tool applies the aggregation to the values and to the derivative values alike.
- No control, no shock, no reward. The backward blocks are deterministic, so no expectation appears.
