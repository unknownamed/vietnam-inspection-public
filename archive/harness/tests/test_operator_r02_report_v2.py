"""Prepared focused R02 fake groups; no model, real image/GT, network or server.

Execute only inside Root's approved native CPU Job. Candidate modules are a closed
raw-compiled map; source is never re-opened for candidate execution after checking.
"""
import ast
from copy import deepcopy
import hashlib
import json
import os
from pathlib import Path
import sqlite3
import stat
import sys
import tempfile
from types import ModuleType
import unittest

ROOT=Path(__file__).resolve().parents[1]
SOURCE_PINS=[{'path': 'mnc_harness/operator_r01_r02_report_api_v2.py', 'sha256': '97b0e5418d8d60d5679d83c7e7a701488fbd8d490082fbae195e56b6c5bb51a7', 'bytes': 30704}, {'path': 'mnc_harness/operator_r01_observation_v2.py', 'sha256': '8897b0eef8c41814bd41a6e7ea6bd954f7a90f9f447245f8f2fc2fbfd615680b', 'bytes': 10617}, {'path': 'mnc_harness/roi_inspection_static/operator-r01-r02-report-v2.js', 'sha256': '7833e588211a80d194e259ffe37e821b0afabfe7279dbf0e59d6b734193c4e13', 'bytes': 31957}, {'path': 'qa-output/AMF-ANMF-primary-applicability-research-v1/evidence-bundle-proposal-v1.json', 'sha256': '31b82282e4d104cf2f67dc932ef2c7583f76d907a9aacd545820ffd94c2e04ec', 'bytes': 18950}, {'path': 'mnc_harness/operator_r02_observation_v1.py', 'sha256': '55a63bee3ae86cf4b9677416464df84f11c250db4907a5e61102eab4c7c25377', 'bytes': 9828}, {'path': 'mnc_harness/team_detected_component_presentation_v1.py', 'sha256': 'db4dc3388b9095306b98c63658c0c79d048ce7bf0789c001ffa49ebbb760658d', 'bytes': 17211}, {'path': 'qa-output/AMF-ANMF-summary-source-applicability-v1/general-contact-wear-source-v2.json', 'sha256': 'f236481a97027c98f3be4ce6438262a2504cb7e33262cf5c65d7f454bf105ce0', 'bytes': 3421}, {'path': 'qa-output/AMF-ANMF-summary-source-applicability-v1/conditional-ko-vi-linkage-v1.json', 'sha256': 'ee4fac92d41126d349d906b8ccd7a94786a58e623c12511c2f4b3c3774098e8b', 'bytes': 19501}]
SYNTHETIC_FIXTURE={'path': 'tests/test_team_detected_component_presentation_v1.py', 'sha256': 'c7a4224979d02efac818265801ad7edbd67be8cd1143559aedfce54e899374fc', 'bytes': 12854}
PHOTO='00000000-0000-4000-8000-bd7662a5eeb4'
MAP='00000000-0000-4000-8000-b454f82c5857'
ANALYSIS='00000000-0000-4000-8000-f6222a1106ee'
REGION='00000000-0000-4000-8000-f1d11edf5c5c'


def checked(ref):
    p=ROOT/ref['path'];before=p.stat()
    with p.open('rb')as f:
        first=os.fstat(f.fileno());raw=f.read(ref['bytes']+1);last=os.fstat(f.fileno())
    after=p.stat()
    stable=lambda s:(s.st_dev,s.st_ino,s.st_mode,s.st_nlink,s.st_size,s.st_mtime_ns,s.st_ctime_ns)
    cross=lambda s:(s.st_dev,s.st_ino,stat.S_IFMT(s.st_mode),s.st_nlink,s.st_size,s.st_mtime_ns)
    if(stable(before)!=stable(after)or stable(first)!=stable(last)or cross(before)!=cross(first)
       or not stat.S_ISREG(first.st_mode)or len(raw)!=ref['bytes']or hashlib.sha256(raw).hexdigest()!=ref['sha256']):
        raise ValueError('R02_fixed_fixture_source_changed')
    return raw


def modules():
    import mnc_harness
    names=('mnc_harness.operator_r01_observation_v2','mnc_harness.team_detected_component_presentation_v1',
           'mnc_harness.operator_r02_observation_v1','mnc_harness.operator_r01_r02_report_api_v2')
    raws={ref['path']:checked(ref)for ref in SOURCE_PINS}
    missing=object();old={n:sys.modules.get(n,missing)for n in names};out={}
    def restore():
        for name,previous in old.items():
            if previous is missing:sys.modules.pop(name,None)
            else:sys.modules[name]=previous
    try:
        for name in names:
            m=ModuleType(name);m.__file__=str(ROOT/(name.replace('.','/')+'.py'));m.__package__='mnc_harness'
            out[name]=m;sys.modules[name]=m
        for name in names:
            exec(compile(raws[name.replace('.','/')+'.py'],out[name].__file__,'exec',dont_inherit=True),out[name].__dict__)
    except BaseException:restore();raise
    return out[names[0]],out[names[2]],out[names[3]],restore,raws


