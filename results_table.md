| Pair | Strategy | Gold type | Model type | Type correct | Claim correct | Explanation (1-5) |
|---|---|---|---|---|---|---|
| pair1 | s1_zero_shot | contradictory_results | methodological_disagreement | ✗ | ✓ | 4 |
| pair2 | s1_zero_shot | methodological_disagreement | methodological_disagreement | ✓ | ✓ | 5 |
| pair3 | s1_zero_shot | definition_scope_mismatch | methodological_disagreement | ✗ | ✓ | 4 |
| pair1 | s2_structured_fewshot | contradictory_results | methodological_disagreement | ✗ | ✓ | 4 |
| pair2 | s2_structured_fewshot | methodological_disagreement | methodological_disagreement | ✓ | ✓ | 5 |
| pair3 | s2_structured_fewshot | definition_scope_mismatch | methodological_disagreement | ✗ | ✓ | 4 |
| pair1 | s3_guided_cot | contradictory_results | contradictory_results | ✓ | ? | ? |
| pair2 | s3_guided_cot | methodological_disagreement | methodological_disagreement | ✓ | ? | ? |
| pair3 | s3_guided_cot | definition_scope_mismatch | definition_scope_mismatch | ✓ | ? | ? |
| pair1 | s4_chain | contradictory_results | methodological_disagreement | ✗ | ✓ | 4 |
| pair2 | s4_chain | methodological_disagreement | methodological_disagreement | ✓ | ✓ | 5 |
| pair3 | s4_chain | definition_scope_mismatch | definition_scope_mismatch | ✓ | ✓ | 4 |

- s1_zero_shot: conflict type correct on 1/3 pairs
- s2_structured_fewshot: conflict type correct on 1/3 pairs
- s3_guided_cot: conflict type correct on 3/3 pairs
- s4_chain: conflict type correct on 2/3 pairs
