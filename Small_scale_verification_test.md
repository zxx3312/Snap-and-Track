# Small-scale verification of the Snap-and-Track design

At the start of the project, we proposed a two-stage workflow. First, the system reads a receipt and links each purchased item to its price. It then assigns each item to a spending category and flags uncertain predictions for review.

We ran six small-scale experiments to check the feasibility and reliability of that design. The [verification repository](https://github.com/BochunYuan/Snap-and-Track-Small-Scale-Verification) contains the code, predictions, and instructions for reproducing the results. The [recorded run](https://github.com/BochunYuan/Snap-and-Track-Small-Scale-Verification/blob/1191f3c3c81fc61465b528ac7f30721faa267dc1/results/run.json) took place on December 12, 2026, using public data and a [fixed version of the project code](https://github.com/zxx3312/Snap-and-Track/tree/b2a9aec3d0864a037e54c87fb5b749595dc08b4c).

## What we tested

| Question | Finding |
| --- | --- |
| How much does image resolution matter? | On 24 WildReceipt images, PaddleOCR matched 166 of 208 item names at the original size and 82 after we halved both dimensions. |
| Does layout help identify fields? | On 40 held-out receipts, adding box coordinates to a text-based logistic regression model raised field micro-F1 from 78.2% to 83.9%. LayoutLMv3 reached 78.8% after one epoch on 120 receipts. |
| What happens when OCR misses a price? | With every price present, matching by order recovered 104 of 104 links on 30 CORD receipts. When we hid each price in turn, matching by order recovered 50.0% of visible links and geometric matching recovered 84.8%. |
| Can a classifier generalize beyond exact lookup? | Using the same 2,400 training examples, lookup reached 30.7% accuracy on 244 public receipt items, SBERT with logistic regression reached 59.4%, and DistilBERT reached 53.3% after two epochs. |
| Can confidence reduce manual review? | At a threshold of 0.50, SBERT classified 48 of 50 accepted items correctly, but covered only 20.5% of the 244 items. None of the small models reached both 90% accuracy and 50% coverage at the tested thresholds. |
| Do OCR errors carry over into classification? | Holding the item regions and store text fixed, DistilBERT classified 27 of 65 items correctly with original-resolution OCR and 18 with reduced-resolution OCR. We counted missing names as errors. |

## What the results support

The experiments support retaining image detail and using layout to limit the effect of missing prices. They also show why automatic review decisions need both accuracy and coverage measurements.

We used reference words, boxes, or item groups to isolate individual steps. These results do not measure end-to-end performance on the team's self-collected receipts. The [comparison chart](https://github.com/BochunYuan/Snap-and-Track-Small-Scale-Verification/blob/1191f3c3c81fc61465b528ac7f30721faa267dc1/figures/pilot_results.png) and [full metrics](https://github.com/BochunYuan/Snap-and-Track-Small-Scale-Verification/blob/1191f3c3c81fc61465b528ac7f30721faa267dc1/results/summary.json) document the controls and results.
