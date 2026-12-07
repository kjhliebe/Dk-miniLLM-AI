# 🥚 DK-Tamagotchi-AI

저사양 미니PC에서 돌아가는 **다마고치형 백지 미니 AI 키우기** v0.1

![화면](docs/preview.png)

사전학습 가중치가 하나도 없는 47만 파라미터 GPT를 랜덤 초기화로 태어나게 하고,
밥(=학습 스텝)을 주면 조금씩 말을 배웁니다. Loss(오차율)가 내려가면
🥚 알 → 🐣 옹알이 → 🐛 첫 단어 → 🐥 두 단어 → 🐔 문장 → 🦖 말대꾸 순으로 진화합니다.

- **CPU만으로 동작** (GPU 불필요, i5-8250U / 16GB 미니PC 기준)
- **한국어 자모 토크나이저**: `ㅇㅏㄴ` → `안` 조립 과정을 화면에서 실시간으로 보여 줍니다
- **웹 UI 하나로 전부**: 밥 주기, 자동 학습, 말 걸기, 체크포인트, 인터뷰 비교, 9:16 쇼츠 뷰
- **소설만 바꿔 끼우면 다른 AI**: `data/` 폴더에 `.txt` 를 넣거나 웹에서 업로드

---

## 1. 실행 방법 (윈도우 10 미니PC)