class R02Focused(unittest.TestCase):
    def setUp(self):
        self.r01,self.r02,self.api,restore,self.raws=modules();self.addCleanup(restore)
        from mnc_harness.product_multi_roi_v1 import BundleStore
        from mnc_harness.manual_roi import canonical,digest
        self.canonical,self.digest=canonical,digest
        self.temp=tempfile.TemporaryDirectory(prefix='r02-',dir=ROOT/'qa-output');self.addCleanup(self.temp.cleanup)
        self.repo=BundleStore(Path(self.temp.name)/'operator-multi-roi-v1.sqlite3')
        self.context={'photo_id':PHOTO,'scope':'team-amf-anmf','original_request_sha256':'a'*64}
        self.bundle={'photo_id':PHOTO,'revision':2,'context':deepcopy(self.context),'regions':[],
            'bundle_digest':'b'*64,'confirmation':{'actor':'fixture','revision':2}}
        self.mapping={'mapping_id':MAP,'photo_id':PHOTO,'bundle_revision':2,'bundle_digest':'b'*64,
            'confirmation_sha256':digest(self.bundle['confirmation']),'source_analysis_id':ANALYSIS,
            'source_record_sha256':'c'*64,'regions':[{'region_id':REGION,'number':1,'name':'시험 부위'}]}
        self.notes={REGION:{'observations':'원 작업자 메모','cause_review':'','actions':'','responsible':'','remarks':''}}
        with self.repo.connect()as c:
            c.execute('INSERT INTO bundle_versions VALUES(?,?,?,?)',(PHOTO,2,canonical(self.bundle),digest(self.bundle)))
            c.execute('INSERT INTO bundle_heads VALUES(?,?)',(PHOTO,2))
            c.execute('INSERT INTO bundle_mappings VALUES(?,?,?,?,?)',(MAP,PHOTO,canonical(self.mapping),digest(self.mapping),'synthetic'))
            report={'revision':1,'mapping_id':MAP,'mapping_sha256':digest(self.mapping),'regions':deepcopy(self.notes),'operator_authored_not_model':True}
            c.execute('INSERT INTO bundle_reports VALUES(?,?,?,?)',(MAP,1,canonical(report),digest(report)))
        self.layer=self.api.CombinedReports(self.repo)
        self.component={'component_number':1,'component_assessment_sha256':'d'*64,'component_sha256':'e'*64,
                        'positive_native_pixels_in_region':17,'model_type_code':1}
        self.qualified={REGION:{'1':deepcopy(self.component)}}
    def declaration(self):
        return {'component_number':1,'observation_kind':'scratch_or_abrasion_surface_mark',
            'observation':'동일 검출 부위의 선 모양 자국을 확인했습니다.','actor':'검토 작업자 / Người rà soát',
            'actual_contact_object_identified':False,'contact_object':None,'include_literature_candidate':True}
    def bound(self):
        return {'photo_id':PHOTO,'mapping_id':MAP,'source_analysis_id':ANALYSIS,'region_id':REGION,
            'report_revision':2,'bundle_revision':2,'context_sha256':self.digest(self.context),
            'mapping_sha256':self.digest(self.mapping),'source_record_sha256':'c'*64}
    def payload(self,revision=1):
        one=self.layer.get(self.mapping,revision);two=self.layer.get_r02(self.mapping,revision)
        return {'expected_report_revision':revision,'expected_bundle_revision':2,
            'expected_context_sha256':self.digest(self.context),'expected_evidence_digest':self.digest(one)if one else None,
            'expected_r02_digest':self.digest(two)if two else None,'regions':deepcopy(self.notes),
            'r01_updates':{REGION:{'context_role':'declared_functional_test','declaration':{
                'observation':'color_difference_mark','physical_check':'not_performed',
                'approved_procedure_reference':'시험용 절차명 · 실제 승인 아님','actor':'기존 R01 기록자'}}},'r01_remove':[],
            'r02_updates':{REGION:[{'context_role':'declared_functional_test','declaration':self.declaration()}]},'r02_remove':[]}

    def test_conditional_KO_VI_actor_source_and_no_type_only_cause(self):
        h=self.r02;row=h.make_record(self.declaration(),binding=self.bound(),
            qualified_component=self.component,recorded_UTC='2026-10-19T00:00:00Z')
        wear=checked(h.WEAR);optical=checked(h.C01)
        for lang in('ko','vi'):
            html=h.render_record(row,language=lang,region_name='검토 부위',wear_raw=wear,optical_raw=optical,
                context_role='declared_functional_test')
            self.assertIn('Friction, Wear, and Abrasion Tests and Analysis',html)
            self.assertNotIn(PHOTO,html);self.assertNotIn('d'*64,html)
            self.assertIn('actual_process',json.dumps(row));self.assertIsNone(row['actual_process'])
            self.assertIsNone(row['confirmed_cause']);self.assertIsNone(row['probability'])
        off=h.make_record({**self.declaration(),'include_literature_candidate':False},binding=self.bound(),
            qualified_component=self.component,recorded_UTC='2026-10-19T00:00:00Z')
        html=h.render_record(off,language='ko',region_name='부위',wear_raw=wear,optical_raw=optical,context_role='operator_observation')
        self.assertNotIn('문헌상 검토 후보',html);self.assertIn('비파괴 광학 확인 제안',html)
        for bad in ({**self.component,'model_type_code':2},{**self.component,'positive_native_pixels_in_region':0}):
            with self.assertRaises(ValueError):h.make_record(self.declaration(),binding=self.bound(),qualified_component=bad,recorded_UTC='2026-10-19T00:00:00Z')
        for bad in ({**self.declaration(),'actor':'<img onerror=x>'},{**self.declaration(),'actual_contact_object_identified':True},
                    {**self.declaration(),'cause':'invented'}):
            with self.assertRaises((ValueError,KeyError,TypeError)):h.make_record(bad,binding=self.bound(),qualified_component=self.component,recorded_UTC='2026-10-19T00:00:00Z')

    def test_notes_R01_R02_single_commit_CAS_origin_and_rollback(self):
        old=self.canonical(self.repo.report(MAP,1));p=self.payload()
        self.layer.append(PHOTO,MAP,p,self.context,self.qualified)
        self.assertEqual(self.canonical(self.repo.report(MAP,1)),old)
        one=self.layer.get(self.mapping,2);two=self.layer.get_r02(self.mapping,2)
        key=REGION+':1';record=deepcopy(two['entries'][key]['record']);r01record=deepcopy(one['entries'][REGION]['record'])
        keep=self.payload(2);keep['r01_updates']={};keep['r02_updates']={};keep['regions'][REGION]['remarks']='차수만 추가'
        self.layer.append(PHOTO,MAP,keep,self.context,self.qualified)
        carried=self.layer.get_r02(self.mapping,3)['entries'][key]
        self.assertEqual(carried['record'],record);self.assertEqual(carried['origin_report_revision'],2)
        self.assertEqual(carried['included_in_report_revision'],3)
        self.assertEqual(self.layer.get(self.mapping,3)['entries'][REGION]['record'],r01record)
        # Real SQLite failure AFTER notes and R01 INSERT must roll back all three.
        with self.repo.connect()as c:c.execute("CREATE TRIGGER fixture_r02_failure BEFORE INSERT ON bundle_report_r02 BEGIN SELECT RAISE(ABORT,'synthetic'); END")
        with self.assertRaises(sqlite3.IntegrityError):self.layer.append(PHOTO,MAP,self.payload(3),self.context,self.qualified)
        self.assertEqual(self.repo.report(MAP)['revision'],3)
        self.assertIsNone(self.layer.get(self.mapping,4));self.assertIsNone(self.layer.get_r02(self.mapping,4))
        with self.repo.connect()as c:c.execute('DROP TRIGGER fixture_r02_failure')
        for bad in ({**self.payload(3),'expected_r02_digest':'f'*64},{**self.payload(3),'expected_context_sha256':'f'*64}):
            with self.assertRaises(ValueError):self.layer.append(PHOTO,MAP,bad,self.context,self.qualified)
        with self.assertRaises(ValueError):self.layer.append(PHOTO,MAP,self.payload(3),self.context,{REGION:{}})
        self.assertEqual(self.repo.report(MAP)['revision'],3)

    def test_actual_projector_membership_glue_no_bbox_shortcut(self):
        # Reuse only the exact old SYNTHETIC data-constructor AST, not its four
        # already completed test groups or any original photograph/GT/model.
        from PIL import Image
        raw=checked(SYNTHETIC_FIXTURE);tree=ast.parse(raw)
        nodes=[n for n in tree.body if isinstance(n,ast.FunctionDef)and n.name in('_digest','_make')]
        self.assertEqual({n.name for n in nodes},{'_digest','_make'})
        env={'hashlib':hashlib,'json':json,'deepcopy':deepcopy,'Image':Image}
        exec(compile(ast.Module(body=nodes,type_ignores=[]),'checked-synthetic-component-data','exec'),env)
        retained,kw=env['_make']((1,),rles=[[[0,0,5],[1,0,1],[2,0,1],[3,0,1],[4,0,1]]])
        args={k:kw[k]for k in('mapping','bundle','current_bundle','current_context','current')}
        eligible=self.r02.qualify(retained,**args)
        rows=kw['mapping']['regions']
        self.assertGreater(eligible[rows[0]['region_id']]['1']['positive_native_pixels_in_region'],0)
        self.assertEqual(eligible[rows[1]['region_id']],{})
        retained,kw=env['_make']((2,))
        self.assertTrue(all(not v for v in self.r02.qualify(retained,**{k:kw[k]for k in args}).values()))
        retained['record']['result']['component_type_assessment_sha256']='f'*64
        with self.assertRaises(ValueError):self.r02.qualify(retained,**{k:kw[k]for k in args})


if __name__=='__main__':unittest.main()
