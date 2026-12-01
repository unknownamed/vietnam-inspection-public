"""Source-only fixtures fixed before results; run only in verified OS isolation.

Synthetic decoded PNG RGB arrays are functional surrogates, not quality labels,
dataset samples, photography qualification or any model-performance evidence.
"""
from pathlib import Path
import shutil
import subprocess
import unittest

from mnc_harness.product_capture_advisory_v3 import analyze_registered_png_rgb


def fixture(kind):
    """32x32, three channels, PNG decoder output contract; no PNG decoding."""
    values = []
    for y in range(32):
        for x in range(32):
            value = {
                "edge": 30 if (x + y) % 2 else 210,
                "blur_surrogate": 120,
                "overexposure_surrogate": 255,
                "near_white": 245,
                "highlight": 255 if x < 4 and y < 4 else 30,
            }[kind]
            values.extend((value, value, value))
    return bytes(values)


class CaptureAdvisoryTests(unittest.TestCase):
    def analyze(self, data, **kwargs):
        return analyze_registered_png_rgb(
            data, width=kwargs.get("width", 32), height=kwargs.get("height", 32),
            registered_png=kwargs.get("registered_png", True))

    def test_fixed_functional_fixtures_and_original_bytes(self):
        expected = {
            "edge": [], "blur_surrogate": ["check_contours"],
            "overexposure_surrogate": ["check_bright_detail"],
            "near_white": ["check_contours"], "highlight": [],
        }
        for kind, codes in expected.items():
            with self.subTest(kind=kind):
                data = fixture(kind)
                original = bytes(bytearray(data))
                result = self.analyze(data)
                self.assertEqual(result["advisory_codes"], codes)
                self.assertEqual(data, original)
                self.assertLessEqual(result["internal_diagnostics"]["anchor_count"], 1024)
                self.assertEqual(set(result), {"schema", "advisory_codes", "internal_diagnostics"})

    def test_precommitted_linear_gradient_has_weak_local_contours(self):
        # Full-array range62 is a slow gradient, not a sharp local contour.
        # Existing sampler excludes last anchor column: sampled range is60.
        data = bytes(channel for y in range(32) for x in range(32)
                     for channel in (x * 2, x * 2, x * 2))
        self.assertEqual(max(data) - min(data), 62)
        result = self.analyze(data)
        self.assertEqual(result["advisory_codes"], ["check_contours"])
        diagnostics = result["internal_diagnostics"]
        self.assertEqual(diagnostics["luminance_range"], 60)
        self.assertEqual(diagnostics["mean_adjacent_difference"], 1)
        self.assertEqual(diagnostics["max_adjacent_difference"], 2)

    def test_uniform_component_is_never_quality_or_defect_verdict(self):
        # Same pixels could be an ordinary blank component or a defect.
        result = self.analyze(fixture("blur_surrogate"))
        self.assertEqual(result["advisory_codes"], ["check_contours"])
        for key in ("normal", "defect", "probability", "blur", "failed", "blocked"):
            self.assertNotIn(key, result)

    def test_invalid_input_does_not_become_empty_or_pass_advisory(self):
        valid = fixture("edge")
        cases = [
            (valid, {"registered_png": False}), (valid, {"registered_png": 1}),
            (valid, {"width": True}), (valid, {"width": 1}),
            (valid, {"width": 16385}), (valid, {"width": 10000, "height": 10000}),
            (valid[:-1], {}), (bytearray(valid), {}), (memoryview(valid), {}),
        ]
        for data, kwargs in cases:
            with self.subTest(kwargs=kwargs, input_type=type(data).__name__):
                with self.assertRaises(ValueError):
                    self.analyze(data, **kwargs)

    def test_smallest_image_neighbor_bounds(self):
        result = self.analyze(bytes([255] * 12), width=2, height=2)
        self.assertEqual(result["advisory_codes"], ["check_bright_detail"])
        self.assertEqual(result["internal_diagnostics"]["anchor_count"], 1)

    @unittest.skipUnless(shutil.which("node"), "Node required for display contract harness")
    def test_javascript_display_contract(self):
        source = (Path(__file__).resolve().parents[1] / "mnc_harness" /
                  "roi_inspection_static" / "product-capture-advisory-v1.js").read_text(encoding="utf-8")
        # Fake DOM tests binding/ordering; real browser usability remains unverified.
        harness = r'''
const assert = require('node:assert/strict');
class Element {
  constructor(type='') { this.type=type; this.children=[]; this.listeners={}; this.value='ko'; }
  setAttribute() {}
  append(child) { this.children.push(child); }
  replaceChildren() { this.children=[]; }
  insertAdjacentElement(_, child) { elements[child.id]=child; }
  addEventListener(event, fn) { (this.listeners[event] ||= []).push(fn); }
  removeEventListener(event, fn) { this.listeners[event]=this.listeners[event].filter(f=>f!==fn); }
  emit(event) { for(const fn of this.listeners[event]||[]) fn(); }
  remove() { delete elements[this.id]; }
}
let elements={file:new Element('file'), upload:new Element('button'), language:new Element()};
global.document={getElementById:id=>elements[id]||null, createElement:()=>new Element()};
global.window={};
global.fetch=()=>{throw Error('network must never run');};
'''
        assertions = r'''
assert.equal(elements.productCaptureAdvisoryV1, undefined); // explicit install
let key='photo-a';
const ui=window.installProductCaptureAdvisoryV1({getCurrentPhotoKey:()=>key});
const panel=elements.productCaptureAdvisoryV1;
const result={schema:'product_capture_advisory_v1', advisory_codes:['check_contours'],
  internal_diagnostics:{private_value:'must not display'}};
const a=ui.startPhoto(key); assert.equal(ui.complete(a,result),true);
assert.equal(panel.hidden,false); assert.match(panel.children[1].textContent,/윤곽/);
elements.language.value='vi'; elements.language.emit('change');
assert.match(panel.children[1].textContent,/đường nét/);
elements.file.emit('change'); assert.equal(panel.hidden,true);
assert.equal(ui.complete(a,result),false);
key='photo-b'; const b=ui.startPhoto(key); const b2=ui.startPhoto(key);
assert.equal(ui.complete(b,result),false); assert.equal(ui.complete(b2,result),true);
key='photo-c'; assert.equal(ui.complete(b2,result),false); assert.equal(panel.hidden,true);
const c=ui.startPhoto(key); assert.equal(ui.complete(c,{schema:'wrong',advisory_codes:[]}),false);
assert.equal(panel.hidden,true);
const d=ui.startPhoto(key); ui.complete(d,result); elements.upload.emit('click');
assert.equal(panel.hidden,true); assert.equal(ui.complete(d,result),false);
const e=ui.startPhoto(key); assert.equal(ui.complete(e,{schema:result.schema,advisory_codes:[]}),true);
assert.equal(panel.hidden,true); ui.dispose(); assert.equal(ui.complete(e,result),false);
// Thread contract has #upload file and #lang, without #file or #language.
elements={upload:new Element('file'),lang:new Element()};
const thread=window.installProductCaptureAdvisoryV1({getCurrentPhotoKey:()=>key});
const t=thread.startPhoto(key); thread.complete(t,result);
elements.upload.emit('change'); assert.equal(elements.productCaptureAdvisoryV1.hidden,true);
assert.equal(thread.complete(t,result),false); thread.dispose();
'''
        completed = subprocess.run([shutil.which("node")], input=harness + source + assertions,
                                   text=True, capture_output=True, timeout=10, check=False)
        self.assertEqual(completed.returncode, 0, completed.stderr)


if __name__ == "__main__":
    unittest.main()
