# -*- coding: utf-8 -*-
"""아침 날씨 카드 8장용 GPT 배경 만들기 (GitHub Actions에서 실행)

1) 웹 검색이 되는 OpenAI 모델로 오늘 한국 날씨 요약 + 카드 8장 장면 문장(JSON)
2) GPT 이미지 모델로 8장 생성 → 1080x1080 JPG로 bg/YYYYMMDD/ 에 저장
   01_cover 02_issue 03_map_am 04_map_pm 05_temps 06_life 07_outfit 08_greet
한 장이 실패해도 나머지는 계속 만듭니다. 실패한 카드는 Claude 쪽에서 기존 사진으로 대신해요.
"""
import base64, io, json, os, re, sys, time
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import requests
from PIL import Image

KEY = os.environ.get("OPENAI_API_KEY", "").strip()
if not KEY:
    sys.exit("OPENAI_API_KEY가 없어요. 저장소 Settings → Secrets and variables → Actions에 넣어 주세요.")

TEXT_MODEL = os.environ.get("TEXT_MODEL") or "gpt-5-mini"
IMAGE_MODEL = (os.environ.get("IMAGE_MODEL") or "").strip()   # 비우면 계정에서 쓸 수 있는 최신 이미지 모델 자동 선택
IMAGE_QUALITY = os.environ.get("IMAGE_QUALITY") or "medium"   # low / medium / high
API = "https://api.openai.com/v1"
H = {"Authorization": f"Bearer {KEY}", "Content-Type": "application/json"}

now = datetime.now(ZoneInfo("Asia/Seoul"))
YMD = (os.environ.get("BG_DATE") or "").strip() or now.strftime("%Y%m%d")
day = datetime.strptime(YMD, "%Y%m%d")
DATE_KO = f"{day.year}년 {day.month}월 {day.day}일 {'월화수목금토일'[day.weekday()]}요일"
OUT = Path("bg") / YMD
OUT.mkdir(parents=True, exist_ok=True)

# 카드별 장면 기준 + '이슬묘 날씨 매거진 스타일' 예시(그날 날씨에 맞게 바꿔 씀)
# v2(2026-12-01): 밝고 따뜻한 반일러스트풍, 사물은 가장자리에만, 가운데 60%는 밝게 비움
CARDS = [
    ("01_cover",  "표지: 오늘 날씨를 한눈에 보여 주는 한국 풍경. 도시 스카이라인·강은 아래쪽 가장자리에 낮게, 나뭇가지는 왼쪽 위 모서리에만. 가운데와 위쪽은 밝게 빛나는 하늘",
     "Luminous winter sunrise over the Han River and Seoul, Namsan Tower small on a low hill, the skyline kept low along the bottom edge, frosted branches framing only the upper-left corner, glowing peach and lavender sky filling the bright, empty center"),
    ("02_issue",  "핵심 이슈: 오늘 가장 큰 날씨 이슈를 상징하는 하늘. 서리 낀 가지·풀은 왼쪽·오른쪽 가장자리에만, 가운데는 밝은 하늘",
     "Soft pastel sky with gentle sunbeams, frosted branches and sparkling ice crystals only along the left and right edges and bottom corners, a luminous, airy, nearly empty center with soft bokeh glow"),
    ("03_map_am", "지도(오전) 배경: 가운데에 흰 지도가 올라가므로 서리 나무·먼 산은 왼쪽·오른쪽 끝과 아래쪽에만, 가운데는 아주 밝고 비어 있게",
     "Frost-covered white trees standing only at the far left and right edges, low distant mountains along the bottom, sparkling snowy field at the bottom edge, pale blue to soft peach morning sky filling a very bright, empty center"),
    ("04_map_pm", "지도(오후) 배경: 03과 다른 장소. 황금빛 갈대는 왼쪽 아래·오른쪽 아래 모서리에만, 해와 노을빛은 가장자리 쪽, 가운데는 밝고 비어 있게",
     "Golden sunset glow over a calm lake, tall glowing golden reeds only in the lower-left and lower-right corners, low hills on the horizon near the bottom, warm amber and cream light filling a bright, empty center"),
    ("05_temps",  "지역별 기온 배경: 계절 잎·가지 접사는 왼쪽 위·왼쪽 가장자리에만, 나머지는 크림빛 보케",
     "Close-up of glowing golden-orange leaves with delicate frost entering only from the upper-left corner and left edge, the rest a soft creamy warm bokeh glow, bright and airy, shallow depth of field"),
    ("06_life",   "생활 날씨 배경: 등대·바위·파도 같은 오늘 생활 이슈가 느껴지는 해안을 오른쪽 가장자리와 아래쪽에만, 가운데는 밝은 하늘과 잔잔한 빛",
     "Bright Korean coastline, a white lighthouse on rocks at the far right edge, gentle sparkling waves along the bottom edge, soft luminous sky with light clouds filling the empty center, fresh and clear"),
    ("07_outfit", "옷차림 배경: 니트·목도리·머그컵 같은 오늘 날씨 소품을 왼쪽 아래·오른쪽 아래 모서리에만, 가운데는 햇살 드는 밝은 창가 빛",
     "Cozy still life with a cream cable-knit sweater in the lower-left corner and a steaming ceramic mug with pinecones in the lower-right corner, warm golden window light and soft bokeh filling the bright, empty center"),
    ("08_greet",  "인사 카드 배경: 따뜻한 아침 창가. 커튼·마른 가지 화병 같은 소품은 양옆 가장자리에만, 가운데는 부드러운 빛",
     "Warm, gentle morning by a window, sheer curtain glowing at the left edge, a small vase of dried winter branches at the lower-right corner, soft golden light and creamy bokeh filling a calm, bright, empty center"),
]

