# 🥚 DK-Tamagotchi-AI

저사양 미니PC에서 돌아가는 **다마고치형 백지 미니 AI 키우기** v0.2

![화면](docs/preview.png)

사전학습 가중치가 하나도 없는 47만 파라미터 GPT를 랜덤 초기화로 태어나게 하고,
밥(=학습 스텝)을 주면 조금씩 말을 배웁니다. Loss(오차율)가 내려가면
🥚 알 → 🍼 옹알이 → 🌱 첫 단어 → 🌿 두 단어 → 🌸 문장 → ⭐ 말대꾸 순으로 진화합니다.

v0.2 에서는 **동물의 숲 주민 느낌의 친구 5종**과 **동숲 마을 배경**이 들어왔습니다.
친구마다 알 무늬부터 말대꾸 왕관까지 6단계 모습이 모두 다르고, 기분에 따라
표정과 이모션(♪ ♥ ★ 💧)이 바뀝니다. → [친구 도감](docs/characters.md)

![친구 도감](docs/characters.png)

- **CPU만으로 동작** (GPU 불필요, i5-8250U / 16GB 미니PC 기준)
- **한국어 자모 토크나이저**: `ㅇㅏㄴ` → `안` 조립 과정을 화면에서 실시간으로 보여 줍니다
- **웹 UI 하나로 전부**: 친구 고르기, 밥 주기, 자동 학습, 말 걸기, 체크포인트, 인터뷰 비교, 9:16 쇼츠 뷰
- **소설만 바꿔 끼우면 다른 AI**: `data/` 폴더에 `.txt` 를 넣거나 웹에서 업로드

---

## 1. 실행 방법 (윈도우 10 미니PC)

