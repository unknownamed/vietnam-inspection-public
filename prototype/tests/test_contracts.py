import json
import sys
import tempfile
import unittest
from pathlib import Path
import numpy as np
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from core import nearest, normalize, assert_no_leakage, threshold, auroc, letterbox, restore_map, digest, save_json
from data_adapter import prepare
from locale_harness import check_locales
from role_runner import validate_result


class Contracts(unittest.TestCase):
    def test_nearest_chunk_matches_full(self):
        rng = np.random.default_rng(77)
        bank = normalize(rng.normal(size=(17, 8)))
        query = normalize(rng.normal(size=(9, 8)))
        scores, idx = nearest(query, bank, chunk=3)
        full = np.maximum(0, 1 - query @ bank.T)
        np.testing.assert_allclose(scores, full.min(axis=1), atol=1e-6)
        np.testing.assert_array_equal(idx, full.argmin(axis=1))

    def test_exact_duplicate_leakage_rejected(self):
        with self.assertRaisesRegex(ValueError, "leakage"):
            assert_no_leakage([{"group_id":"a","image_sha256":"same","split":"reference"},
                               {"group_id":"b","image_sha256":"same","split":"test"}])

    def test_group_leakage_rejected(self):
        with self.assertRaises(ValueError):
            assert_no_leakage([{"group_id":"part1","image_sha256":"a","split":"reference"},
                               {"group_id":"part1","image_sha256":"b","split":"validation"}])

    def test_threshold_not_probability_and_ties(self):
        self.assertEqual(threshold([.2, .5, .8], .99), .8)
        self.assertEqual(auroc([0, 1], [.5, .5]), .5)
        self.assertEqual(auroc([0, 1, 0, 1], [0, 2, 1, 3]), 1)
        self.assertIsNone(auroc([1, 1], [.2, .8]))

    def test_preprocess_restores_coordinate_dimensions(self):
        canvas, valid, meta = letterbox(Image.new("RGB", (230, 630)), 448, 16)
        self.assertEqual(canvas.size, (448, 448))
        self.assertLess(valid.sum(), len(valid))
        restored = restore_map(np.ones((28, 28), dtype=np.float32), meta)
        self.assertEqual(restored.shape, (630, 230))
        np.testing.assert_allclose(restored, 1)

    def test_invalid_patch_size_rejected(self):
        with self.assertRaises(ValueError):
            letterbox(Image.new("RGB", (10, 10)), 448, 15)

    def test_fingerprint_changes_for_config_change(self):
        self.assertNotEqual(digest({"size":448}), digest({"size":224}))

    def test_adapter_mask_and_split_contract(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            for split in ["train", "test"]:
                (root / split).mkdir()
                for i in range(10 if split == "train" else 3):
                    # Unique pixels avoid exact duplicate fixture data across official partitions.
                    value = i + (100 if split == "test" else 0)
                    Image.new("RGB", (32, 32), (value, value, value)).save(root / split / f"{i:03}.png")
                    gt = Image.new("L", (32, 32), 255 if i == 0 else 0)
                    gt.save(root / split / f"{i:03}_GT.png")
            cfg = {"dataset":{"root":str(root),"strict_counts":False},"seed":42,
                   "calibration_fraction":.2,"validation_fraction":.2,"bank":{"reference_images":2}}
            records, _ = prepare(cfg, root / "out")
            self.assertFalse(any(r["is_anomaly"] for r in records if r["split"] in ["reference","calibration"]))
            self.assertTrue(all(r["split"] == "test" for r in records if r["official_split"] == "test"))
            self.assertTrue(all(r["defect_type"] == "unknown" for r in records if r["is_anomaly"]))

    def test_locale_structure_and_unreviewed_release(self):
        import shutil
        source = Path(__file__).resolve().parents[1]
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            shutil.copytree(source / "locales", root / "locales")
            (root / "reviews").mkdir()
            save_json(root / "reviews/translations.json", {"reviews":[]})
            result = check_locales(root)
            self.assertEqual(result["structural_checks"], "PASS")
            self.assertEqual(result["semantic_release"], "PENDING_REVIEW")

    def test_role_reviewer_cannot_approve_unresolved_findings(self):
        with self.assertRaises(ValueError):
            validate_result({"status":"APPROVED","findings":[{"key":"normal","severity":"blocker","reason":"wrong meaning"}]}, {"text":{"normal":"Normal"}})

    def test_role_reviewer_cannot_return_unknown_key(self):
        with self.assertRaises(ValueError):
            validate_result({"status":"CHANGES_REQUESTED","findings":[{"key":"invented","severity":"minor","reason":"unknown"}]}, {"text":{"normal":"Normal"}})

    def test_locale_placeholder_mismatch_rejected(self):
        import shutil
        source = Path(__file__).resolve().parents[1]
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            shutil.copytree(source / "locales", root / "locales")
            shutil.copytree(source / "reviews", root / "reviews")
            path = root / "locales/vi.json"
            pack = json.loads(path.read_text(encoding="utf-8"))
            pack["saved_id"] = "Đã lưu {wrong_id}"
            save_json(path, pack)
            result = check_locales(root)
            self.assertTrue(any("placeholder" in x for x in result["errors"]))


if __name__ == "__main__":
    unittest.main()
