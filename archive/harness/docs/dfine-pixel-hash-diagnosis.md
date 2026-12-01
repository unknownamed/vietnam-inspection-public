# D-FINE 픽셀 해시 실패 원인

실패 작업 `00000000-0000-4000-8000-a99eb5854997`의 `dfine_decoded_pixels_changed`는 해시 입력 정의가 달라 발생했다. 등록 데이터와 원본 사진의 손상은 발견되지 않았다. 과거 실패 보고서와 cleanup 증거를 보존한다.

원본 `베트남/sources/experiment_9000_20261012/prepare_solidair_manifest.py`의 `inspect_original` 177–178행은 다음 정의를 사용한다.

```python
hashlib.sha256(
    ('RGB:%sx%s:' % image.size).encode('ascii') + rgb.tobytes()
).hexdigest()
```

EXIF transpose·resize·재인코딩을 하지 않고 `Image.open`의 native 크기와 `convert('RGB')` 바이트를 사용한다. `development_data._validate_source_rows`는 원본 source manifest의 이 값을 등록 records와 그대로 대조한다. 다른 원본 프로젝트의 raw-RGB digest 필드와 혼용하면 안 된다.

보존한 worker SHA `be1ac33a10495ff0c23024b39e40faef7811f223a136178c9eafd0cc78f60948`의 `_photo`는 raw RGB 바이트만 해시했다. 정확한 수정은 아래 두 줄이며, 기존 byte SHA·크기 검사를 유지한다.

```python
header = f"RGB:{image.width}x{image.height}:".encode("ascii")
actual = hashlib.sha256(header + image.tobytes()).hexdigest()
```

원본 worker와 데이터 records·manifest·라벨·분할·등록 SHA는 수정하지 않았다. 부모가 별도로 만든 `dfine_worker_v2.py` SHA `83ad4bfff67231ac0e851d4d389aa733622bec7efa8eb68a06ece0ce3654d3a7`는 이 정의만 바로잡고 이전 소스를 보존한다.

| 실제 로컬 확인 | TRAIN542 | DEV175 |
|---|---:|---:|
| 원본 byte SHA·크기·width/height 일치 | 542 | 175 |
| 원 canonical 헤더+RGB SHA 일치 | 542 | 175 |
| raw RGB만의 SHA가 등록 값과 일치 | 0 | 0 |
| 새 v2 `_photo` 직접 호출 통과 | 542 | 175 |
| EXIF transpose를 적용하면 digest가 달라지는 사진 | 0 | 0 |

4개 decode worker로 실제 717장을 모두 확인하는 데 43.14초가 걸렸다. 전체가 PNG/RGB이며 EXIF orientation이 없었다. 로컬 Pillow는 12.3.0으로 Linux runtime의 패키지 pin과 같다. 현재 decoder로 717장 모두 원래 digest가 재현되므로 이번 로컬 결과에서 decoder 콘텐츠 차이는 없었다. 과거 생성 당시의 Pillow 버전은 확인하지 못했다. PNG를 재인코딩하지 않았으며 JPEG decoder 차이는 이 코호트에 해당하지 않는다. Linux decoder를 이 로컬 작업에서 실행한 것은 아니므로 후속 소유 GPU probe의 성공을 대신하지 않는다.

`qa-output/dfine-pixel-hash-diagnosis-aa24b3f6.json`에는 각 회원의 두 digest, 실제 source byte SHA·크기·모드·EXIF·v2 호출 결과와 원본 소스/등록 파일의 전후 SHA를 보존했다. 이 JSON의 SHA는 `c56ee065f26285f62970a0a80fb5a5f9e125ecd45a8a6a88de12f868e31ff519`다. TEST739 사진·정답, Torch·NumPy·모델·GPU·SSH는 사용하지 않았다.

`tests/test_dfine_pixel_contract.py`의 8개 검사는 고정 3픽셀 digest, 크기 헤더에 의한 shape 결합, raw-only 거절, EXIF 무회전, 기존 byte/크기 차단, 정확한 v2 diff와 원본 records/worker 불변, ML package 없는 import를 확인했다. 모두 통과했다. 실제 모델 학습·추론·성능 검사는 아니다.
