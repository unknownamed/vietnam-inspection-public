"""Same-forward original component392 producer. Import performs no numerical IO.

Only explicit construction under a reviewed worker registration loads the fixed
numeric head and the fixed official geometry overlay. No image/model loader,
GT input, geometry approximation, retry or public probability is provided.
"""
from pathlib import Path
from types import ModuleType
import hashlib
import json
import math
import os
import stat
import sys

ROOT=Path(__file__).resolve().parents[1]
SELF='mnc_harness/team_component_type_feature_v1.py'
NUMERIC_SOURCE={'path':str(ROOT/'mnc_harness/team_numeric_type_head_v1.py'),
    'sha256':'83e752bda904802beba381de7df4de46e690727cd114f6f3338e1f620caf6bb6','bytes':8057}
NUMERIC_ASSET={'path':str(ROOT/'qa-output/team-type-numeric-export-v1/type-numeric-v1.json'),
    'sha256':'0b71f75e82119acdc706b2bdac69bf81c0e826255392ce78d7829cb8064e9cea','bytes':59086}
OVERLAY=ROOT/'runtime/team-type-geometry-runtime-v1/site'
DEPENDENCY_DIRECTORY=OVERLAY.parent
GEOMETRY_PROVENANCE={'path':str(DEPENDENCY_DIRECTORY/'provenance.json'),
    'sha256':'eee7f8923d1f7fe769c69b910176e182dd67caa02d81f7303c1be8c116a9b374','bytes':18485}
GEOMETRY_MANIFEST={'path':str(DEPENDENCY_DIRECTORY/'site-file-manifest.json'),
    'sha256':'07ba8913359baaf990e32ee5e5593de0660c3f14cd5244ee915010c1ce8d386a','bytes':144823}
GEOMETRY_VERSIONS={'numpy':'2.4.3','scipy':'1.18.1','skimage':'0.25.2'}
POLICY={'kind':'original06_same_forward_component392_numeric_v1','component_connectivity':8,
    'maximum_components':5,'selection':'original_component_label_stable_descending_unrounded_peak',
    'feature_order':'GPU_FP32_selected_normalized_patch_mean384_then_original_shape8',
    'shape':'original06_cell2_shape_feats_scipy_skimage_no_approximation',
    'numeric_source_sha256':NUMERIC_SOURCE['sha256'],'numeric_asset_sha256':NUMERIC_ASSET['sha256'],
    'extra_backbone_forwards':0,'GT_input':False,'public_probability':False,'cause_inference':False,
    'type_qualification':None}


def require(value,code):
    if value is not True:raise ValueError('team_component_type_'+code)


def _canonical(value):
    p=Path(value);p=p if p.is_absolute()else ROOT/p;p=p.absolute()
    require('..'not in p.parts and p.is_relative_to(ROOT)and p.resolve()==p,'project_canonical_path')
    for part in(p,*p.parents):
        if part==ROOT.parent:break
        info=part.lstat();require(not stat.S_ISLNK(info.st_mode)and not getattr(info,'st_file_attributes',0)&0x400,'no_path_alias')
    return p


def _identity(p):
    s=p.stat();return(s.st_dev,s.st_ino,s.st_size,s.st_mtime_ns,s.st_ctime_ns,s.st_nlink,getattr(s,'st_file_attributes',0))


def _read(ref,limit=128*1024**2,allow_empty=False):
    require(type(ref)is dict and set(ref)=={'path','sha256','bytes'}and type(ref['bytes'])is int
        and (0<=ref['bytes']if allow_empty else 0<ref['bytes'])and ref['bytes']<=limit and type(ref['sha256'])is str and len(ref['sha256'])==64
        and all(c in'0123456789abcdef'for c in ref['sha256']),'bounded_exact_pin')
    p=_canonical(ref['path']);before=_identity(p)
    require(p.is_file()and before[5]==1 and before[2]==ref['bytes'],'regular_single_link_file')
    with p.open('rb')as stream:
        first=os.fstat(stream.fileno());raw=stream.read(limit+1);last=os.fstat(stream.fileno())
    key=lambda s:(s.st_dev,s.st_ino,s.st_size,s.st_mtime_ns,s.st_ctime_ns,s.st_nlink,getattr(s,'st_file_attributes',0))
    a,b=before,key(first)
    require(before==_identity(p)and key(first)==key(last)and a[:4]+a[5:]==b[:4]+b[5:]
        and len(raw)==ref['bytes']and hashlib.sha256(raw).hexdigest()==ref['sha256'],'FD_SHA_identity')
    return raw


