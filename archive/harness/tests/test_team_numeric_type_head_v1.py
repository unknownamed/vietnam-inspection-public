"""Prepared only: direct official sklearn numeric objects, never deserialize/fit.

Root must supply a source-pinned private oracle registration and run exactly this
fixture in its existing native CPU Job. Without that registration it is BLOCKED;
no fallback version, installation, image/model feature extraction or GT scoring.
"""
from pathlib import Path
from types import ModuleType
from copy import deepcopy
import hashlib,json,os,stat,sys,unittest,io
ROOT=Path(__file__).resolve().parents[1]
ADAPTER=ROOT/'mnc_harness/team_numeric_type_head_v1.py'
ADAPTER_SHA='83e752bda904802beba381de7df4de46e690727cd114f6f3338e1f620caf6bb6'
ADAPTER_BYTES=8057
NUMERIC=ROOT/'qa-output/team-type-numeric-export-v1/type-numeric-v1.json'
NUMERIC_SHA='0b71f75e82119acdc706b2bdac69bf81c0e826255392ce78d7829cb8064e9cea'
NUMERIC_BYTES=59086


def checked(row):
    p=Path(row['path']);before=p.stat()
    def identity(s):return (s.st_dev,s.st_ino,s.st_mode,s.st_nlink,s.st_size,s.st_mtime_ns,s.st_ctime_ns,getattr(s,'st_file_attributes',0))
    with p.open('rb') as f:first=os.fstat(f.fileno());raw=f.read(row['bytes']+1);last=os.fstat(f.fileno())
    after=p.stat()
    if (not stat.S_ISREG(first.st_mode) or identity(before)!=identity(after) or identity(first)!=identity(last)
        or (before.st_dev,before.st_ino,before.st_size,before.st_mtime_ns)!=(first.st_dev,first.st_ino,first.st_size,first.st_mtime_ns)
        or len(raw)!=row['bytes'] or hashlib.sha256(raw).hexdigest()!=row['sha256']):raise ValueError('oracle_fixed_source_unqualified')
    return raw