# 공통 스타일: 저장소 맨 위에 style.txt가 있으면 그 내용을 씀(코드 수정 없이 바꾸기)
MASTER_STYLE = """Create a luminous, dreamy seasonal weather card background in a soft, polished semi-illustrated style
(like a glowing digital painting blended with photography, not a plain documentary photo).
Square composition, 1:1 aspect ratio. Bright, high-key, warm and cheerful: golden sunlight glow, soft sunbeams,
sparkling frost or dew, creamy bokeh, gentle pastel palette (peach, cream, honey gold, soft sky blue, lavender).
Never gloomy, dark, muddy or grey. Even on rainy, snowy or overcast days keep the picture bright and pretty:
show the weather through gentle details (light rain streaks or falling snowflakes near the edges, soft puffy clouds)
with warm light still breaking through.
FRAME COMPOSITION (most important): place all detailed subjects (branches, leaves, reeds, buildings, rocks, objects)
only along the outer edges and corners of the square, like a decorative frame. Keep the central 60% of the image
soft, bright, airy and almost empty (glowing sky, light mist or soft bokeh) so white text panels can sit there.
The center should be the lightest part of the image.
No text, no typography, no letters, no numbers, no logos, no watermark, no icons, no frames, no borders,
no graphic panels, no UI elements, no people, no faces."""
_style_file = Path("style.txt")
STYLE = _style_file.read_text(encoding="utf-8").strip() if _style_file.exists() and _style_file.read_text(encoding="utf-8").strip() else MASTER_STYLE
CALM = "White text panels will cover most of the center, so keep the center especially bright, smooth and empty, and keep every detailed subject at the very edges and corners."
CALM_CARDS = {"03_map_am", "04_map_pm", "05_temps", "06_life", "07_outfit", "08_greet"}


def responses(prompt, use_search=True):
    body = {"model": TEXT_MODEL, "input": prompt}
    if use_search:
        body["tools"] = [{"type": "web_search"}]
    r = requests.post(f"{API}/responses", headers=H, json=body, timeout=300)
    if r.status_code >= 400:
        raise RuntimeError(f"responses {r.status_code}: {r.text[:300]}")
    j = r.json()
    if j.get("output_text"):
        return j["output_text"]
    texts = []
    for item in j.get("output", []):
        if item.get("type") == "message":
            for c in item.get("content", []):
                if c.get("type") == "output_text":
                    texts.append(c.get("text", ""))
    return "\n".join(texts)


def get_scenes():
    guide = "\n".join(f'- "{k}": {d}\n  스타일 예시(맑은 겨울날 기준): {ex}' for k, d, ex in CARDS)
    prompt = f"""오늘은 {DATE_KO}(한국시간)입니다. 웹 검색으로 기상청·주요 언론의 오늘 한국 날씨 예보를 확인하세요.
그다음 아래 JSON 하나만 출력하세요(설명·코드블록 없이).
{{
  "summary": "오늘 한국 날씨 요약(한국어 2~3문장: 하늘, 비/눈, 기온, 특보·이슈)",
  "kind": "snow | rain | cloudy | sun 중 하나",
  "scenes": {{ "01_cover": "영어 장면 문장", ... "08_greet": "영어 장면 문장" }}
}}
장면 문장(영어, 각 40~70단어) 규칙:
{guide}
- 예시는 '이슬묘 날씨 매거진 스타일'의 구도·색감 참고용이에요. 가장자리 배치와 밝고 따뜻한 색감은 꼭 지키고, 계절감과 날씨 표현은 오늘 실제 날씨로 바꾸세요(예: 비 오는 날이면 가장자리 쪽 가벼운 빗줄기와 물방울, 그래도 구름 사이로 따뜻한 빛. 눈이 없으면 눈 대신 서리나 마른 풀).
- 화면이 어둡거나 칙칙한 회색이 되면 안 돼요. 흐린 날도 밝은 크림빛·파스텔 하늘로.
- 자세한 사물(나무, 가지, 잎, 건물, 바위, 소품)은 반드시 가장자리와 모서리에만 두고, 가운데 60%는 밝고 비어 있게. 장면 문장에 어느 가장자리에 무엇을 둘지 적으세요.
- 글자·숫자·간판·인물·얼굴·로고 없음.
- 오늘 실제 날씨(비/눈/맑음/흐림, 계절, 시간대)에 맞출 것. 8장이 서로 다른 장면이 되게."""
    for attempt in range(2):
        try:
            txt = responses(prompt, use_search=True)
            m = re.search(r"\{.*\}", txt, re.S)
            data = json.loads(m.group(0))
            sc = data.get("scenes", {})
            if all(k in sc and sc[k].strip() for k, _, _ in CARDS):
                return data
            print("장면 문장이 일부 빠짐, 다시 시도", file=sys.stderr)
        except Exception as e:
            print(f"날씨 요약 실패({attempt + 1}): {e}", file=sys.stderr)
            time.sleep(5)
    # 실패하면 계절만 반영한 기본 장면으로 계속
    season = {12: "early winter", 1: "winter", 2: "late winter"}.get(day.month, "season-appropriate")
    base = f"a calm {season} morning in Korea"
    return {"summary": "(날씨 요약 실패: 기본 장면 사용)", "kind": "",
            "scenes": {k: f"{ex}. Adapt to {base}" for k, d, ex in CARDS}}


