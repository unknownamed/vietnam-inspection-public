"""Isolated UI smoke test using explicitly synthetic contract fixtures, not model results."""
import json
from contextlib import closing
import shutil
import tempfile
from pathlib import Path
import numpy as np
from PIL import Image
from streamlit.testing.v1 import AppTest

root = Path(__file__).resolve().parents[1]
with tempfile.TemporaryDirectory() as tmp:
    copied = Path(tmp)
    for name in ["app.py", "core.py"]: shutil.copy2(root / name, copied / name)
    shutil.copytree(root / "locales", copied / "locales")
    run = copied / "runs/fixture_only"; run.mkdir(parents=True)
    audit = copied / "runs/data_audit"; audit.mkdir(parents=True)
    original = copied / "fixture_image.png"
    Image.new("RGB",(230,630),(120,140,160)).save(original)
    np.save(run / "map.npy", np.zeros((630,230), dtype=np.float32))
    prediction = {"sample_id":"fixture:1","image_path":str(original),"map_path":str(run / "map.npy"),"reference_sample_id":"fixture:1","suggested_state":"no_anomaly_detected"}
    (run / "predictions_validation.json").write_text(json.dumps([prediction]),encoding="utf-8")
    (run / "threshold.json").write_text(json.dumps({"patch":.5}),encoding="utf-8")
    (run / "identity.json").write_text(json.dumps({"fingerprint":"fixture_not_performance"}),encoding="utf-8")
    (audit / "manifest.jsonl").write_text(json.dumps({"sample_id":"fixture:1","image_path":str(original),"product_family":"fixture_only","image_sha256":"0"*64})+"\n",encoding="utf-8")
    app = AppTest.from_file(str(copied / "app.py"), default_timeout=20).run()
    assert not app.exception, [e.message for e in app.exception]
    assert app.title[0].value == "Kiểm tra ngoại quan"
    app.sidebar.selectbox[0].set_value("en").run()
    assert not app.exception
    assert app.title[0].value == "Visual inspection"
    app.sidebar.selectbox[0].set_value("ko").run()
    assert not app.exception
    assert app.title[0].value == "외관 검사"
    app.text_input[2].set_value("fixture_reviewer")
    app.selectbox(key="fixture_only:fixture:1:defect_type").set_value("normal")
    app.checkbox[0].check()
    app.button[0].click().run()
    assert not app.exception, [e.message for e in app.exception]
    assert (copied / "records/reviews.sqlite").exists()
    import sqlite3
    with closing(sqlite3.connect(copied / "records/reviews.sqlite")) as db:
        assert db.execute("SELECT COUNT(*) FROM reviews").fetchone()[0] == 1
    print("PASS: all three languages render; human review and saved report work on isolated synthetic fixtures. No detection performance claim.")