1. [Python 3.10 이상](https://www.python.org/downloads/)을 설치합니다.
   설치 화면에서 **Add python.exe to PATH** 를 꼭 체크하세요.
2. GitHub에서 **Code → Download ZIP** 으로 받아 압축을 풉니다
   (`git clone` 도 됩니다). 파일 하나만 `Raw` 로 받으면 줄바꿈이 LF가 되어 실행되지 않습니다.
3. 이 폴더에서 **`run.bat` 을 더블클릭**합니다.
4. 처음 한 번만 패키지를 설치하느라 3~10분 걸립니다. 그 뒤로는 바로 켜집니다.
5. 잠시 뒤 브라우저가 자동으로 열립니다. → `http://127.0.0.1:5000`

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
python -m pytest -q             # 테스트 65개
```

---

## 2. 화면 사용법

| 버튼 | 하는 일 |
| --- | --- |
| 🐱 내 친구 | 냥이 · 몽실 · 토실 · 곰돌 · 개굴 중에서 고릅니다. 고른 친구는 `state.json` 과 브라우저에 저장돼 새로고침해도 그대로예요 |
| 🍚 +100 / 🍱 +500 / 🍗 +1000 | 그만큼 학습 스텝을 줍니다 (밥) |
| ▶ 자동 학습 | 누를 때까지 계속 학습합니다 (다시 누르면 정지) |
| 💾 저장 | 지금 상태를 `checkpoints/` 에 저장 |
| 🔄 초기화 | 알 상태(랜덤 초기화)로 되돌립니다. 체크포인트 파일과 고른 친구는 남습니다 |
| 말 걸기 | 입력한 말 뒤에 아기 AI가 이어 말합니다. 아래 '자모 조립' 칸에서 `ㅇ → ㅇㅏ → ㅇㅏㄴ → 안` 과정이 보입니다 |
| 창의력 슬라이더 | 0이면 항상 같은 대답, 높을수록 엉뚱합니다 |
| 📱 9:16 쇼츠 뷰 | 유튜브 쇼츠 녹화용 세로 화면으로 전환 (배경·친구가 한 화면에 들어옵니다) |
| 학습 데이터 | `data/` 의 `.txt` 선택 또는 새 파일 업로드 |
| 🍃 친구 도감 | `/gallery` — 5종 × 6단계 그림을 한 장에서 봅니다 |

### 진화 단계 (Loss 기준)

| 단계 | Loss | 모습 |
| --- | --- | --- |
| 🥚 알 | 4.0 초과 | 랜덤 초기화. 아무것도 모름 |
| 🍼 옹알이 | 3.2 ~ 4.0 | 깨진 알껍질 모자를 쓰고 자모를 흉내 냄 |
| 🌱 첫 단어 | 2.6 ~ 3.2 | 목도리를 두르고 한 글자~짧은 단어 |
| 🌿 두 단어 | 2.0 ~ 2.6 | 털모자(토실은 리본)를 쓰고 두어 단어를 붙임 |
| 🌸 문장 | 1.6 ~ 2.0 | 나뭇잎 머리핀과 책을 들고 문장처럼 이어 말함 |
| ⭐ 말대꾸 | 1.6 미만 | 왕관과 마이크를 들고 거의 외운 상태 |

### 기분 (표정 + 이모션)

| 기분 | 언제 | 화면 |
| --- | --- | --- |
| 🍼 배고파 | Loss 4.0 초과, 놀고 있을 때 | 처진 눈 + 땀방울 💧 |
| 🔥 신남 | 학습 중 Loss 가 내려갈 때 | 반짝이 눈 + 음표 ♪ 하트 ♥ 별 ★ |
| 📚 공부 중 | 학습 중 | 웃는 눈 + 음표, 마을에 나뭇잎·반짝이가 살랑 |
| 🙂 평온 | 다 배우고 쉬는 중 | 잔잔한 미소 + 음표 |
| 😴 졸려 | 10분 넘게 안 건드렸을 때 | 감은 눈 + Z |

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

### 친구 그림 (`static/characters.js`, `dk_tamagotchi/characters.py`)

- 친구 5종의 팔레트·귀·꼬리·알 무늬를 데이터로 두고, 단계별 머리/몸 크기와
  소품(알껍질 모자 → 목도리 → 털모자 → 나뭇잎 핀 + 책 → 왕관 + 마이크)을 조합해
  **SVG 30장을 코드로 그립니다.** 이미지 파일 없이 선명하고 가볍습니다.
- 기분(배고파/신남/공부 중/평온/졸려)에 따라 눈·입 모양과 이모션 레이어가 바뀝니다.
- 고른 친구는 `state.json` 의 `character` 에 남고, 브라우저 `localStorage` 에도 저장됩니다.

### 동숲 마을 배경 (`static/index.html` + `static/style.css`)

파스텔 하늘, 천천히 흐르는 구름, 겹겹이 이어지는 언덕, 사과·오렌지 나무,
울타리·우체통·들꽃·잔디 텍스처를 SVG 로 그렸습니다. 학습 중에는 나뭇잎과
반짝이가 살랑이고, 전체 UI 도 크림·우드·민트 파스텔 톤으로 맞췄습니다.

### 서버 (`app.py`)

FastAPI + 정적 HTML/CSS/JS 한 벌. 학습은 백그라운드 스레드에서 돌고,
화면은 0.9초마다 `/api/state` 를 읽어 갱신합니다.

주요 API

```
GET  /api/state              현재 상태(스텝, Loss, 단계, 기분, 친구, 그래프, 인터뷰, 체크포인트)
GET  /api/characters         친구 5종 목록 + 지금 고른 친구
POST /api/character          {"species": "frog"}  친구 고르기 (state.json 에 저장)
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
GET  /api/tokenize?text=안녕  자모 분해/조립 미리보기
GET  /gallery                친구 도감 (5종 × 6단계)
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
│   ├── characters.py       동숲 친구 5종 목록
│   └── engine.py           학습 루프·진화 단계·기분·인터뷰·체크포인트
├── static/
│   ├── index.html          화면 + 동숲 마을 배경(SVG)
│   ├── style.css           크림·우드·민트 테마, 캐릭터 애니메이션
│   ├── characters.js       친구 5종 × 6단계 SVG 생성기
│   ├── gallery.html        친구 도감 (/gallery)
│   ├── app.js              화면 로직·친구 고르기·자모 조립
│   └── favicon.svg
├── data/
│   ├── sample_novel.txt    기본 소설 (30KB+)
│   └── sample_fishing.txt
├── docs/
│   ├── preview.png         화면 미리보기
│   ├── preview-egg.png     알 화면
│   ├── preview-shorts.png  9:16 쇼츠 뷰
│   ├── characters.png      친구 도감
│   └── characters.md       친구/단계/기분 설명
├── snapshots/
│   └── interview.json      마일스톤 인터뷰 기록
├── checkpoints/            저장한 모델 (git 제외)
└── tests/                  pytest 65개 (토크나이저·모델·엔진·API·캐릭터)
```

---

## 6. 성능 참고

- 100 스텝 ≈ 7초 (4스레드 CPU 컨테이너 기준) → 1 스텝 ≈ 70ms
- 알 상태(Loss 4.77)에서 100스텝이면 옹알이 근처, 1000스텝이면 말대꾸 근처까지 갑니다.
- 처음 실행 때 3~4초 정도 걸립니다 (모델 생성 + 알 상태 인터뷰).

## 7. 문제 해결

| 증상 | 해결 |
| --- | --- |
| `[ERROR] Python not found.` | Python 설치 후 PATH 체크, 창을 다시 열고 run.bat 재실행 |
| 패키지 설치 실패 | 인터넷 확인. 사내망이면 `pip install torch --index-url https://download.pytorch.org/whl/cpu` |
| 한글이 깨져 보임 | `.txt` 를 UTF-8 로 저장 (CP949 는 거부됩니다) |
| 브라우저가 안 열림 | 직접 `http://127.0.0.1:5000` 접속 |
| 포트가 사용 중 | `set DK_PORT=5001 && .venv\Scripts\python.exe app.py` |
| 친구가 안 바뀜 | 새로고침해 보세요. `state.json` 이 지워졌다면 다시 고르면 됩니다 |

MIT License · 만든 사람: 김정훈 (@kjhliebe)

> 참고: 이 코드는 GitHub 저장소 `kjhliebe/Dk-miniLLM-AI` 에 올려 두었습니다.
> 프로젝트 이름은 DK-Tamagotchi-AI 이고, 폴더 이름은 자유롭게 바꿔도 됩니다.
