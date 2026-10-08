"""Inspector workflow prototype over precomputed validation predictions.
New-photo API and authenticated deployment are specified follow-up tasks.
"""
import html
import json
import sqlite3
import uuid
from contextlib import closing
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import streamlit as st
from PIL import Image
from core import read_json, sha256

ROOT = Path(__file__).resolve().parent
st.set_page_config(page_title="Visual inspection", layout="wide")
language = st.sidebar.selectbox("Language / Ngôn ngữ / 언어", ["vi", "en", "ko"], key="language", format_func=lambda x: {"vi": "Tiếng Việt", "en": "English", "ko": "한국어"}[x])
text = read_json(ROOT / f"locales/{language}.json")
st.title(text["app_title"])
st.caption(text["prototype_notice"] + " · " + text["viewer_notice"] + " · " + text["translation_pending"])
runs = sorted((ROOT / "runs").glob("*/predictions_validation.json"))
if not runs:
    st.info(text["empty_results"])
    st.stop()
# Developer controls stay in sidebar, not in the inspector workflow.
selected = st.sidebar.selectbox("Run", runs, key="run_choice", format_func=lambda p: p.parent.name)
run = selected.parent
predictions = read_json(selected)
identity = read_json(run / "identity.json")
manifest = [json.loads(line) for line in (ROOT / "runs/data_audit/manifest.jsonl").read_text(encoding="utf-8").splitlines()]
lookup = {r["sample_id"]: r for r in manifest}
sample = st.selectbox(text["photo"], range(len(predictions)), key="inspection_choice", format_func=lambda i: predictions[i]["sample_id"])
p = predictions[sample]
image = Image.open(p["image_path"]).convert("RGB")
amap = np.load(p["map_path"], allow_pickle=False)
cut = read_json(run / "threshold.json")["patch"]
highlight = amap > cut
rgb = np.asarray(image).copy()
rgb[highlight] = (rgb[highlight].astype(float) * .55 + np.array([255, 75, 30]) * .45).astype(np.uint8)
left, middle, right = st.columns([1, 1, 1])
left.image(image, caption=text["original"], width="stretch")
middle.image(rgb, caption=text["suspected_region"], width="stretch")
ref = lookup.get(p["reference_sample_id"])
if ref:
    right.image(ref["image_path"], caption=text["normal_reference"], width="stretch")
st.warning(text["review_warning"])
st.write(text[p["suggested_state"]])
with st.form("inspection_review"):
    prefix = run.name + ":" + p["sample_id"] + ":"
    part = st.text_input(text["part"], value=lookup[p["sample_id"]]["product_family"], key=prefix+"part")
    lot = st.text_input(text["lot"], key=prefix+"lot")
    reviewer = st.text_input(text["reviewer"], key=prefix+"reviewer")
    codes = ["unknown", "normal", "scratch", "dent", "burr", "spot", "other"]
    defect = st.selectbox(text["defect_type"], codes, key=prefix+"defect_type", format_func=lambda c: text[c])
    note = st.text_area(text["note"], max_chars=2000, key=prefix+"note")
    confirmed = st.checkbox(text["confirm"], key=prefix+"confirmed")
    save = st.form_submit_button(text["save_report"])
if save:
    if not reviewer.strip() or not confirmed or defect == "unknown":
        st.error(text["review_warning"])
    else:
        report_id = str(uuid.uuid4())
        payload = {"schema_version": "1.0.0", "report_id": report_id,
            "created_at": datetime.now(timezone.utc).isoformat(), "sample_id": p["sample_id"], "language": language,
            "part": part, "lot": lot or None, "reviewer_id": reviewer,
            "ai_suggested_state": p["suggested_state"], "human_defect_type": defect, "human_note": note,
            "review_state": "reviewed", "cause_status": "not_determined", "source_ids": [],
            "run_fingerprint": identity["fingerprint"], "image_sha256": lookup[p["sample_id"]]["image_sha256"],
            "locale_sha256": sha256(ROOT / f"locales/{language}.json"),
            "review_identity_scope": "self-entered prototype identity; not authenticated approval"}
        folder = ROOT / "records"
        folder.mkdir(exist_ok=True)
        with closing(sqlite3.connect(folder / "reviews.sqlite")) as db:
            with db:
                db.execute("CREATE TABLE IF NOT EXISTS reviews (id TEXT PRIMARY KEY, created_at TEXT NOT NULL, payload TEXT NOT NULL)")
                db.execute("INSERT INTO reviews VALUES (?, ?, ?)", (report_id, payload["created_at"], json.dumps(payload, ensure_ascii=False)))
        # HTML escapes all user input. This draft does not imply shipment release.
        fields = [(text["report_id"], report_id), (text["part"], part), (text["lot"], lot),
                  (text["defect_type"], text[defect]), (text["reviewer"], reviewer),
                  (text["note"], note), (text["not_determined"], text["not_determined"])]
        rows = "".join(f"<tr><th>{html.escape(k)}</th><td>{html.escape(v)}</td></tr>" for k, v in fields)
        result = f'<!doctype html><html lang="{language}"><meta charset="utf-8"><title>{html.escape(text["report"])}</title><style>body{{font:16px Arial,sans-serif;max-width:900px;margin:40px auto}}table{{border-collapse:collapse;width:100%}}td,th{{padding:12px;border:1px solid #ddd;text-align:left}}</style><h1>{html.escape(text["report"])}</h1><p>{html.escape(text["prototype_notice"])}</p><table>{rows}</table><p>{html.escape(payload["created_at"])} UTC</p><p>Run {html.escape(identity["fingerprint"])}</p></html>'
        st.success(text["saved_id"].format(report_id=report_id))
        st.download_button(text["save_report"], result, f"inspection_{report_id}_{language}.html", "text/html")