def _unique(pairs):
    value={}
    for key,item in pairs:
        require(key not in value,'unique_JSON_keys');value[key]=item
    return value


def _registered_source(registration,name):
    target=ROOT/name
    rows=[r for r in registration['source_pins']if _canonical(r['path'])==target]
    require(len(rows)==1,'one_registered_source');return rows[0]


def shape_feats(mask,gray):
    # This body preserves Notebook06 cell2 lines36-44, including its defaults.
    rp=regionprops(cc_label(mask))
    if not rp:return np.zeros(8,np.float32)
    r=max(rp,key=lambda r:r.area)
    ring=ndimage.binary_dilation(mask,iterations=6)&~mask
    inside=gray[mask];outside=gray[ring]if ring.any()else inside
    return np.array([np.log1p(mask.sum()),np.log(max(r.major_axis_length,1)/max(r.minor_axis_length,1)),
        r.eccentricity,r.solidity,np.log1p(len(rp)),inside.mean()-outside.mean(),inside.std(),
        np.log1p(r.major_axis_length)],np.float32)


def _candidates(grid,cut,np,ndimage):
    lab,n=ndimage.label(grid>cut,structure=np.ones((3,3)))
    return lab,int(n),sorted(range(1,n+1),key=lambda i:-grid[lab==i].max())[:5]


def _region_vec(f,grid_mask,g,torch,np,shape_function):
    # Preserve the GPU selected-index reduction; no CPU patch-feature mean.
    gh,gw=g.shape[0]//14,g.shape[1]//14
    px=np.kron(grid_mask.reshape(gh,gw),np.ones((14,14),bool))
    fv=f[torch.from_numpy(grid_mask.flatten()).to(f.device)].mean(0).cpu().numpy()
    return np.concatenate([fv,shape_function(px,g)])


def _rle(mask,np):
    rows=[]
    for y in range(mask.shape[0]):
        columns=np.flatnonzero(mask[y]);start=None;previous=None
        for column in columns:
            x=int(column)
            if start is None:start=x
            elif x!=previous+1:rows.append([y,start,previous+1]);start=x
            previous=x
        if start is not None:rows.append([y,start,previous+1])
    return rows


