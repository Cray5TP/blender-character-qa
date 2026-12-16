<p align="center"><img src="assets/hero.ko.png" alt="렌더하기 전에 깨진 옷을 잡아내요. 심어 둔 문제 13개 중 13개를 찾았고, 정상 장면 6개는 하나도 틀리게 잡지 않았어요." width="100%"></p>

<p align="center">
  <a href="LICENSE"><img src="https://img.shields.io/badge/license-MIT-191919?style=flat-square" alt="MIT"></a>
  <img src="https://img.shields.io/badge/Blender-5.2.4_%C2%B7_5.3.0-338ced?style=flat-square" alt="Blender 5.2.4, 5.3.0">
  <img src="https://img.shields.io/badge/selftest-passing-00a888?style=flat-square" alt="selftest passing">
  <img src="https://img.shields.io/badge/planted_problems_found-13%2F13-00a888?style=flat-square" alt="심어 둔 문제 13/13">
</p>

<h1 align="center">🔍 심어 둔 옷 문제 13개 중 13개를 찾았어요.<br>오탐 0개, 장면당 0.8초예요.</h1>

<h3 align="center">캐릭터 몸에서 한 덩어리 옷을 만들고, 렌더 전에 자동으로 검사하고, 캐릭터 부분만 확산 모델로 덧그리는 Blender 5.x 스크립트예요.<br>Blender 5.2.4 LTS와 5.3.0에서 헤드리스로, 문제를 일부러 심어서 쟀어요.</h3>

<br>

<table align="center"><tr>
<td align="center" width="33%"><h2>🎯 13/13</h2><b>심어 둔 문제를 찾았어요</b><br><sub>문제 4종 x 체형 3가지 + 옷 없음, 각각 잡아야 할 검사가 잡았는지로 셌어요</sub></td>
<td align="center" width="33%"><h2>✅ 0/6</h2><b>정상 장면을 잘못 잡은 수</b><br><sub>다른 체형, 어깨 너비, 키 1.9 m 포함</sub></td>
<td align="center" width="33%"><h2>⏱️ 0.79초</h2><b>새 장면 검사 시간(중앙값)</b><br><sub>CPU만, 몸 정점 1.17만 개 · 5.2.4는 0.80초</sub></td>
</tr></table>

<p align="center"><a href="#-설치">🚀 설치</a> · <a href="#-결과">📊 결과</a> · <a href="#%EF%B8%8F-동작-방식">⚙️ 동작 방식</a> · <a href="#%EF%B8%8F-한계">⚠️ 한계</a> · <a href="README.md">🇺🇸 English</a></p>

<p align="center"><img src="assets/results.ko.png" alt="같은 마네킹: 옷 없음, 정상, 심어 둔 문제 3가지와 검사 결과" width="100%"></p>

> [!TIP]
> **이미 리깅된 캐릭터가 있나요?** 먼저 `qa`를 돌려 보세요: `blender -b yourfile.blend --python bcqa/cli.py -- qa --body 몸_메시_이름`. 검사가 실패하면 종료 코드 1로 끝나서 렌더 대기열을 멈추는 데 쓸 수 있어요.

<p align="center"><img src="assets/flow.gif" alt="튜닉 생성, 검사 통과, 줄인 튜닉은 검사 실패, 덧그리기용 마스크·깊이 출력" width="88%"></p>

## 전후 비교

<p align="center"><img src="assets/before-after.ko.png" alt="전후 비교" width="100%"></p>

몸을 뚫고 나온 옷을 그대로 렌더한 그림(왼쪽)과 `model_qa.run_all()` 판정을 옆에 붙인 그림(오른쪽)이에요. 실패한 검사 3개를 0.7초에 찾았어요. 저장소의 렌더로 만들어요: `blender -b --factory-startup --python analysis/make_renders.py` 다음 `python analysis/before_after.py`.

## 🤔 왜 만들었나요

옷이 몸 안으로 파고들거나, 팔을 움직이면 어깨 이음매가 벌어지거나, 바지가 튜닉을 뚫고 보이는 문제는 숫자로 찾으면 싸고, 한 시간 렌더한 뒤에 찾으면 비싸요. 이 스크립트 세 개는 캐릭터 제작 작업에서 나왔고, 여기서는 정리하고 영어로 옮기고 다운로드 에셋 없이 명령줄로 돌아가게 만들었어요.

