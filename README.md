# claude-mission

## subtitle_motion.mp4

5초짜리 자막 모션그래픽 (1920×1080, 30fps, H.264).

- 0.15–2.5s: **작은 아이디어가** / Every big change
- 2.55–4.85s: **큰 변화를 만듭니다** / starts with a small idea

글자별 튀어오름 등장, 오렌지 하이라이트 바 와이프, 글로우, 움직이는 컬러 배경·입자, 하단 진행 바.

### 다시 만들기

```bash
sudo apt-get install -y ffmpeg fonts-nanum
pip install pillow numpy
python3 motion_subtitle.py subtitle_motion.mp4
```

자막 문구는 `motion_subtitle.py`의 `CUES` 목록에서 바꿀 수 있습니다.

## bikini_motion.mp4

8.5초짜리 세로형(1080×2340, 30fps, H.264) 글자 모션그래픽: **낼 모레 47세 / 아주미의 / 흔한 비키니샷** + ⚠ 주의: 실물과는 다름ㅋ

- 0.25s: "낼 모레" 왼쪽에서 슬라이드인
- 0.7–1.55s: 숫자가 20→47 슬롯머신처럼 올라가다 **47** 도장 쾅 (화면 흔들림·플래시·별 폭발)
- 1.95s: "아주미의" 글자별 팝
- 2.55s: "흔한 비키니샷" 위에서 떨어지며 통통 바운스, 노란 물결 밑줄
- 4.9s: 하단에 노란 경고 테이프 스티커 **"⚠ 주의: 실물과는 다름ㅋ"** 철썩 (흔들림·플래시 후 대롱대롱)
- 4s~: 글자 살랑살랑, 반짝이, 하트 떠오름, 배경 천천히 줌인

### 다시 만들기

```bash
pip install pillow numpy
python3 bikini_motion.py bikini_motion.mp4
```

폰트: `fonts/` 의 Black Han Sans, Jua (SIL Open Font License). 배경: `bikini_bg.jpg`.
