# Surface 상대 hard-negative ranking 제한 실험 — 2026-10-18

실제 학습→평가→동일 GT 채점→gate 자동 연결은 완료됐다. **성능 gate는 실패하여 미채택이며 기존 GTweighted200을 유지한다.** AUC 상승을 판정·위치 목표 달성으로 대체하지 않는다.

| 같은 DEV32 / 원 instance GT20 | 기존 GTweighted200 | 상대 ranking200 |
|---|---:|---:|
| TP / FN / FP / TN | 3 / 9 / 0 / 20 | 2 / 10 / 0 / 20 |
| 원 GT 매칭 / 전체 GT | 2 / 20 | 1 / 20 |
| 예측 박스 | 3 | 2 |
| 박스 정밀도 | 2/3 | 1/2 |
| 이미지 AUC | 0.8041666667 | 0.9166666667 |
| CAL64 normal MAX cut | 8.8205595016 | 6.7354850769 |

사전 gate는 TP≥3, FP=0, 원 GT 매칭≥3, 박스 정밀도≥2/3였다. 새 결과는 TP·위치·정밀도 조건에서 실패했다. 두 head 모두 각자의 정상 CAL64 photo-MAX로 cut을 정하고 strict `>`를 적용했다. 새 cut을 기존 head에 적용하거나 sweep하지 않았다. DEV32는 이미 노출된 개발 평가이며, 원 GT20·IoU0.5·최대 cardinality 1:1·native200/common5 규칙을 유지했다.

## 변경과 실제 학습

원 33,259행(양성2,795/음성30,464), 43 TRAIN 양성 사진/56 GT, REF32, 원 통계·초기화·seed20261017·residual32·AdamW·GT별 가중치·class50:50 BCE를 보존했다. 변경은 λ=1인 상대 ranking 항 하나다.

`L = L_original_GTbalanced_BCE + Σ_positive[w_GT × softplus(z_negative_max − z_positive)] / 2795`

음성 최댓값은 같은 원 음성30,464행에서 구하며 gradient를 유지한다. 동률은 원 global row가 가장 작은 행을 선택한다. 절대 margin은0이며 CAL/DEV cut을 학습 목표로 사용하지 않았다. bbox 밖 weak-negative에 숨은 결함이 있을 가능성과 single-max 과민 위험은 남는다.

실제 fresh200과 5개 파라미터 tensor 각각의 optimizer step200이 저장됐다. CP50/100/200 및 optimizer/RNG를 보존했고 final200만 평가했다. 원 특징544,915,456B를 한 번 읽었으며 optimizer rowviews는6,651,800(양성559,000/음성6,092,800)이다. 초기 함수64행+원 linear 비교64행과 최종 TRAIN 진단33,259행은 optimizer 노출과 분리했다.

저장 TRAIN 진단에서 hardest weak-negative보다 높지 않은 양성은 기존1,718행에서683행으로 감소했다. 이는 학습 목적에 대한 fitting 관측이다. 새 head의 GTweighted BCE는0.07033543, ranking 항은0.31281480이며, 이를 DEV 위치 개선이나 정상 범위 인과의 증명으로 해석하지 않는다.

## 자동 연결·비용·정리

Root 한 번의 실행에서 `train → 실제 closed200 binding → fresh resource prepare → cached864 평가 → 두 정리 → owned GT score → gate`가 이어졌다. train/binding/prepare/eval-score 명령 모두 exit0이고 자동 재시도는 없었다. 전체 handoff는 UTC00:32:18.350741–00:38:52.341675, 393.984초였다. 이 경로의 완료를 전체 자율 개발 cycle 완료로 확대하지 않는다.

| 단계 | 실제 wall | 범위 |
|---|---:|---|
| 로컬 학습 child / owned parent | 31.984초 / 32.547초 | CPU4·8GiB Job, fresh200 |
| 연구실 평가 worker / parent | 322.644초 / 349.484초 | CPU8–11·Torch3·12GiB cap |
| owned GT 채점 | 6.454초 | 로컬 CPU2·8GiB Job |

평가는 캐시864파일/57,982,058,496B를 읽고 official864 headcalls(CAL576/DEV288)와 first4-vs3 profile diagnostic1회, 총865회를 수행했다. 추가7B load/forward·GPU context·평가 optimizer 갱신은0이었다. diagnostic은 cut/GT 채점에서 제외했다. 각 단계 시간은 전체 handoff 안에 포함되며 중복 합산하지 않는다. 메모리 한도는 실측 peak로 표현하지 않는다.

연구실 job `00000000-0000-4000-8000-edf57599abb3`는 두 audit 모두 unit inactive, guardian absent, cgroup/owned-cwd process 목록 빈값, worker cleanup 및 source pins 검증을 통과했다. SSH도 닫혔다. 로컬 학습·GT·바깥 handoff는 exit0, Job 잔여0, sourcepost true였다. 기존 실패·소스·best·평가 자료를 보존했으며 자동 제품/정책 교체는 하지 않았다. 이 문서 검토에서 ML/SSH/추가 추론은 수행하지 않았다.

## 원 영수증

다음 링크는 로컬에만 보존한 실행 근거다. QA/runtime·가중치·원시 출력은 GitHub에 업로드하지 않는다.

- [새 점수](../qa-output/surface7b-relative-hardnegative-ranking-eval864-v1/Root-score-v1.json): SHA `32835934c6401c230a2c66192052b13dfdf09f61091ef370c3ba6c1616168d63`.
- [고정 gate 결정](../qa-output/surface7b-relative-hardnegative-ranking-eval864-v1/scored-gate-decision-v1.json): SHA `79a8b22fa83f9c5ad8e7ea50239f3dc6303d7ac82cb0fad9c1816a39f1897722`.
- [평가·GT chain](../qa-output/surface7b-relative-hardnegative-ranking-eval864-v1/eval-score-chain-completion-v1.json): SHA `699714829a2e4acd8f1a3caeda52082a11c6dc2e091b64b10b1be994aaf7686a`.
- [바깥 owned 완료](../qa-output/surface7b-relative-hardnegative-ranking-minimal-handoff-v1/owned-handoff-completion-v1.json): SHA `0708b88cf0e34c8fc21b0ffdeac6db8707aab58606f509293d71f41d686668a4`.
- [실제 학습 결과](../runtime/surface7b-relative-hardnegative-ranking-local-head-v1/local-training-result-v1.json): SHA `aa0b1750a03e100ddb978c3624c66113c575840bd16eff85547f242ab5fd4907`.
- [기존 best 점수](../qa-output/surface7b-residual32-GTweight-aggregate-v1/Root-GTW-score-v1.json): SHA `ac05f5f8ac0b633980b5fc8ce7b290b70b720b81e001824f17da019bd34719a5`.
