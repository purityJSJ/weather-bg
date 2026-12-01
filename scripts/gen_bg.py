# -*- coding: utf-8 -*-
"""아침 날씨 카드 8장용 GPT 배경 만들기 (GitHub Actions에서 실행) · 이슬묘 날씨 매거진 포토 스타일"""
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
IMAGE_MODEL = (os.environ.get("IMAGE_MODEL") or "").strip()
IMAGE_QUALITY = os.environ.get("IMAGE_QUALITY") or "medium"
API = "https://api.openai.com/v1"
H = {"Authorization": f"Bearer {KEY}", "Content-Type": "application/json"}

now = datetime.now(ZoneInfo("Asia/Seoul"))
YMD = (os.environ.get("BG_DATE") or "").strip() or now.strftime("%Y%m%d")
day = datetime.strptime(YMD, "%Y%m%d")
DATE_KO = f"{day.year}년 {day.month}월 {day.day}일 {'월화수목금토일'[day.weekday()]}요일"
OUT = Path("bg") / YMD
OUT.mkdir(parents=True, exist_ok=True)

CARDS = [
    ("01_cover",  "표지: 오늘 날씨를 한눈에 보여 주는 넓은 한국 도시·시골 풍경(하늘·빛·비/눈/구름이 잘 드러나게), 왼쪽 위에서 나뭇가지가 액자처럼 들어옴",
     "A beautiful winter sunrise over Seoul, Namsan Seoul Tower in the distance, snow-covered tree branches framing the upper left corner, warm orange and pink sky, peaceful city skyline"),
    ("02_issue",  "핵심 이슈: 오늘 가장 큰 날씨 이슈(한파·비·눈·미세먼지·강풍·큰 일교차 등)를 상징하는 하늘·풍경, 왼쪽 위에서 가지가 들어옴",
     "Soft pastel blue winter sky, delicate white clouds illuminated by warm morning sunlight, frost-covered branches entering from the upper left, dreamy atmospheric landscape"),
    ("03_map_am", "지도(오전) 배경: 오늘 아침 분위기의 넓은 시골 들판과 먼 산, 가운데가 비고 단순함",
     "Frost-covered countryside, delicate white winter trees, distant rolling mountains, pale blue sky transitioning into a soft peach sunrise, tranquil Korean winter morning"),
    ("04_map_pm", "지도(오후) 배경: 오늘 오후·해 질 녘 분위기의 호수·강과 갈대, 03과 다른 장소·구도",
     "Golden sunset over a peaceful lake, tall golden reeds in the foreground, reflective water surface, distant winter mountains, warm amber sunlight"),
    ("05_temps",  "지역별 기온 배경: 계절 식물(잎·가지·열매)의 접사, 부드러운 보케, 얕은 심도",
     "Close-up of vivid orange and red maple leaves with delicate frost, soft golden sunlight passing through, beautiful creamy bokeh background, shallow depth of field, macro nature photography"),
    ("06_life",   "생활 날씨 배경: 한국의 해안·등대·항구나 거리 등 오늘 생활 이슈(바람·물결·미세먼지·건조 등)가 느껴지는 풍경, 사람 없이",
     "A beautiful Korean winter coastline, white lighthouse on rocky shore, deep blue ocean waves crashing against dark coastal rocks, bright blue sky with soft clouds, crisp atmosphere"),
    ("07_outfit", "옷차림 배경: 햇살 드는 창가의 아늑한 정물(니트·머그컵·목도리 등 오늘 날씨에 맞는 소품), 사람 없이",
     "Cozy winter still life beside a sunlit window, warm knitted blanket, ceramic mug, gentle steam rising from hot drink, warm golden afternoon light, inviting lifestyle magazine photography"),
    ("08_greet",  "인사 카드 배경: 따뜻하고 포근한 아침 창가나 고요한 풍경, 부드러운 빛, 아주 단순함",
     "Quiet warm morning by a window, soft golden light on a wooden table, a small vase with dried winter branches, blurred calm landscape outside, gentle and peaceful"),
]

MASTER_STYLE = """Create a premium seasonal weather magazine background photograph.
Square composition, 1:1 aspect ratio. Photorealistic editorial photography,
beautiful Korean seasonal landscape, cinematic lighting with soft natural sunlight
(golden-hour warmth when the weather allows; on rainy, snowy or overcast days use soft diffused light with gentle warm highlights),
delicate atmospheric depth, realistic textures, refined color grading, sophisticated photography composition.
Warm and elegant seasonal mood. High-end lifestyle magazine aesthetic.
The image must be suitable as a background for a professional weather news card.
Keep the central area relatively calm and visually uncluttered, allowing text and information panels to be placed on top later.
No text, no typography, no letters, no numbers, no logos, no watermark, no icons, no frames, no borders,
no graphic panels, no UI elements, no people, no faces."""
_style_file = Path("style.txt")
STYLE = _style_file.read_text(encoding="utf-8").strip() if _style_file.exists() and _style_file.read_text(encoding="utf-8").strip() else MASTER_STYLE
CALM = "Keep it especially simple and softly lit, with lower saturation and little fine detail, because text boxes will cover most of the image."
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
- 예시는 '이슬묘 날씨 매거진 포토 스타일'의 구도·색감 참고용이에요. 예시의 구도와 분위기는 살리되, 하늘·빛·눈/비/구름·계절감은 반드시 오늘 실제 날씨로 바꾸세요(예: 비 오는 날이면 일출 대신 비에 젖은 풍경과 부드러운 흐린 빛, 눈이 없으면 눈 대신 서리나 마른 풀).
- 모두 사진풍, 글자·숫자·간판·인물·얼굴·로고 없음.
- 03~08은 위에 반투명 글자 박스가 올라가므로 복잡한 무늬나 강한 대비 없이 차분하고 단순한 배경.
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
    season = {12: "early winter", 1: "winter", 2: "late winter"}.get(day.month, "season-appropriate")
    base = f"a calm {season} morning in Korea"
    return {"summary": "(날씨 요약 실패: 기본 장면 사용)", "kind": "",
            "scenes": {k: f"{ex}. Adapt to {base}" for k, d, ex in CARDS}}


PREFER = ["gpt-image-2", "gpt-image-1.5", "gpt-image-1", "gpt-image-1-mini", "dall-e-3"]


def pick_image_models():
    found = []
    try:
        r = requests.get(f"{API}/models", headers=H, timeout=60)
        ids = [m["id"] for m in r.json().get("data", [])]
        imgs = [i for i in ids if i.startswith("gpt-image") or i.startswith("dall-e")]
        print("쓸 수 있는 이미지 모델:", imgs or "(목록에 없음)")
        others = [i for i in imgs if i not in PREFER]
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
            ok.append(k); continue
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
