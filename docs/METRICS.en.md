# Preserved harness and model measurements

### Measured results and training progress

![Preserved development measurements](charts/performance.png)

![Recorded TRAIN loss](charts/training-progress.png)


These reuse previously exposed development evaluations. They do not attest the bytes of the currently resident model/head/policy, and experimental best results are not automatically current product results. No new training, inference or GT scoring was performed. DEMO009 uses prepared examples, not a model-performance test. Additional Thread residency is deferred; existing saved results/reports are reused. Casting is a preserved legacy image-decision path, not proof of a current 009 DEMO/resident selection feature.

| Configuration and evaluation scope | Defect recall | Normal false positives | Original-instance recall / box precision | Type macro F1 |
|---|---:|---:|---:|---:|
| Surface GTweighted200 · DEV32 (12 defective/20 normal) | 3/12 (25%) | 0/20 (0%) | 2/20 (10%) / 2/3 (66.67%) | Unmeasured |
| Thread T7 · 27 GT ROIs/14 defective photos | N/A | N/A | N/A | 0.961039 · GT-ROI conditional (26/27) |
| Team AMF · direct raw decisions, 1,056 images | 306/477 (64.15%) | 20/579 (3.45%) | Unmeasured / unmeasured | Unmeasured |
| Team ANMF · direct raw decisions, 983 images | 145/447 (32.44%) | 3/536 (0.56%) | Unmeasured / unmeasured | Unmeasured |
| Casting A512/head200 · DEV160 (80 defective/80 normal) | 80/80 (100%) | 0/80 (0%) | No location GT / no location GT | No type GT |


Location uses original instance GT, IoU≥0.5 and one-to-one matching, not semantic mask IoU. Preserved Team mean defective-mask IoU is AMF0.153385/ANMF0.076746; it is not instance recall or box precision. Thread F1 is conditional on supplied GT ROIs for two supported classes (GT support10/17), not detection-to-type or normal-image discrimination. Casting DEV160 comprises the existing DEV32(16/16) and additional DEV128(64/64); the original32 must not be counted again.

## Raw decisions versus historical rounded reporting

Direct Team evaluation used the same original split: AMF1,056+ANMF983=2,039 images, a subset of the earlier2,497-image comparison. Do not add them. With the supplied head/cut unchanged, raw ANMF gives145/447; notebook-style `round(score,4)>head_thr` reporting gives138/447(30.87%). Preserve the seven-decision difference. AMF direct raw and rounded both give306/477; only the historical original report gives307/477(64.36%). Normal-FP counts/denominators are unchanged. The2,497-image comparison covers six MPDD categories plus AMF/ANMF and partly reuses original teammate reports; it is not a new full-engine2,497-run execution. Our preserved7B normal-reference comparison gives AMF59/477 withFP15/579 and ANMF15/447 withFP1/536, under different fitting conditions from the teammate product-specific trained heads.

## Separate experiment and targets

A separate preserved native-context Thread experiment on the same DEV32(14 defective/18 normal) hasTP14/FN0/FP2/TN16, location6/27, box precision6/63 and end-to-end type F1 null. It is neither the registered conditional product nor a Surface result. Targets are recall≥95%, normal FPR≤2%, original-instance recall and box precision each≥90%, supported-type macroF1≥0.90. These are targets, not achieved joint qualification. Factory/all-product qualification remains unproven; FP0 on only20 normal images does not certify population FPR≤2%.

## Training-progress scope

[`data/series.json`](data/series.json) preserves every recorded step of two separate200-update TRAIN-loss runs: Surface GTweighted residual32 and Casting A512. Surface uses43 positive photos/56 GT,2795 positive+30464 negative rows per step and6,651,800 optimizer-row exposures. Casting usesTRAIN512(256/256) and102,400 photo exposures. Backbones remain fixed; final checkpoints are both step200. Falling training loss is not improving DEV detection performance; intermediate-checkpoint same-GT performance is unmeasured. Do not stitch or interpolate runs. Charts describe existing records, not an untouched FINAL test.


Source IDs / SHA-256

- `SURFACE-DEV32`: `ac05f5f8ac0b633980b5fc8ce7b290b70b720b81e001824f17da019bd34719a5`
- `THREAD-CONDITIONAL`: `6837610aa9da2632ff3499a642266ae553a5eecc145d0bc0e5195babe50ef4bd`
- `CASTING-A512`: `002e9b1c206f94f45f49fa42d8c30966b6610acca806ec5211b605c0458f0228`
- `TEAM-2039-RAW`: `46b484ee9cc38e343c87fb428ad16b3e1ce264c583a4a16b1bf077ac05447c29`
- `TEAM-2039-ROUNDED`: `704fbb4243b367255dfe8be5930736ce9896634fd8c0f163ed80380db8855944`
- `TEAM-2497-HISTORICAL`: `2a33a4d602c5b72fafc91522f5334ca8824bdae010dbb761ab9af2ca6078713f`
- `THREAD-NATIVE-EXPERIMENT`: `9de7dfdca896bb63d8a8226695baf6d50036f382d19cda131c6548e62812ac84`
- `SURFACE-TRAIN-200`: `74cb3bd246acc9e0791612dbc6c583ccbc500597a08e6202415c1d009caa0ee4`
- `CASTING-TRAIN-200`: `ee767ac365133358a3ab442d34c3273e2640ca5a85b78e93864d9b089a7c4575`
