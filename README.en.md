# M&C inspection harness · final009

## Direct downloads

- **[Download submission ZIP · 2.64 MB](https://github.com/unknownamed/mnc-inspection-showcase/releases/download/final009/mnc-submission-final009.zip)**
- **[Download presentation ZIP · 1.25 GB](https://github.com/unknownamed/mnc-inspection-showcase/releases/download/final009/mnc-presentation-final009.zip)**

### Download original report PDFs

**[한국어 PDF](https://github.com/unknownamed/mnc-inspection-showcase/releases/download/final009/MNC-demo-R1-ko.pdf)** · **[English PDF](https://github.com/unknownamed/mnc-inspection-showcase/releases/download/final009/MNC-demo-R1-en.pdf)** · **[Tiếng Việt PDF](https://github.com/unknownamed/mnc-inspection-showcase/releases/download/final009/MNC-demo-R1-vi.pdf)**

These are the unchanged, previously verified two-page R1 PDFs corresponding to the final demo recordings. Prepared DEMO examples are distinguished from real model inspections. [Report details](REPORTS.md)

Sign in with a GitHub account authorized for this private repository. These links download the original frozen ZIPs.

[한국어](README.ko.md) · [Tiếng Việt](README.vi.md) · [Language selector](README.md)

![M&C inspection demo](media/overview.gif)

Independent **DEMO009** connects public-photo selection, ROI editing/confirmation, example results, report edits/revision saving and PDF export. The overview GIF is a lower-resolution 5-fps preview of the complete English recording. It retains the whole original timeline with no cuts, speed changes or overlays.

[Full Korean video](media/ko/demo.mp4) · [Full Vietnamese video](media/vi/demo.mp4) · [Full English video](media/en/demo.mp4)

## Download and start

The [final009 Release](https://github.com/unknownamed/mnc-inspection-showcase/releases/tag/final009) provides `mnc-submission-final009.zip` (2,635,724 bytes) and `mnc-presentation-final009.zip` (1,252,955,012 bytes). Only the release asset names are English; the frozen ZIP bytes are unchanged. Check the Release asset list for publication status.

1. Extract the submission ZIP into a new folder.
2. On Windows run `Start.cmd`, or use `./Start.ps1 -CheckOnly` in PowerShell to check the 14 DEMO asset pins and relative dependencies. Default start opens local `demo/demo.html`.
3. Choose the public sample → enter item/process/operator → DEMO ROI proposals → select/move/corner or edge resize/numeric/1px or keyboard adjustment → save regions → explicitly confirm → simulated inspection → example results/notes → save/reload a report revision → export PDF.
4. Photo/ROI edits invalidate current confirmation/results while retaining saved report history. Closing the screen does not stop normal models or services.

**Verification boundary:** fresh-folder extraction and file/pin CheckOnly passed. The same 14 extracted assets were actually operated and recorded in KO/VI/EN over read-only local HTTP. Direct agent-browser `file://` navigation was blocked by URL policy. Complete cold GUI launch/backend installation on a new PC is therefore not claimed. ZIP README/PACKAGE-SCOPE files remain frozen preparation-time records; this guide adds subsequent actual acceptance scope.

## Our harness and real models

The real product path connects **photo/reference/ROI revision → explicit confirmation → existing model/original result → evidence/summary → product Codex wording → fact/revision checks → saved report/PDF**. API, ROI, delegation, ownership/isolation, evidence and report sources are included. Historical versions are not instructions to run all versions simultaneously. Source inclusion alone does not claim this DEMO invoked Codex or GPUs.

DEMO009 uses separate in-memory state and prepared examples, with no model/API/Codex calls. Example types, possible causes and actions are not real process facts, ground truth, probabilities or performance. Existing AMF/ANMF/original-precision 7B paths and operating history are not overwritten. Thread reused existing saved R1; new resident Thread inference remains on hold/unverified.

Optional `Start-Live.cmd` attaches to an existing 008 local UI on an already prepared host. Weights, heads, banks, environments, authentication, registrations, journals and GPU/remote hosts are not included. This source package is not an installer reproducing real inspection on another PC. The previous public HTTPS demo is closed and is not a current entry point. This repository/Release shares local product material.

## Acceptance, recordings and PDF

All three languages continuously record the same009 home → ROI → simulated results → saved report → downloaded PDF viewer. The final viewer scene shows page 1 of 2; both pages of every PDF were separately visually reviewed. Full MP4/GIF/PNG decoding, timing/PNG SHA checks and ZIP member CRC/SHA checks passed. This does not claim visual inspection of every PNG or native blob-viewer automated DOM acceptance.

| Language | Original PNG/MP4 frames | Original time | Whole GIF |
|---|---:|---:|---|
| KO | 521 | 88.694s | 521 frames / 88.700s |
| VI | 419 | 44.233333s | 10fps 442 frames / 44.230s |
| EN | 379 | 39.366667s | 10fps 394 frames / 39.370s |

Native size is 1898×1188. MP4 is lossy; GIF has 256-color/time quantization. VI/EN GIFs sample the whole timeline with holds/duplicates/selection; MP4 and PNGs preserve every original frame. Failed intermediate GIFs/internal logs are excluded.

[KO PDF](media/ko/report-R1.pdf) · [VI PDF](media/vi/report-R1.pdf) · [EN PDF](media/en/report-R1.pdf). Whole GIFs and all 1,319 PNGs are in the presentation ZIP. See the [complete file catalog](FILES.en.md) for every file's role/original PTS and [FILE-MANIFEST.json](FILE-MANIFEST.json) for provenance/SHA binding.

## Model performance metrics

### Measured results and training progress

![Preserved development measurements](docs/charts/performance.png)

![Recorded TRAIN loss](docs/charts/training-progress.png)

| Evaluation path | Defect recall | Normal false positives | Conditional type macro F1 |
|---|---:|---:|---:|
| Surface GTweighted200 · exposed DEV32 | 3/12 · 25% | 0/20 · 0% | Unmeasured |
| Team AMF · 1,056 raw-policy images | 306/477 · 64.15% | 20/579 · 3.45% | Unmeasured |
| Team ANMF · 983 raw-policy images | 145/447 · 32.44% | 3/536 · 0.56% | Unmeasured |
| Casting A512 · exposed DEV160 | 80/80 · 100% | 0/80 · 0% | Unmeasured |
| Thread T7 · 27 supplied GT ROIs | Not applicable | Not applicable | 0.961039 · GT-ROI conditional |

These are preserved development results across different evaluation scopes, not an attestation of the current resident model bytes or factory qualification. Targets are separate from measurements. Training plots show all 200 recorded **TRAIN-loss** steps of each independent run; intermediate-checkpoint DEV performance is unmeasured. Falling loss is not a rising defect-recall curve. Thread F1 requires supplied GT ROIs and is not end-to-end F1. See [detailed metrics](docs/METRICS.en.md) for denominators, limits and raw-versus-rounded policy differences.


See [model performance and limits](docs/METRICS.en.md) for evidence by model, item, split, GT and denominator. DEMO recordings are not new evaluations; missing numbers are not invented. Image decisions, conditional types, detection-to-type results and semantic/instance localization metrics are distinct. Unmeasured values remain unmeasured.

## Folder structure

```text
README.md / README.ko.md / README.en.md / README.vi.md
FILES.ko.md / FILES.en.md / FILES.vi.md
FILE-MANIFEST.json       # provenance/SHA for 299 submission + 9 exact previews
submission/              # all 299 original submission ZIP entries
  Start.cmd / Start.ps1
  Start-Live.cmd / Start-Live.ps1
  demo/                  # independent DEMO009
  source/                # actual harness/ROI/report sources
  source-templates/      # host-reference-redacted/substituted templates
  samples/               # public sample/attribution/license
media/overview.gif        # full English timeline, lower-resolution 5-fps preview
media/{ko,vi,en}/         # demo.mp4 / report-R1.pdf / preview.png
docs/                   # METRICS.ko/en/vi.md, data/, charts/
tools/render_charts.py    # aggregate JSON -> static PNG/SVG
CHARTS.md                # chart interpretation / reproduction
Release final009         # original submission + full presentation ZIP
```

Public image: SoliDAIR, Panagiota Moraiti and Panagiotis Mavridis (2026), [original source](https://zenodo.org/records/20644228), CC BY-SA 4.0. Adaptations retain aspect ratio within 800×680 with black letterboxing and add DEMO ROI/report presentation. Attribution, changes and license terms are in `submission/samples/` and presentation ZIP `public-sample/`. M&C branding is not relicensed under the sample license. Private company/team photos/originals, weights, environments, original operating journals and credentials are not published.

[Charts · 그래프 · Biểu đồ](CHARTS.md) · [Repository inventory](REPOSITORY-FILES.json) · [ZIP SHA-256](SHA256SUMS.txt)