| 스크립트 | 하는 일 | 명령 |
|---|---|---|
| 🧵 `bcqa/garment.py` | 몸 피부에서 한 덩어리 튜닉과 허리띠를 만들고 뼈 가중치를 복사해요. 열릴 어깨 이음매가 없어요 | `cli.py -- fit` |
| 🔬 `bcqa/model_qa.py` | 옷 파고듦, 몸통 덮임, 옷 크기, 구멍, 겹옷, 천 조각 면 수, 턴어라운드 시트 | `cli.py -- qa` |
| 🎨 `bcqa/overpaint.py` | ComfyUI(깊이 ControlNet + 마스크)로 렌더의 캐릭터 영역만 덧그리고, 형광 깨짐 결과는 버려요 | `python overpaint.py` |
| 🖼️ `bcqa/passes.py` | `overpaint.py`에 필요한 원본·마스크·깊이·경계 상자를 렌더해요 | `cli.py -- passes` |
| 🧍 `bcqa/demo.py` | Mixamo 이름 리그의 절차적 마네킹, 바지, 셀프테스트용 문제 심기 도구예요 | `cli.py -- demo` |

## 🚀 설치

<p align="center"><img src="assets/terminal.gif" alt="demo, 종료 코드 1이 나오는 qa, selftest의 실제 출력" width="88%"></p>

```sh
git clone https://github.com/Cray5TP/blender-character-qa
cd blender-character-qa
blender -b --factory-startup --python selftest.py        # 약 1분, CPU만
```

pip 설치는 없어요. Blender 도구는 Blender 5.x만 있으면 돼요. `overpaint.py`는 Pillow가 있는 일반 Python에서 돌고, 직접 띄운 ComfyUI 서버와 통신해요(셀프테스트는 가짜 서버로 검사하니 GPU 없이도 확인돼요).

```sh
# 데모 캐릭터 만들기 → 튜닉 입히기 → 검사 → 덧그리기 입력 렌더
blender -b --factory-startup --python bcqa/cli.py -- demo --out demo.blend --plant nogarment
blender -b demo.blend --python bcqa/cli.py -- fit --out fitted.blend
blender -b fitted.blend --python bcqa/cli.py -- qa --json report.json --sheet sheet.png
blender -b fitted.blend --python bcqa/cli.py -- passes --out shot.png
python bcqa/overpaint.py shot.png "a woman in a green wool coat, 35mm photo" --server http://127.0.0.1:8188
```

`--plant poke|short|hole|bulge`는 문제 하나를 심은 장면을 만들어요. 이 장면에 `qa`를 돌리면 걸린 수치와 함께 실패해요.

## 📊 결과

2026-12-14, Windows 11, CPU만, Blender 5.3.0과 5.2.4 LTS, 절차적 마네킹(몸 정점 11,746개, 튜닉 정점 6,070개)으로 쟀어요. `python analysis/run_all.py <blender.exe> [<blender.exe> ...]`로 전부 다시 잴 수 있고, 원시 수치는 [`analysis/results.json`](analysis/results.json)과 옆의 셀프테스트 로그에 있어요.

- **재현율 13/13, 오탐 0/6 (두 버전 모두).** 심은 문제는 튜닉을 몸 안으로 12% 줄이기, 튜닉 찌그러뜨리기(맞춤 깨짐), 어깨 구멍, 바지가 튜닉을 6 cm 뚫고 나옴(각각 체형 3가지), 옷 없음이에요. 매번 잡아야 할 검사가 실제로 실패했어요.
- **검출 한계.** 4% 축소, 5 cm 구멍, 2 cm 돌출은 잡고, 3%, 3 cm, 1 cm는 못 잡아요. 일부러 그렇게 정한 기준(파고듦 3%, 노출 1%, 겹침 1%) 때문이에요.
- **속도.** 새로 만든 장면의 검사는 중앙값 5.3.0에서 0.79초(최대 1.04초), 5.2.4에서 0.80초(최대 0.84초)예요. `make_tunic` 호출 전체는 0.44초, 0.47초고요. 느린 쪽은 렌더예요. 270x405 4방향 턴어라운드 시트(Eevee, 16샘플)는 5.6초와 7.5초, 512x512 덧그리기 입력 3장은 2.6초와 5.5초 걸렸어요. 이 저장소의 모든 그림은 한 장에 1~4초짜리 렌더로 만들었고 합쳐도 10분이 훨씬 안 돼요.

<table><tr>
<td width="50%"><img src="assets/fig1-matrix.ko.png" alt="그림 1 검출 표"><br><sub><b>그림 1</b> 심은 문제 x 체형, 두 Blender 버전 모두 13개 중 13개 검출, 정상 6개 통과.</sub></td>
<td width="50%"><img src="assets/fig2-sensitivity.ko.png" alt="그림 2 검출 한계"><br><sub><b>그림 2</b> 아직 잡히는 가장 작은 문제: 4% 축소, 5 cm 구멍, 2 cm 돌출.</sub></td>
</tr><tr>
<td><img src="assets/fig3-time.ko.png" alt="그림 3 시간"><br><sub><b>그림 3</b> 검사는 1초 미만이고 렌더가 시간을 가장 많이 써요. 파랑 5.3.0, 주황 5.2.4.</sub></td>
<td><img src="assets/fig4-sheet.ko.png" alt="그림 4 턴어라운드 시트"><br><sub><b>그림 4</b> <code>qa --sheet</code>가 쓰는 턴어라운드 시트.</sub></td>
</tr></table>