def run_fixture(Root_oracle_registration):
    if Root_oracle_registration is None:
        return {'state':'BLOCKED_NO_REVIEWED_SKLEARN_1_6_1_ORACLE','tests_run':0,'installed':0}
    spec=Root_oracle_registration
    if type(spec) is not dict or set(spec)!={'review_state','oracle_site_packages','numeric_site_packages','source_pins','versions'} or spec['review_state']!='Root_reviewed_team_type_numeric_oracle_v1':raise ValueError('Root_oracle_registration_required')
    sites=[Path(spec[n]) for n in ('oracle_site_packages','numeric_site_packages')]
    if any(not p.is_absolute() or p.resolve()!=p or ROOT not in p.parents or not p.is_dir() for p in sites):raise ValueError('private_pinned_oracle_under_ROOT_required')
    if type(spec['versions']) is not dict or not {'scikit-learn','numpy','scipy'}<=set(spec['versions']) or spec['versions'].get('scikit-learn')!='1.6.1':raise ValueError('exact_sklearn_1_6_1_and_numeric_versions_required')
    if type(spec['source_pins']) is not list or not spec['source_pins']:raise ValueError('Root_oracle_source_pins_required')
    for row in spec['source_pins']:
        p=Path(row['path'])
        if not any(site in p.parents for site in sites):raise ValueError('oracle_pin_outside_fixed_sites')
        checked(row)
    prefixes=('numpy','scipy','sklearn','joblib','threadpoolctl')
    if any(any(name==p or name.startswith(p+'.') for p in prefixes) for name in sys.modules):raise ValueError('fresh_isolated_oracle_process_required')
    adapter_ref=dict(path=str(ADAPTER),sha256=ADAPTER_SHA,bytes=ADAPTER_BYTES)
    raw=checked(adapter_ref);numeric=checked(dict(path=str(NUMERIC),sha256=NUMERIC_SHA,bytes=NUMERIC_BYTES))
    path_before=list(sys.path);name='_Root_fixed_numeric_type_candidate';missing=object();prior=sys.modules.get(name,missing)
    module=ModuleType(name);module.__file__=str(ADAPTER);sys.modules[name]=module
    try:
        # Fixed reviewed sites only, no .pth processing or installer. Root's
        # oracle registration must cover the trusted package/runtime closure.
        sys.path[:0]=[str(p) for p in sites]
        exec(compile(raw,str(ADAPTER),'exec',dont_inherit=True),module.__dict__)
        import numpy as np
        import sklearn
        from sklearn.preprocessing import StandardScaler
        from sklearn.linear_model import LogisticRegression
        from importlib.metadata import version
        if sklearn.__version__!='1.6.1' or sites[0] not in Path(sklearn.__file__).resolve().parents:raise ValueError('wrong_oracle_module')
        for package,expected in spec['versions'].items():
            if version(package)!=expected:raise ValueError('oracle_version_mismatch')
        def official(p,x):
            scale=StandardScaler(copy=True,with_mean=True,with_std=True)
            scale.mean_=p['mean'].copy();scale.scale_=p['scale'].copy();scale.var_=p['scale']**2
            scale.n_features_in_=392;scale.n_samples_seen_=np.int64(1)
            classifier=LogisticRegression(solver='lbfgs')
            classifier.classes_=np.array([1,2,3],dtype=np.int64);classifier.coef_=p['coef'].copy()
            classifier.intercept_=p['intercept'].copy();classifier.n_features_in_=392;classifier.n_iter_=np.array([44],dtype=np.int32)
            z=scale.transform(x.reshape(1,392));decision=classifier.decision_function(z)[0]
            probability=classifier.predict_proba(z)[0]
            return z[0],decision,probability
        def synthetic():
            return dict(mean=np.zeros(392,np.float64),scale=np.ones(392,np.float64),coef=np.zeros((3,392),np.float64),intercept=np.zeros(3,np.float64))
        class NumericTypeBoundary(unittest.TestCase):
            def compare(self,p,x):
                before=x.copy();actual=module._scores(x,p);expected=official(p,x)
                for a,b in zip(actual,expected):np.testing.assert_array_equal(a,b)
                np.testing.assert_array_equal(x,before)
                expectedj=int(expected[2].argmax());r=module._decision(actual[2])
                self.assertEqual(r['internal_code'],[1,2,3][expectedj] if float(expected[2][expectedj])>=.5 else 0)
                self.assertIsNone(r['user_probability']);self.assertIsNone(r['type_qualification']);self.assertIsNone(r['confirmed_physical_cause'])
                return r
            def test_fixed_numeric_schema_and_FP32_input(self):
                params=module.decode_registered(numeric);head=module.RegisteredNumericTypeHead()
                self.assertEqual(params['classes'],[1,2,3])
                for x in (np.zeros(392,np.float32),np.linspace(-1,1,392,dtype=np.float32)):
                    self.compare(head._parameters,x)
                with self.assertRaises(ValueError):module.decode_registered(bytes([numeric[0]^1])+numeric[1:])
                for bad in (np.zeros(392,np.float64),np.zeros(391,np.float32),np.zeros((1,392),np.float32),np.full(392,np.nan,np.float32)):
                    with self.assertRaises(ValueError):head.predict_internal(bad)
            def test_FP32_rounding_extremes_against_official_objects(self):
                p=synthetic();p['mean'][0]=1.;p['scale'][0]=3.;p['coef'][0,0]=1e-8
                x=np.zeros(392,np.float32);x[0]=np.float32(1e8);x[1]=np.finfo(np.float32).tiny
                self.compare(p,x)
                z,_,_=module._scores(x,p)
                self.assertNotEqual(float(z[0]),(float(x[0])-1.)/3.)
                p=synthetic();p['coef'][:,0]=np.array([1e-30,-1e-30,0.],np.float64)
                for v in (np.finfo(np.float32).max,-np.finfo(np.float32).max):
                    x=np.zeros(392,np.float32);x[0]=v;self.compare(p,x)
            def test_ties_unknown_and_original_inclusive_half_gate(self):
                x=np.zeros(392,np.float32);p=synthetic()
                r=self.compare(p,x);self.assertEqual(r['internal_argmax_class'],1);self.assertEqual(r['internal_code'],0)
                # Stable softmax underflows third class to zero: exact .5 tie
                # retains first class, as np.argmax + original >=.5 requires.
                p['intercept']=np.array([0.,0.,-1000.],np.float64)
                r=self.compare(p,x);self.assertEqual(r['internal_type_prob'],.5);self.assertEqual(r['internal_code'],1)
                for delta in (-1e-6,1e-6):
                    p['intercept']=np.array([delta,0.,-1000.],np.float64);self.compare(p,x)
                for probs,expected in [(np.array([.5,.25,.25],np.float64),1),(np.array([np.nextafter(.5,0),.25,1-np.nextafter(.5,0)-.25],np.float64),0)]:
                    self.assertEqual(module._decision(probs)['internal_code'],expected)
        suite=unittest.defaultTestLoader.loadTestsFromTestCase(NumericTypeBoundary)
        stream=io.StringIO();result=unittest.TextTestRunner(stream=stream,verbosity=2).run(suite)
        for row in spec['source_pins']+[adapter_ref,dict(path=str(NUMERIC),sha256=NUMERIC_SHA,bytes=NUMERIC_BYTES)]:checked(row)
        return {'state':'PASS' if result.wasSuccessful() and not result.skipped else 'FAILED_PRESERVED','tests_run':result.testsRun,'failures':len(result.failures),'errors':len(result.errors),'skipped':len(result.skipped),'log':stream.getvalue(),'source_post_verified':True,'deserialization_training_images_GT_backbone_forwards':0,'scope':'fixed_numeric_arithmetic_only_not_type_accuracy_or_calibration'}
    finally:
        sys.path[:]=path_before
        if prior is missing:sys.modules.pop(name,None)
        else:sys.modules[name]=prior


if __name__=='__main__':raise SystemExit('BLOCKED: Root-pinned isolated sklearn1.6.1 oracle registration required')
