"""Correct rawRGB digest domain on existing47ROIs before7Bload; no ML/SSH."""
import ast,hashlib,io,json,sys,unittest
from pathlib import Path
from types import ModuleType
from PIL import Image
ROOT=Path(__file__).resolve().parents[1]
def load(name,path):
    m=ModuleType(name);m.__file__=str(ROOT/path);sys.modules[name]=m
    exec(compile((ROOT/path).read_bytes(),m.__file__,'exec'),m.__dict__);return m
W=load('_T47_v3_worker_identity','tools/lab-type-oracleROI47-meanfeature-v3.py')
P=load('_T47_v3_parent_identity','tools/run-lab-type-oracleROI47-meanfeature-v3.py')
G=load('_T47_v3_guard_identity','mnc_harness/type_oracleROI47_meanfeature_guard_v3.py')
class RGBDomainCorrection(unittest.TestCase):
    def test_existing47_wholePNG_and_declared_rawRGB_SHA(self):
        rows=json.loads((ROOT/P.INPUTS[0]).read_bytes())['samples'];checked=0;prefix_mismatches=0
        self.assertEqual(len(rows),47)
        for row in rows:
            path=Path(row['image_path']);before=path.stat();encoded=path.read_bytes()
            self.assertEqual(hashlib.sha256(encoded).hexdigest(),row['image_sha256'])
            with Image.open(io.BytesIO(encoded)) as im:
                self.assertEqual((im.mode,im.size),('RGB',(512,512)));pixels=im.tobytes()
            self.assertEqual(W.decoded_RGB_digest(pixels),row['decoded_pixel_sha256'])
            prefix_mismatches+=hashlib.sha256(b'RGB:512x512:'+pixels).hexdigest()!=row['decoded_pixel_sha256']
            self.assertEqual((before.st_size,before.st_mtime_ns),(path.stat().st_size,path.stat().st_mtime_ns));checked+=1
        self.assertEqual((checked,prefix_mismatches),(47,47))
    def test_preflight_before_model_load_and_feature_math_unchanged(self):
        old=(ROOT/'tools/lab-type-oracleROI47-meanfeature-v2.py').read_text(encoding='utf-8')
        new=(ROOT/'tools/lab-type-oracleROI47-meanfeature-v3.py').read_text(encoding='utf-8')
        tree=ast.parse(new);calls=[n for n in ast.walk(tree) if isinstance(n,ast.Call)]
        preflight=next(n.lineno for n in calls if isinstance(n.func,ast.Name) and n.func.id=='verified_ROI_pixels')
        model_load=next(n.lineno for n in calls if isinstance(n.func,ast.Attribute) and n.func.attr=='load_7B')
        self.assertLess(preflight,model_load)
        begin="                pixelsha=digest(b'RGB:512x512:'+pixels)"
        end="            require(base['role_features_completed']"
        self.assertEqual(old[old.index(begin):old.index(end)],new[new.index(begin):new.index(end)])
        self.assertEqual(W.SCOPE,'thread_oracleROI47_native512_meanfeature_v2')
        self.assertEqual(P.SCOPE,W.SCOPE)
    def test_digest_byte_count_and_source_guard_pin(self):
        with self.assertRaisesRegex(ValueError,'decoded_ROI512_RGB_byte_count'):W.decoded_RGB_digest(b'wrong')
        self.assertEqual(G.WORKER_SHA256,hashlib.sha256((ROOT/'tools/lab-type-oracleROI47-meanfeature-v3.py').read_bytes()).hexdigest())
        self.assertEqual(P.INPUTS,('qa-output/type-oracleROI47-execution-v1/label-free-inputs-v1.json','5b59eb7b2846c74ad290eb37d2e3901ab176bd8385d2bb852f004700d284bfdc'))
if __name__=='__main__':unittest.main()