## ⚙️ 동작 방식

- **`make_tunic(body, rig)`** 는 가장 센 뼈가 몸통·팔 뼈인 몸 정점만 남기고, 형태 키가 반영된 노멀 방향으로 1.4 cm(몸통)·1.0 cm(팔) 띄운 뒤, 둥근 목 트임을 내고 작은 구멍을 막아요. 그다음 엉덩이 고리에서 14단 치마를 키워요. 치마 고리마다 다리(그리고 리그에 이미 입힌 옷)로 광선을 쏴서 가장 바깥 면보다 2 cm 바깥에 놓아요. 뼈 가중치는 몸에서 복사하니 튜닉이 몸과 똑같이 움직여요. `mesh_report()`는 열린 고리 수(4가 정상), 비다양체 변, 가장자리 톱니를 돌려줘요.
- **`run_all(body)`** 는 아래 검사를 첫 실패에서 멈추지 않고 모아서 보고해요.

  | 검사 | 실패 조건 | 기준 |
  |---|---|---|
  | `person` | 옷 높이가 몸의 25% 미만이거나, 옷 정점의 3% 넘게 몸 안으로 2 mm 넘게 들어갔거나, 몸통 정점의 90% 미만만 옷 3 cm 안에 있을 때 | `MIN_GARMENT`, `MAX_POKE`, `MIN_COVER` |
  | `exposure` | 8방향 x 2높이에서 쏜 광선이 옷 없이 몸통·위팔 정점에 닿는 시선이 1%를 넘을 때(목 트임 제외) | `MAX_EXPOSED` |
  | `layering` | 밑단 위에서 속옷(바지)이 겉옷(튜닉)을 거치지 않고 보일 때 | `MAX_EXPOSED` |
  | `check_patch` | 절차적으로 만든 천 조각의 면이 설계의 97% 미만일 때 | `MIN_PATCH` |

- **`overpaint.py`** 는 GPU 메모리가 비길 기다렸다가 화면 전체를 가볍게, 그다음 캐릭터 상자를 1024 px로 덧그리고, 부드럽게 만든 마스크 안만 붙여요. 마스크 안 형광 초록·청록 픽셀이 2%를 넘는 결과는 씨앗을 바꿔 한 번 더 만들고, 그래도 깨지면 저장하지 않아요.

## 🛠️ 바꿔 쓰기

- `--prefix`로 뼈 이름 접두사를 바꿔요(기본 `mixamorig:`). `--garments tunic,pants`로 옷 오브젝트를 이름 규칙(`tunic`, `pants`, `robe`, `hood`, `dress`, `suit`, `shirt` 포함) 대신 직접 지정할 수 있어요.
- 기준값과 띄우는 거리는 `model_qa.py`, `garment.py` 맨 위의 상수예요.
- Blender 안의 Python에서는 `from bcqa import garment, model_qa` 한 뒤 `garment.make_tunic(body, rig)`, `model_qa.run_all(body)`를 부르면 돼요.

## ⚠️ 한계

- **데모는 점토 마네킹이에요**(손은 덩어리, 얼굴 없음). `garment.py`는 Mixamo 뼈 이름과 `body` 버텍스 그룹이 있는 MakeHuman/MPFB 몸을 위해 썼는데, 이번 공개판에서는 마네킹으로만 시험했어요.
- **QA가 보지 않는 것**: 손·손가락, 텍스처, UV, 리그 변형, 기준 대비 크기. 현재 자세만 봐요.
- **재현율은 제가 직접 심은 문제로 쟀어서** 낙관적이에요. 실제로 깨진 옷의 독립 표본은 없고, 기준값도 이 체형 계열에 맞춰 잡았어요.
- **`overpaint.py`는 가짜 ComfyUI 서버로만 검증했어요**(마스크 안에만 붙는지, 형광 결과 재시도, 깨진 결과 저장 거부). 이번 공개판에서 실제 확산 모델은 돌리지 않았으니 그림 품질은 재지 않았어요.
- 튜닉만 만들어요(`demo.py`의 `make_pants`는 데모용). 애드온 패널은 아직 없고 명령줄만 있어요. 한 대의 PC, 한 OS, Blender 5.2.4와 5.3.0에서만 시험했어요.
- 원본 스크립트에서 뺀 것: 특정 색 천의 색 유지 검사, 프로젝트 전용 렌더 스크립트.

## ⭐ 도움이 됐다면

저장소에 별을 눌러 주세요. 검사는 통과했는데 이상해 보이는 캐릭터가 있으면 그 QA 보고서를 이슈로 남겨 주세요. 가장 쓸모 있는 시험 사례예요.

## 📄 라이선스

MIT. 다운로드한 것은 없어요. [CREDITS.md](CREDITS.md)를 보세요.