PREFER = ["gpt-image-2", "gpt-image-1.5", "gpt-image-1", "gpt-image-1-mini", "dall-e-3"]


def pick_image_models():
    """계정에서 쓸 수 있는 이미지 모델 목록(좋은 순서). IMAGE_MODEL이 있으면 맨 앞."""
    found = []
    try:
        r = requests.get(f"{API}/models", headers=H, timeout=60)
        ids = [m["id"] for m in r.json().get("data", [])]
        imgs = [i for i in ids if i.startswith("gpt-image") or i.startswith("dall-e")]
        print("쓸 수 있는 이미지 모델:", imgs or "(목록에 없음)")
        others = sorted([i for i in imgs if i not in PREFER], key=lambda i: (not i.startswith("gpt-image"), i), reverse=False)
        newest_first = sorted([i for i in others if i.startswith("gpt-image")], reverse=True) + [i for i in others if not i.startswith("gpt-image")]
        found = [m for m in PREFER if m in imgs] + newest_first
    except Exception as e:
        print("모델 목록 확인 실패:", e, file=sys.stderr)
    order = ([IMAGE_MODEL] if IMAGE_MODEL else []) + found + PREFER
    out = []
    for m in order:
        if m and m not in out:
            out.append(m)
    return out


MODELS = []


def _gen(model, prompt):
    if model.startswith("dall-e"):
        body = {"model": model, "prompt": prompt, "size": "1024x1024", "n": 1, "response_format": "b64_json"}
    else:
        body = {"model": model, "prompt": prompt, "size": "1024x1024", "n": 1,
                "quality": IMAGE_QUALITY, "output_format": "jpeg"}
    return requests.post(f"{API}/images/generations", headers=H, json=body, timeout=300)


def make_image(prompt):
    # 모델이 없다는 오류면 다음 모델로 넘어가고, 되는 모델을 찾으면 계속 그 모델을 씀
    while True:
        model = MODELS[0]
        r = _gen(model, prompt)
        if r.status_code >= 400 and len(MODELS) > 1 and (
                "does not exist" in r.text or "model_not_found" in r.text or "invalid_value" in r.text
                or r.status_code in (403, 404)):
            print(f"{model} 사용 불가 → 다음 모델: {r.text[:160]}", file=sys.stderr)
            MODELS.pop(0)
            continue
        break
    if r.status_code >= 400:
        raise RuntimeError(f"images {model} {r.status_code}: {r.text[:300]}")
    d = r.json()["data"][0]
    raw = base64.b64decode(d["b64_json"]) if d.get("b64_json") else requests.get(d["url"], timeout=60).content
    im = Image.open(io.BytesIO(raw)).convert("RGB").resize((1080, 1080), Image.LANCZOS)
    buf = io.BytesIO()
    im.save(buf, "JPEG", quality=88, optimize=True)
    return buf.getvalue()


def main():
    MODELS.extend(pick_image_models())
    print("이미지 모델 시도 순서:", MODELS)
    data = get_scenes()
    print("요약:", data.get("summary"))
    ok, fail = [], []
    for k, _, _ in CARDS:
        f = OUT / f"{k}.jpg"
        if f.exists() and f.stat().st_size > 20000:
            ok.append(k); continue          # 수동 재실행 때 이미 만든 사진은 건너뜀
        prompt = f"{STYLE}\n\nScene: {data['scenes'][k]}" + (f"\n{CALM}" if k in CALM_CARDS else "")
        for attempt in range(2):
            try:
                f.write_bytes(make_image(prompt)); ok.append(k); print("만듦:", f); break
            except Exception as e:
                print(f"{k} 실패({attempt + 1}): {e}", file=sys.stderr); time.sleep(8)
        else:
            fail.append(k)
    data.update({"date": YMD, "text_model": TEXT_MODEL, "image_model": MODELS[0] if MODELS else "",
                 "made": ok, "failed": fail, "generated_at": datetime.now(ZoneInfo("Asia/Seoul")).isoformat()})
    (OUT / "scenes.json").write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"완료: {len(ok)}/8장, 실패: {fail or '없음'}")
    if not ok:
        sys.exit(1)


if __name__ == "__main__":
    main()