class ComponentTypeProducer:
    """One explicit fixed numeric-head load; sequential same-forward requests."""
    def __init__(self,registration,base_site,torch_module,numpy_module,check_stop):
        require(registration.get('component_type_policy')==POLICY,'explicit_component_policy')
        self.registration=registration;self.torch=torch_module;self.np=numpy_module
        self.base_site=_canonical(base_site);self.source=_registered_source(registration,SELF)
        _read(self.source,1024**2)
        require(_registered_source(registration,'mnc_harness/team_numeric_type_head_v1.py')==NUMERIC_SOURCE,'fixed_numeric_source_registered')
        require(_registered_source(registration,'qa-output/team-type-numeric-export-v1/type-numeric-v1.json')==NUMERIC_ASSET,'fixed_numeric_asset_held_source')
        self.head_load_count=0;self.attempts=0;self.completed=0;self.requests=0
        self._dependency_registration(registration,check_stop)
        raw=_read(NUMERIC_SOURCE,1024**2);_read(NUMERIC_ASSET,1024**2);check_stop()
        module=ModuleType('_fixed_team_numeric_type_head_v1');module.__file__=NUMERIC_SOURCE['path']
        # Execute exactly the checked source bytes, never an importloader or pyc.
        exec(compile(raw,NUMERIC_SOURCE['path'],'exec'),module.__dict__)
        require(module.NUMERIC_SHA==NUMERIC_ASSET['sha256']and module.DIMENSIONS==392,'numeric_contract')
        self.head=module.RegisteredNumericTypeHead();self.head_load_count+=1
        self._load_geometry(check_stop);self.verify();check_stop()

    def _dependency_registration(self,registration,check_stop):
        config=registration.get('component_type_dependencies')
        require(config=={'kind':'fixed_official_geometry_overlay_v1','overlay_site':str(OVERLAY),
            'provenance':GEOMETRY_PROVENANCE,'site_manifest':GEOMETRY_MANIFEST,'Root_reviewed':True},'explicit_fixed_dependency_authority')
        require(OVERLAY.is_dir()and self.base_site==ROOT/'runtime/environments/patchcore-cuda-cp312-v1/Lib/site-packages','fixed_geometry_and_GPU_sites')
        require(all(any(r==ref for r in registration['source_pins'])for ref in(GEOMETRY_PROVENANCE,GEOMETRY_MANIFEST)),'dependency_metadata_held_sources')
        self.provenance_raw=_read(GEOMETRY_PROVENANCE,1024**2)
        raw=_read(GEOMETRY_MANIFEST,1024**2);value=json.loads(raw,object_pairs_hook=_unique)
        require(type(value)is list and len(value)==643,'exact_overlay_inventory_count')
        rows={};total=0
        for index,item in enumerate(value):
            if index%16==0:check_stop()
            require(type(item)is dict and set(item)=={'path','sha256','bytes','wheel'}and type(item['path'])is str,'overlay_inventory_row')
            relative=Path(item['path']);require(not relative.is_absolute()and '..'not in relative.parts,'relative_overlay_path')
            p=_canonical(OVERLAY/relative);require(p.is_relative_to(OVERLAY)and p.suffix.lower()not in('.pth','.pyc'),'fixed_no_PTH_no_pyc_overlay_file')
            row={'path':str(p),'sha256':item['sha256'],'bytes':item['bytes']}
            key=os.path.normcase(str(p));require(key not in rows,'unique_dependency_file');rows[key]=row
            total+=row['bytes'];require(total<=27512500,'exact_overlay_total_bound');_read(row,allow_empty=True)
        require(total==27512500,'exact_overlay_total_bytes')
        actual=set()
        for directory,subdirs,files in os.walk(OVERLAY,followlinks=False):
            _canonical(directory)
            for subdir in subdirs:_canonical(Path(directory)/subdir)
            for filename in files:actual.add(os.path.normcase(str(_canonical(Path(directory)/filename))))
        require(actual==set(rows),'overlay_no_unregistered_files_or_pyc')
        self.dependency_ref=GEOMETRY_MANIFEST;self.dependency_raw=raw;self.dependency_rows=rows
        self.dependency_identity={key:_identity(_canonical(row['path']))for key,row in rows.items()}
        self.asset_identity={r['path']:_identity(_canonical(r['path']))for r in(NUMERIC_SOURCE,NUMERIC_ASSET,self.source)}

    def _with_overlay(self,operation):
        # Only this literal reviewed site is temporarily added, then exact slots restored.
        before=list(sys.path)
        try:
            require(str(OVERLAY)not in sys.path,'overlay_not_preexisting_broad_fallback')
            sys.path.insert(0,str(OVERLAY));return operation()
        finally:sys.path[:]=before

    def _load_geometry(self,check_stop):
        global np,ndimage,cc_label,regionprops
        before=set(sys.modules)
        def load_geometry():
            import scipy
            import scipy.ndimage as ndi
            import skimage
            import skimage.measure as measure
            return scipy,ndi,skimage,measure,measure.label,measure.regionprops
        check_stop();scipy,ndi,skimage,measure,label_function,props_function=self._with_overlay(load_geometry);check_stop()
        actual={'numpy':self.np,'scipy':scipy,'scipy.ndimage':ndi,'skimage':skimage,'skimage.measure':measure}
        for name,module in actual.items():
            p=_canonical(module.__file__)
            if name.startswith('skimage'):
                require(p.is_relative_to(OVERLAY),'skimage_actual_fixed_overlay')
                _read(self.dependency_rows[os.path.normcase(str(p))],allow_empty=True)
            else:require(p.is_relative_to(self.base_site),'numpy_scipy_actual_registered_GPU_site')
        for name,module in(('numpy',self.np),('scipy',scipy),('skimage',skimage)):
            require(module.__version__==GEOMETRY_VERSIONS[name],'actual_module_version')
        # Every newly imported site file must belong to the exact approved inventory.
        for name in set(sys.modules)-before:
            module=sys.modules.get(name);filename=getattr(module,'__file__',None)
            if filename:
                p=Path(filename).absolute()
                if p.is_relative_to(OVERLAY):
                    require(os.path.normcase(str(_canonical(p)))in self.dependency_rows,'new_geometry_module_inventory_membership')
                elif p.is_relative_to(self.base_site):
                    require(p.relative_to(self.base_site).parts[0]in('numpy','scipy','networkx','PIL'),'fixed_reused_GPU_dependency_package')
        np=self.np;ndimage=ndi;cc_label=label_function;regionprops=props_function
        self.ndimage=ndi;self.geometry_modules=actual

    def verify(self):
        require(self.registration.get('component_type_policy')==POLICY,'policy_unchanged')
        require(_read(self.dependency_ref,4*1024**2)==self.dependency_raw,'dependency_manifest_unchanged')
        require(_read(GEOMETRY_PROVENANCE,1024**2)==self.provenance_raw,'dependency_provenance_unchanged')
        for p,expected in self.asset_identity.items():require(_identity(_canonical(p))==expected,'fixed_head_asset_identity')
        for key,row in self.dependency_rows.items():require(_identity(_canonical(row['path']))==self.dependency_identity[key],'geometry_file_identity_unchanged')
        for name,module in self.geometry_modules.items():require(sys.modules.get(name)is module,'same_geometry_module_object')
        for module in tuple(sys.modules.values()):
            filename=getattr(module,'__file__',None)
            if filename:
                p=Path(filename).absolute()
                if p.is_relative_to(OVERLAY):require(os.path.normcase(str(_canonical(p)))in self.dependency_rows,'live_overlay_module_inventory')
        require(self.head_load_count==1,'one_numeric_head_load')

    def status(self):
        return {'type_head_load_count':self.head_load_count,'type_component_attempts':self.attempts,
            'type_component_completed':self.completed,'type_requests_completed':self.requests}

    def produce(self,f,grid,g,cut,native_size,Image,binding,check_stop):
        self.verify();check_stop();np=self.np;torch=self.torch
        require(torch.is_tensor(f)and f.is_cuda and f.dtype==torch.float32 and len(f.shape)==2 and f.shape[1]==384,'same_forward_GPU_FP32_features')
        require(type(grid)is np.ndarray and grid.dtype==np.dtype('float32')and grid.ndim==2 and bool(np.isfinite(grid).all())
            and type(g)is np.ndarray and g.dtype==np.dtype('float32')and g.ndim==2 and bool(np.isfinite(g).all()),'original_finite_grayscale_grid')
        gh,gw=grid.shape
        require(g.shape==(gh*14,gw*14)and f.shape[0]==gh*gw and 0<gh<=57 and 0<gw<=57,'same_patch_and_scaled_geometry')
        require(type(cut)is float and math.isfinite(cut)and 0<cut<1,'original_raw_cut')
        require(type(native_size)in(tuple,list)and len(native_size)==2 and all(type(v)is int and 14<=v<=1024 for v in native_size),'native_size')
        require(type(binding)is dict and set(binding)=={'manifest_sha256','image_sha256','decoded_pixel_sha256','product','owner_session_id','warm_worker_id','warm_sequence'},'closed_query_binding_fields')
        require(binding['product']in('AMF','ANMF')and type(binding['warm_sequence'])is int and binding['warm_sequence']>0,'original_query_product_sequence')
        for name in('manifest_sha256','image_sha256','decoded_pixel_sha256'):
            value=binding[name];require(type(value)is str and len(value)==64 and all(c in'0123456789abcdef'for c in value),'binding_digest')
        components=[];before=self.status();lab,n,selected=self._with_overlay(lambda:_candidates(grid,cut,np,self.ndimage));check_stop()
        w,h=native_size;sx,sy=w/g.shape[1],h/g.shape[0]
        with torch.inference_mode():
            for rank,label in enumerate(selected,1):
                check_stop();gm=lab==label;ys,xs=np.where(gm)
                require(bool(gm.any()),'nonempty_component')
                vec=self._with_overlay(lambda:_region_vec(f,gm.flatten(),g,torch,np,shape_feats));check_stop()
                require(type(vec)is np.ndarray and vec.dtype==np.dtype('float32')and vec.shape==(392,)and bool(np.isfinite(vec).all()),'original_finite_vector392')
                self.attempts+=1;prediction=self.head.predict_internal(vec);self.completed+=1
                require(prediction['state']=='INTERNAL_NUMERIC_TYPE_CANDIDATE_NOT_PRODUCT_QUALIFIED'
                    and type(prediction['internal_code'])is int and prediction['internal_code']in(0,1,2,3)
                    and prediction['user_probability']is None and prediction['type_qualification']is None
                    and prediction['confirmed_physical_cause']is None,'internal_unqualified_numeric_code')
                native=np.asarray(Image.fromarray(gm.astype(np.uint8)*255).resize((w,h),Image.Resampling.NEAREST))>0
                # Axis projections give the same tight bbox without allocating
                # two int64 coordinate arrays for every native positive pixel.
                ny=np.flatnonzero(native.any(axis=1));nx=np.flatnonzero(native.any(axis=0))
                require(len(nx)>0 and len(ny)>0,'native_component_nonempty')
                components.append({'component_index':rank,'original_grid_component_label':int(label),
                    'grid_bbox':[int(xs.min()),int(ys.min()),int(xs.max()+1),int(ys.max()+1)],
                    'bbox':[int(xs.min()*14*sx),int(ys.min()*14*sy),int((xs.max()+1)*14*sx),int((ys.max()+1)*14*sy)],
                    'bbox_role':'original06_grid_cell_projection_not_metrology',
                    'native_mask_bbox':[int(nx.min()),int(ny.min()),int(nx.max()+1),int(ny.max()+1)],
                    'grid_positive_cells':int(gm.sum()),'scaled_component_pixels':int(gm.sum()*14*14),
                    'native_component_pixels':int(native.sum()),'original_projected_area_px':int(gm.sum()*14*14*sx*sy),
                    'grid_mask_rle':_rle(gm,np),'grid_mask_sha256':hashlib.sha256(gm.astype(np.uint8).tobytes(order='C')).hexdigest(),
                    'native_mask_sha256':hashlib.sha256(native.astype(np.uint8).tobytes(order='C')).hexdigest(),
                    'raw_component_peak':float(grid[gm].max()),
                    'feature_sha256':hashlib.sha256(vec.astype('<f4',copy=False).tobytes(order='C')).hexdigest(),
                    'feature_dtype_order':'LE_float32_392_mean384_then_shape8',
                    'internal_type_code':prediction['internal_code'],'calibrated_probability':None,
                    'user_probability':None,'type_qualification':None,'confirmed_physical_cause':None})
                del vec,native
                check_stop()
        self.requests+=1;self.verify();check_stop();after=self.status()
        require(after['type_component_attempts']-before['type_component_attempts']==after['type_component_completed']-before['type_component_completed']==len(components),'same_request_type_call_count')
        return {'schema_version':1,'state':'complete_same_forward_internal_component_type_candidates',
            'binding':dict(binding),'feature_contract':dict(POLICY),'producer_source':dict(self.source),
            'numeric_source':dict(NUMERIC_SOURCE),'numeric_asset':dict(NUMERIC_ASSET),'dependency_manifest':dict(self.dependency_ref),
            'scaled_size':[gw*14,gh*14],'grid_size':[gw,gh],'native_size':[w,h],
            'positive_grid_component_count':n,'selected_component_count':len(components),'unprocessed_component_count':n-len(components),
            'components':components,'actual_type_model_calls':len(components),'type_head_load_count':1,
            'counts_before':before,'counts_after':after,'extra_backbone_forwards':0,'GT_loaded':False,
            'calibrated_probability':None,'user_probability':None,'type_qualification':None,'confirmed_physical_cause':None,
            'code_scope':{'0':'unknown','1':'scratch_abrasion_not_verified_crack','2':'dent_shape_group_not_confirmed_depth_or_dent','3':'discoloration_ink_not_confirmed_physical_contamination'}}