1. [Python 3.10 이상](https://www.python.org/downloads/)을 설치합니다.
   설치 화면에서 **Add python.exe to PATH** 를 꼭 체크하세요.
2. 이 폴더에서 **`run.bat` 을 더블클릭**합니다.
3. 처음 한 번만 패키지를 설치하느라 3~10분 걸립니다. 그 뒤로는 바로 켜집니다.
4. 잠시 뒤 브라우저가 자동으로 열립니다. → `http://127.0.0.1:5000`

> 포트를 바꾸고 싶으면 `run.bat` 대신 명령 창에서
> `set DK_PORT=8080 && .venv\Scripts\python.exe app.py`

### 리눅스 / 맥

```bash
./run.sh            # 또는 python3 app.py
```

### 직접 실행 / 테스트

```bash
python -m venv .venv
.venv\Scripts\activate          # 리눅스·맥: source .venv/bin/activate
pip install -r requirements.txt
pip install pytest httpx        # 테스트용
python app.py --no-open         # 브라우저 없이 실행
python -m pytest -q             # 테스트 53개
```

---

## 2. 화면 사용법

| 버튼 | 하는 일 |
| --- | --- |
| 🍚 +100 / 🍱 +500 / 🍗 +1000 | 그만큼 학습 스텝을 줍니다 (밥) |
| ▶ 자동 학습 | 누를 때까지 계속 학습합니다 (다시 누르면 정지) |
| 💾 저장 | 지금 상태를 `checkpoints/` 에 저장 |
| 🔄 초기화 | 알 상태(랜덤 초기화)로 되돌립니다. 체크포인트 파일은 남습니다 |
| 말 걸기 | 입력한 말 뒤에 아기 AI가 이어 말합니다. 아래 '자모 조립' 칸에서 `ㅇ → ㅇㅏ → ㅇㅏㄴ → 안` 과정이 보입니다 |
| 창의력 슬라이더 | 0이면 항상 같은 대답, 높을수록 엉뚱합니다 |
| 📱 9:16 쇼츠 뷰 | 유튜브 쇼츠 녹화용 세로 화면으로 전환 |
| 학습 데이터 | `data/` 의 `.txt` 선택 또는 새 파일 업로드 |

### 진화 단계 (Loss 기준)

| 단계 | Loss | 모습 |
| --- | --- | --- |
| 🥚 알 | 4.0 초과 | 랜덤 초기화. 아무것도 모름 |
| 🐣 옹알이 | 3.2 ~ 4.0 | 자모를 흉내 냄 |
| 🐛 첫 단어 | 2.6 ~ 3.2 | 한 글자~짧은 단어 |
| 🐥 두 단어 | 2.0 ~ 2.6 | 두어 단어를 붙임 |
| 🐔 문장 | 1.6 ~ 2.0 | 문장처럼 이어 말함 |
| 🦖 말대꾸 | 1.6 미만 | 거의 외운 상태 |

화면의 Loss는 최근 값의 지수이동평균(EMA)이라 조금 늦게 따라옵니다.
그래프에는 원본 Loss(연한 선)와 EMA(진한 선)가 함께 그려집니다.

### 마일스톤 인터뷰

0, 100, 500, 1000, 2000, 5000, 10000 스텝에 도달하면 **같은 질문 5개**
(`안녕?`, `배고파`, `오늘 어때?`, `넌 누구야?`, `잘 자`)를 자동으로 물어
답을 `snapshots/interview.json` 에 저장합니다. 화면 아래 표에서 스텝별 답을
나란히 비교할 수 있습니다. 알 상태에서는 `ㅄㅞㅇㅇs''4z...` 같은 자모 수프가 나오고,
자랄수록 문장에 가까워집니다.

---

## 3. 학습 데이터 바꾸기 (내 소설 먹이기)

1. `.txt` 파일을 **UTF-8** 로 저장합니다. (메모장: 다른 이름으로 저장 → 인코딩 UTF-8)
2. `data/` 폴더에 넣습니다. **코드는 고칠 필요 없습니다.**
3. 화면의 `학습 데이터` 목록에서 고르고 **적용**을 누릅니다.
   또는 웹에서 `📄 새 .txt 올리기` 로 바로 올려도 됩니다.

기본으로 두 개가 들어 있습니다.

- `data/sample_novel.txt` — 소설풍 한국어 30KB 이상 (약 13,000자)
- `data/sample_fishing.txt` — 바다 낚시 안내문

> 데이터를 바꿔도 지금까지 자란 가중치는 그대로입니다. 완전히 새로 키우려면 🔄 초기화.
> 파일은 200자 이상이어야 하고, 최대 8MB까지 올릴 수 있습니다.

---

## 4. 어떻게 만들었나

### 모델 (`dk_tamagotchi/model.py`)

| 항목 | 값 |
| --- | --- |
| 구조 | decoder-only 트랜스포머 (GPT와 같은 구조) |
| 층 / 헤드 / 차원 | 4 / 4 / 96 |
| 문맥 길이 | 128 토큰 |
| 파라미터 | 약 459,840개 |
| 초기화 | 랜덤 (사전학습 가중치 없음) |
| 옵티마이저 | AdamW, lr 1e-4, grad clip 1.0 |
| 배치 | 16 × 96 토큰 |

`torch.set_num_threads` 로 CPU 스레드를 조절합니다. 기본값은 `min(4, 코어수)` 이고,
환경변수 `DK_NUM_THREADS` 또는 화면의 `설정 → CPU 스레드` 로 바꿀 수 있습니다.

### 토크나이저 (`dk_tamagotchi/tokenizer.py`)

한글 음절을 초성·중성·종성으로 나눠 3토큰으로 만들고, 다시 조립합니다.
받침이 없는 음절은 `받침없음` 토큰으로 명시해 `아` 와 `안` 이 헷갈리지 않습니다.

| 구성 | 개수 |
| --- | --- |
| 초성 / 중성 / 종성 | 19 / 21 / 28 |
| 영문 소문자 (대문자는 소문자로 정규화) | 26 |
| 숫자 | 10 |
| 문장부호·공백·줄바꿈 | 10 |
| 특수 토큰 (PAD/UNK/BOS) | 3 |
| **합계** | **117** |

`ㅋㅋㅋ`, `ㅠㅠ` 같은 홀로 쓰인 자모도 그대로 복원됩니다.

### 서버 (`app.py`)

FastAPI + 정적 HTML/CSS/JS 한 벌. 학습은 백그라운드 스레드에서 돌고,
화면은 0.9초마다 `/api/state` 를 읽어 갱신합니다.

주요 API

```
GET  /api/state              현재 상태(스텝, Loss, 단계, 그래프, 인터뷰, 체크포인트)
POST /api/feed               {"steps": 100}
POST /api/auto               {"on": true}
POST /api/chat               {"prompt": "안녕?", "max_new_tokens": 34, "temperature": 0.9}
GET  /api/datasets           data/ 목록
POST /api/datasets/select    {"name": "sample_novel.txt"}
POST /api/datasets/upload    multipart file
POST /api/checkpoints/save   {"label": "수동 저장"}
POST /api/checkpoints/load   {"name": "step000500_....pt"}
POST /api/reset
POST /api/settings           {"num_threads": 4}
GET  /api/tokenize?text=안녕   자모 분해/조립 미리보기
```

---

## 5. 폴더 구조

```
DK-Tamagotchi-AI/
├── run.bat                 윈도우 더블클릭 실행
├── run.sh                  리눅스/맥 실행
├── app.py                  FastAPI 서버 + 실행 진입점
├── requirements.txt
├── dk_tamagotchi/
│   ├── tokenizer.py        한글 자모 토크나이저
│   ├── model.py            초소형 GPT
│   ├── data.py             data/*.txt 읽기·업로드
│   └── engine.py           학습 루프·진화 단계·인터뷰·체크포인트
├── static/
│   ├── index.html
│   ├── style.css
│   └── app.js              6단계 픽셀 캐릭터(SVG)와 화면 로직
├── data/
│   ├── sample_novel.txt    기본 소설 (30KB+)
│   └── sample_fishing.txt
├── snapshots/
│   └── interview.json      마일스톤 인터뷰 기록
├── checkpoints/            저장한 모델 (git 제외)
└── tests/                  pytest 53개 (토크나이저·모델·엔진·API)
```

---

## 6. 성능 참고

- 100 스텝 ≈ 7초 (4스레드 CPU 컨테이너 기준) → 1 스텝 ≈ 70ms
- 알 상태(Loss 4.77)에서 100스텝이면 옹알이 근처, 1000스텝이면 말대꾸 근처까지 갑니다.
- 처음 실행 때 3~4초 정도 걸립니다 (모델 생성 + 알 상태 인터뷰).

## 7. 문제 해결

| 증상 | 해결 |
| --- | --- |
| `Python 이 없습니다` | Python 설치 후 PATH 체크, 창을 다시 열고 run.bat 재실행 |
| 패키지 설치 실패 | 인터넷 확인. 사내망이면 `pip install torch --index-url https://download.pytorch.org/whl/cpu` |
| 한글이 깨져 보임 | `.txt` 를 UTF-8 로 저장 (CP949 는 거부됩니다) |
| 브라우저가 안 열림 | 직접 `http://127.0.0.1:5000` 접속 |
| 포트가 사용 중 | `set DK_PORT=5001 && .venv\Scripts\python.exe app.py` |

---

MIT License · 만든 사람: 김정훈 (@kjhliebe)

> 참고: 이 코드는 GitHub 저장소 `kjhliebe/Dk-miniLLM-AI` 에 올려 두었습니다.
> 프로젝트 이름은 DK-Tamagotchi-AI 이고, 폴더 이름은 자유롭게 바꿔도 됩니다.
