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
 
CARDS = [
    ("01_cover",  "표지: 오늘 한국 날씨를 한눈에 보여 주는 넓은 풍경(하늘·빛·비/눈/구름 상태가 잘 드러나게)"),
    ("02_issue",  "핵심 이슈: 오늘 날씨의 가장 큰 이슈(예: 한파, 비, 눈, 미세먼지, 큰 일교차)를 상징하는 장면"),
    ("03_map_am", "지도(오전) 배경: 오늘 아침 분위기의 차분한 풍경, 가운데가 비어 있고 단순함"),
    ("04_map_pm", "지도(오후) 배경: 오늘 오후 분위기의 차분한 풍경, 03과 다른 장소·구도, 단순함"),
    ("05_temps",  "지역별 기온 배경: 계절감이 느껴지는 차분한 풍경, 질감이 적고 단순함"),
    ("06_life",   "생활 날씨 배경: 오늘 날씨 속 일상의 사물이나 거리 풍경(사람 없이), 차분함"),
    ("07_outfit", "옷차림 배경: 오늘 날씨에 맞는 옷·소품이 놓인 정물이나 풍경(사람 없이), 차분함"),
    ("08_greet",  "인사 카드 배경: 따뜻하고 포근한 아침 분위기의 풍경, 부드러운 빛, 단순함"),
]
COMMON = ("photorealistic photograph, square 1:1, natural light, Korea, "
          "absolutely no text, no letters, no numbers, no signs, no people, no faces, no logos, no watermarks")
 
 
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
    guide = "\n".join(f'- "{k}": {d}' for k, d in CARDS)
    prompt = f"""오늘은 {DATE_KO}(한국시간)입니다. 웹 검색으로 기상청·주요 언론의 오늘 한국 날씨 예보를 확인하세요.
그다음 아래 JSON 하나만 출력하세요(설명·코드블록 없이).
{{
  "summary": "오늘 한국 날씨 요약(한국어 2~3문장: 하늘, 비/눈, 기온, 특보·이슈)",
  "kind": "snow | rain | cloudy | sun 중 하나",
  "scenes": {{ "01_cover": "영어 장면 문장", ... "08_greet": "영어 장면 문장" }}
}}
장면 문장(영어, 각 40~70단어) 규칙:
{guide}
- 모두 사진풍, 글자·숫자·간판·인물·얼굴·로고 없음.
- 03~08은 위에 반투명 글자 박스가 올라가므로 복잡한 무늬나 강한 대비 없이 차분하고 단순한 배경.
- 오늘 실제 날씨(비/눈/맑음/흐림, 계절, 시간대)에 맞출 것. 8장이 서로 다른 장면이 되게."""
    for attempt in range(2):
        try:
            txt = responses(prompt, use_search=True)
            m = re.search(r"\{.*\}", txt, re.S)
            data = json.loads(m.group(0))
            sc = data.get("scenes", {})
            if all(k in sc and sc[k].strip() for k, _ in CARDS):
                return data
            print("장면 문장이 일부 빠짐, 다시 시도", file=sys.stderr)
        except Exception as e:
            print(f"날씨 요약 실패({attempt + 1}): {e}", file=sys.stderr)
            time.sleep(5)
    # 실패하면 계절만 반영한 기본 장면으로 계속
    season = {12: "early winter", 1: "winter", 2: "late winter"}.get(day.month, "season-appropriate")
    base = f"a calm {season} morning in Korea"
    return {"summary": "(날씨 요약 실패: 기본 장면 사용)", "kind": "",
            "scenes": {k: f"{base}, {d}" for k, d in CARDS}}
 
 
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
    for k, _ in CARDS:
        f = OUT / f"{k}.jpg"
        if f.exists() and f.stat().st_size > 20000:
            ok.append(k); continue          # 수동 재실행 때 이미 만든 사진은 건너뜀
        prompt = f"{data['scenes'][k]}. {COMMON}"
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
 
