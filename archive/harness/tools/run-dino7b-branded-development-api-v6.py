"""Opt-in selected7B presentation; model execution registration stays at v5."""
from pathlib import Path
import argparse,json,sys
ROOT=Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:sys.path.insert(0,str(ROOT))


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--source-freeze',type=Path,required=True)
    parser.add_argument('--presentation-freeze',type=Path,required=True)
    parser.add_argument('--store',type=Path)
    parser.add_argument('--port',type=int,default=8790)
    parser.add_argument('--serve',action='store_true')
    parser.add_argument('--display-only',action='store_true')
    parser.add_argument('--check-display-only',action='store_true')
    args=parser.parse_args()
    from mnc_harness.dino7b_branded_reference_api_v6 import validate_registration,create_app
    validate_registration(args.source_freeze,args.presentation_freeze)
    if args.check_display_only:
        from mnc_harness.company_branding_v2 import brand_html,MARKER
        output=brand_html('<html><head></head><body><header class="document-header"><div><h1>KO · VI</h1></div></header></body></html>')
        if MARKER not in output:raise ValueError('presentation_header_check_failed')
        print(json.dumps({'state':'presentation_registration_and_logo_checked_no_model_no_server',
            'new_model_forwards':0,'new_optimizer_updates':0,'original_model_source_count':50}))
        return
    if not args.serve:
        print('source_only_no_execution');return
    if args.store is None:parser.error('--store is required with --serve')
    import uvicorn
    app=create_app(args.store,source_freeze=args.source_freeze,presentation_freeze=args.presentation_freeze,
                   display_only=args.display_only)
    uvicorn.run(app,host='127.0.0.1',port=args.port,access_log=False,log_level='warning')


if __name__=='__main__':main()
