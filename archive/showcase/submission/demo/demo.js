/* Isolated, in-memory DEMO. No fetch/POST, model, backend, operational storage or history writes. */
(()=>{'use strict';
const $=id=>document.getElementById(id),ns='http://www.w3.org/2000/svg';
const rows=`brand|품질검사|Kiểm tra chất lượng|Quality inspection
demo|시연 모드|Chế độ demo|Demo mode
live|실제 연결 화면 ↗|Giao diện kết nối thực ↗|Live connection screen ↗
title|사진에서 품질 기록까지.|Từ ảnh đến hồ sơ chất lượng.|From photo to quality record.
intro|사진을 선택하고 검사 부위를 확인한 뒤, 시연 결과와 보고서를 완성하세요.|Chọn ảnh, kiểm tra các vùng rồi hoàn thành kết quả và báo cáo minh họa.|Choose a photo, review its regions, then complete the example results and report.
memory|브라우저 안에서만 동작 · 모델 호출 없음|Chỉ trong trình duyệt · Không gọi mô hình|Browser only · No model calls
stepPhoto|사진 · 품목|Ảnh · Sản phẩm|Photo · Product
stepROI|부위 검토 · 확정|Duyệt vùng · Xác nhận|Review · Confirm regions
stepResult|시연 결과|Kết quả minh họa|Example results
stepReport|보고서 · PDF|Báo cáo · PDF|Report · PDF
input|사진 준비|CHUẨN BỊ ẢNH|PREPARATION
setupTitle|검사 준비|Chuẩn bị kiểm tra|Prepare inspection
scope|시연용 입력은 실제 제조 공정·합불 이력을 의미하지 않습니다.|Dữ liệu minh họa không phải lịch sử sản xuất hay kết luận đạt/lỗi thực tế.|Demo inputs do not establish actual manufacturing processes or inspection decisions.
customer|거래처|Khách hàng|Customer
product|품목|Sản phẩm|Product
process|공정 · 검토 시나리오|Công đoạn · Kịch bản kiểm tra|Process · Review scenario
operator|작업자|Người vận hành|Operator
sample|공개 샘플 선택|Chọn ảnh mẫu công khai|Choose public sample
chooseFile|내 사진 선택|Chọn ảnh của bạn|Choose your photo
photoEmpty|PNG · JPEG / 원본 좌표 유지|PNG · JPEG / Giữ tọa độ gốc|PNG · JPEG / Original coordinates
workspace|검사 부위|VÙNG KIỂM TRA|REGION WORKSPACE
roiTitle|확인할 곳을 정확하게.|Chọn đúng vùng cần xem.|A closer look, precisely placed.
prepared|준비된 시연 예시|Ví dụ minh họa có sẵn|Prepared demo example
suggestTitle|ROI 자동제안|Tự động gợi ý ROI|Automatic ROI suggestions
suggestNote|작은 국소 부위를 초안으로 제안합니다. 모델 검출이나 불량 판정이 아닙니다. 위치와 크기를 직접 검토하세요.|Gợi ý các vùng nhỏ cục bộ làm bản nháp. Đây không phải phát hiện của mô hình hay kết luận lỗi. Hãy tự kiểm tra vị trí và kích thước.|Small local regions are proposed as a draft. These are not model detections or defect decisions. Review their positions and sizes.
count|후보 수|Số vùng gợi ý|Candidate count
suggest|ROI 자동제안|Tự động gợi ý ROI|Suggest ROIs
original|원본 사진|Ảnh gốc|Original photo
width|너비|Chiều rộng|Width
height|높이|Chiều cao|Height
applyCoordinates|좌표 적용|Áp dụng tọa độ|Apply coordinates
coordinateNote|원본 픽셀 기준. 모서리·변 핸들, 숫자 입력, ±1픽셀 버튼과 방향키로 조정하세요.|Theo pixel ảnh gốc. Dùng tay nắm góc/cạnh, nhập số, nút ±1 pixel hoặc phím mũi tên.|Original-image pixels. Adjust with corner/edge handles, numeric inputs, ±1-pixel buttons or arrow keys.
regions|검사 부위|Vùng kiểm tra|Inspection regions
noRegions|자동제안으로 시작하거나 사진 위에 직접 영역을 그리세요.|Bắt đầu với gợi ý hoặc vẽ vùng trực tiếp trên ảnh.|Start with suggestions or draw regions directly on the photo.
regionName|선택 부위 이름|Tên vùng đã chọn|Selected region name
remove|선택 삭제|Xóa vùng chọn|Delete selected
saveROI|부위 저장|Lưu vùng|Save regions
confirmNote|현재 사진의 부위와 범위를 확인한 뒤 명시적으로 확정하세요.|Kiểm tra vùng và phạm vi trên ảnh hiện tại rồi xác nhận rõ ràng.|Review the regions and their extents on this photo, then explicitly confirm.
confirm|검사 부위 확정|Xác nhận vùng kiểm tra|Confirm inspection regions
demoProcessing|시연 처리|XỬ LÝ MINH HỌA|DEMO PROCESSING
runTitle|다음 단계로 이어가기|Tiếp tục bước tiếp theo|Continue the workflow
runNote|확정한 부위를 바탕으로 준비된 관찰·원인·조치 예시를 보여줍니다.|Hiển thị ví dụ quan sát, nguyên nhân và hành động cho các vùng đã xác nhận.|Show prepared observation, cause and action examples for the confirmed regions.
inspect|시연 검사 시작|Bắt đầu kiểm tra minh họa|Start demo inspection
cancel|시연 처리 취소|Hủy xử lý minh họa|Cancel demo processing
resultsKicker|검토 기록|NỘI DUNG KIỂM TRA|REVIEW
results|부위별 시연 결과|Kết quả minh họa theo vùng|Example results by region
exampleNotVerdict|준비된 예시 · 실제 합불 판정 아님|Ví dụ có sẵn · Không phải kết luận đạt/lỗi|Prepared example · No actual pass/fail decision
resultNote|사진의 부위별 검토 흐름을 보여주는 예시입니다. 실제 불량·유형·원인 또는 측정값을 모델이 산출한 결과가 아닙니다.|Ví dụ minh họa quy trình kiểm tra theo vùng. Không phải lỗi, loại lỗi, nguyên nhân hay số đo do mô hình thực tế tạo ra.|Examples illustrate a region-review workflow. They are not actual defects, types, causes or measurements produced by a model.
recordTitle|검토 내용을 기록으로.|Lưu nội dung kiểm tra.|Turn review into a record.
recordNote|의견을 작성하고 시연 보고서를 차수별로 저장하세요.|Viết ý kiến và lưu báo cáo minh họa theo phiên bản.|Write notes and save the example report by revision.
writeReport|시연 보고서 작성|Soạn báo cáo minh họa|Write example report
reportTitle|시연 검사 보고서|Báo cáo kiểm tra minh họa|Example inspection report
exampleReport|예시 보고서|Báo cáo minh họa|Example report
reportHistory|저장 차수|Phiên bản đã lưu|Saved revision
reloadReport|저장본 다시 읽기|Đọc lại bản đã lưu|Reload saved report
notes|검토 의견|Ý kiến kiểm tra|Review notes
notesNote|작업자 작성 내용은 입력한 언어 그대로 보존합니다.|Giữ nguyên ngôn ngữ nội dung do người vận hành nhập.|Operator-written text is preserved in its original language.
reportAuthor|보고서 작성자|Người lập báo cáo|Report author
saveReport|새 차수로 저장|Lưu phiên bản mới|Save as new revision
discard|미저장 편집 취소|Hủy bản sửa chưa lưu|Discard unsaved edits
pdfNote|PDF는 선택한 저장 차수에서 만듭니다.|PDF được tạo từ phiên bản đã lưu được chọn.|PDF uses the selected saved revision.
pdf|PDF 내보내기|Xuất PDF|Export PDF
openPDF|PDF 다시 열기|Mở lại PDF|Open PDF again
footer|별도 시연 화면 · 실제 모델·운영 기록과 분리|Giao diện minh họa riêng · Tách biệt mô hình và hồ sơ vận hành thực|Separate demo · Isolated from real models and operational records
defaultProduct|금속 부품 외관 시연|Minh họa ngoại quan chi tiết kim loại|Metal-part appearance demo
defaultProcess|외관 검토 시연|Minh họa kiểm tra ngoại quan|Appearance-review demo
defaultOperator|시연 작업자|Người vận hành minh họa|Demo operator
region|검토 부위|Vùng cần xem|Review region
draft|편집 초안 · 저장 필요|Bản nháp · Cần lưu|Editing draft · Save required
saved|저장됨 · 명시 확정 필요|Đã lưu · Cần xác nhận|Saved · Confirmation required
confirmed|현재 부위 확정됨|Đã xác nhận vùng hiện tại|Current regions confirmed
photoLoaded|사진을 선택했습니다. ROI 자동제안 또는 영역 그리기로 시작하세요.|Đã chọn ảnh. Bắt đầu bằng gợi ý ROI hoặc vẽ vùng.|Photo selected. Start with ROI suggestions or draw a region.
sampleUnavailable|공개 시연 사진이 아직 준비되지 않았습니다. 내 사진을 선택할 수 있습니다.|Ảnh mẫu chưa sẵn sàng. Bạn có thể chọn ảnh của mình.|The public sample is not ready. You can choose your own photo.
imageError|사진을 읽지 못했습니다. PNG 또는 JPEG 원본을 확인하세요.|Không đọc được ảnh. Kiểm tra tệp PNG hoặc JPEG gốc.|Could not read the photo. Check the original PNG or JPEG file.
countError|후보 수는 1~32 사이의 정수로 입력하세요.|Nhập số vùng là số nguyên từ 1 đến 32.|Enter an integer candidate count from 1 to 32.
photoRequired|먼저 사진을 선택하세요.|Chọn ảnh trước.|Choose a photo first.
maxRegions|최대 32개 부위를 사용할 수 있습니다.|Có thể dùng tối đa 32 vùng.|At most 32 regions are supported.
badGeometry|사진 범위 안의 정수 좌표와 1픽셀 이상의 크기를 입력하세요.|Nhập tọa độ nguyên trong ảnh và kích thước ít nhất 1 pixel.|Enter integer coordinates within the photo and dimensions of at least one pixel.
changed|부위가 변경되었습니다. 현재 확정·결과가 해제되었습니다. 다시 저장·확정하세요.|Vùng đã đổi. Xác nhận và kết quả hiện tại bị vô hiệu. Lưu và xác nhận lại.|Regions changed. Current confirmation and results were invalidated. Save and confirm again.
geometrySaved|부위를 저장했습니다. 사진에서 범위를 확인한 뒤 확정하세요.|Đã lưu vùng. Kiểm tra phạm vi trên ảnh rồi xác nhận.|Regions saved. Review their extents on the photo, then confirm.
geometryConfirmed|현재 사진의 부위를 명시적으로 확정했습니다.|Đã xác nhận rõ ràng các vùng của ảnh hiện tại.|Current photo regions explicitly confirmed.
confirmRequired|부위를 저장하고 명시적으로 확정한 뒤 진행하세요.|Lưu và xác nhận rõ ràng các vùng trước khi tiếp tục.|Save and explicitly confirm the regions before continuing.
reviewUnsaved|보고서의 미저장 편집을 저장하거나 취소한 뒤 진행하세요.|Lưu hoặc hủy bản sửa báo cáo chưa lưu trước khi tiếp tục.|Save or discard unsaved report edits before continuing.
suggested|시연 후보를 초안에 적용했습니다. 직접 조정하고 저장·확정하세요.|Đã áp dụng vùng gợi ý vào bản nháp. Tự điều chỉnh, lưu và xác nhận.|Demo candidates applied to the draft. Adjust, save and confirm them.
processing1|시연 처리 · 확정 부위 확인|Xử lý minh họa · Kiểm tra vùng xác nhận|Demo processing · Checking confirmed regions
processing2|시연 처리 · 준비된 검토 예시 구성|Xử lý minh họa · Chuẩn bị ví dụ kiểm tra|Demo processing · Arranging prepared examples
processing3|시연 처리 · 결과 화면 준비|Xử lý minh họa · Chuẩn bị kết quả|Demo processing · Preparing the results
demoComplete|시연 처리를 마쳤습니다. 실제 모델을 호출하지 않았습니다.|Đã hoàn tất minh họa. Không gọi mô hình thực tế.|Demo processing complete. No actual model was called.
cancelled|시연 처리를 취소했습니다. 결과를 만들지 않았습니다.|Đã hủy xử lý minh họa. Không tạo kết quả.|Demo processing cancelled. No result was created.
type|유형|Loại|Type
cause|원인|Nguyên nhân|Cause
action|조치|Hành động|Action
holeType|구멍 주변 표면 검토 예시|Ví dụ xem bề mặt quanh lỗ|Example review of surfaces around holes
holeCause|구멍 주변의 밝기 차이는 조명·관찰 각도 또는 표면 상태에 따라 달라질 수 있습니다.|Độ sáng quanh lỗ có thể thay đổi theo ánh sáng, góc nhìn hoặc tình trạng bề mặt.|Brightness around holes can vary with lighting, viewing angle or surface condition.
holeAction|확대한 원본에서 가장자리와 주변 표면을 비교하고 조명 각도를 바꾸어 다시 확인하세요.|Đối chiếu cạnh và bề mặt xung quanh trên ảnh gốc phóng to, rồi kiểm tra lại với góc chiếu sáng khác.|Compare edges and nearby surfaces in the enlarged original, then review under a different lighting angle.
reflectionType|반사·밝기 차이 검토 예시|Ví dụ xem khác biệt phản xạ và độ sáng|Example review of reflection and brightness variation
reflectionCause|금속 표면의 반사는 빛의 방향과 관찰 각도에 따라 다르게 보일 수 있습니다.|Phản xạ trên bề mặt kim loại có thể khác theo hướng sáng và góc nhìn.|Metal-surface reflections can change with light direction and viewing angle.
reflectionAction|다른 각도의 사진과 대조하고 표면의 실제 자국인지 반사인지 구분해 기록하세요.|Đối chiếu ảnh ở góc khác để phân biệt dấu bề mặt với phản xạ rồi ghi lại.|Compare another view, distinguish surface marks from reflections and record the observation.
lineType|선형 표면 흔적 검토 예시|Ví dụ xem dấu bề mặt dạng đường|Example review of linear surface traces
lineCause|선무늬는 가공·접촉 흔적 또는 반사 차이일 수 있어 사진만으로 원인을 확정하기 어렵습니다.|Đường vân có thể là dấu gia công, tiếp xúc hoặc khác biệt phản xạ; ảnh riêng lẻ khó xác định nguyên nhân.|Lines may relate to machining, contact traces or reflections; a photo alone cannot establish their cause.
lineAction|선무늬의 방향·연속성과 주변 표면을 확대 비교하고 추가 점검이 필요한지 검토하세요.|Phóng to để so sánh hướng, tính liên tục và bề mặt xung quanh, rồi xem có cần kiểm tra thêm không.|Compare the direction and continuity of lines against the nearby surface at higher magnification and consider further review.
exampleCaption|해당 부위의 검토 흐름을 위한 준비된 예시입니다.|Ví dụ có sẵn cho quy trình kiểm tra vùng này.|Prepared example for reviewing this region.
reportDraft|작성 중 · 아직 저장되지 않음|Đang soạn · Chưa lưu|Draft · Not saved
reportSaved|시연 보고서를 새 차수로 저장했습니다.|Đã lưu báo cáo minh họa thành phiên bản mới.|Example report saved as a new revision.
savedRevision|저장본|Bản đã lưu|Saved report
pastRevision|과거 시연 차수 · 현재 부위와 별개|Phiên bản minh họa cũ · Tách biệt vùng hiện tại|Past demo revision · Separate from current regions
unsaved|미저장 편집|Bản sửa chưa lưu|Unsaved edits
noSavedReport|먼저 시연 보고서를 저장하세요.|Lưu báo cáo minh họa trước.|Save the example report first.
pdfUnavailable|PDF 모듈이 준비되지 않았습니다. 저장 보고서는 유지됩니다.|Mô-đun PDF chưa sẵn sàng. Báo cáo đã lưu vẫn được giữ.|PDF module is not ready. The saved report is preserved.
pdfBusy|저장 차수의 시연 PDF를 만들고 있습니다.|Đang tạo PDF minh họa từ phiên bản đã lưu.|Creating an example PDF from the saved revision.
pdfDone|선택한 저장 차수의 PDF를 다운로드했습니다. 다시 열어 확인할 수 있습니다.|Đã tải PDF của phiên bản đã chọn. Có thể mở lại để kiểm tra.|The selected saved revision was downloaded as PDF. You can open it again to review.
pdfStale|선택 상태가 바뀌어 다운로드하지 않았습니다. 저장 차수와 언어를 확인한 뒤 다시 내보내세요.|Lựa chọn đã đổi nên không tải xuống. Kiểm tra phiên bản và ngôn ngữ rồi xuất lại.|Selection changed, so nothing was downloaded. Check the saved revision and language before exporting again.
pdfError|PDF를 만들지 못했습니다. 저장 보고서는 유지됩니다.|Không tạo được PDF. Báo cáo đã lưu vẫn được giữ.|Could not create the PDF. The saved report is preserved.
photo|사진|Ảnh|Photo
revision|차수|Phiên bản|Revision
savedAt|저장 시각|Thời gian lưu|Saved at
source|공개 사진 출처|Nguồn ảnh công khai|Public photo source
unknownProduct|사용자 사진 · 검토 예시|Ảnh người dùng · Ví dụ kiểm tra|User photo · Review example
language|언어|Ngôn ngữ|Language
workflow|검사 진행 단계|Các bước kiểm tra|Inspection workflow`;
const lex={};for(const line of rows.split('\n')){const [key,ko,vi,en]=line.split('|');lex[key]={ko,vi,en};}
let language='ko';const t=key=>lex[key]?.[language]||key;
const state={photo:null,photoToken:0,viewEpoch:0,regions:[],selected:null,revision:0,savedRevision:-1,confirmedRevision:-1,busy:false,run:0,progress:0,result:null,reports:[],draft:null,selectedReport:null,reportDirty:false,reportVisible:false,pdfBusy:false,lastPDF:null};
const listeners=[],objectURLs=[],pdfCache=new Map();let pointer=null,timers=[],photoLoadEpoch=0;
const current=()=>state.regions.find(region=>region.id===state.selected)||null;
const locked=()=>state.busy||state.reportDirty;
const label=region=>region.label||`${t('region')} ${region.number}`;
const clone=value=>structuredClone(value);
const text=(tag,value,className)=>{const node=document.createElement(tag);node.textContent=value;if(className)node.className=className;return node;};
const svg=(tag,attrs={})=>{const node=document.createElementNS(ns,tag);for(const[key,value]of Object.entries(attrs))node.setAttribute(key,String(value));return node;};
function notice(key){$('message').textContent=t(key);$('message').dataset.key=key;$('message').hidden=false;}
function signal(selection=false){window.dispatchEvent(new Event(selection?'mnc-roi-selection-change':'mnc-roi-editor-state-change'));}
function invalidate(){state.viewEpoch++;state.revision++;state.savedRevision=-1;state.confirmedRevision=-1;state.result=null;state.draft=null;state.reportDirty=false;state.lastPDF=null;if(state.reports.length)state.selectedReport=state.reports.at(-1).revision;notice('changed');}
function validBox(box){return state.photo&&Array.isArray(box)&&box.length===4&&box.every(Number.isSafeInteger)&&box[0]>=0&&box[1]>=0&&box[2]>box[0]&&box[3]>box[1]&&box[2]<=state.photo.width&&box[3]<=state.photo.height;}
function setSelected(box,expectedRevision=state.revision){const region=current();if(locked()||!region||expectedRevision!==state.revision||!validBox(box))return false;const next={x:box[0],y:box[1],width:box[2]-box[0],height:box[3]-box[1]};if(Object.keys(next).every(key=>region[key]===next[key]))return false;Object.assign(region,next);invalidate();render();return true;}
function addRegion(box){if(locked()||!validBox(box)||state.regions.length>=32)return false;const region={id:crypto.randomUUID(),number:state.regions.length+1,label:'',x:box[0],y:box[1],width:box[2]-box[0],height:box[3]-box[1]};state.regions.push(region);state.selected=region.id;invalidate();render();signal(true);return true;}
function selectAt(point){if(locked())return false;const region=[...state.regions].reverse().find(r=>point[0]>=r.x&&point[0]<=r.x+r.width&&point[1]>=r.y&&point[1]<=r.y+r.height);if(!region)return false;if(state.selected!==region.id)state.viewEpoch++;state.selected=region.id;render();signal(true);return true;}
function selectedBox(){const r=current();return r?[r.x,r.y,r.x+r.width,r.y+r.height]:null;}
window.mncGetSelectedROIGeometry=()=>{const r=current();if(!r)return null;return {id:r.id,revision:state.revision,x:r.x,y:r.y,width:r.width,height:r.height,imageWidth:state.photo.width,imageHeight:state.photo.height,locked:locked(),reason:state.busy?'busy':state.reportDirty?'reportDirty':undefined};};
window.mncFineAdjustROI=request=>{const r=current();if(!r||locked()||!request||request.expectedRevision!==undefined&&request.expectedRevision!==state.revision||request.selectedId!==undefined&&request.selectedId!==r.id)return false;const before=state.revision,b=selectedBox(),delta=request.delta;if(!Number.isSafeInteger(delta)||Math.abs(delta)>32)return false;
 if(request.kind==='move'){const movement={left:[-delta,0],right:[delta,0],up:[0,-delta],down:[0,delta]}[request.direction];if(!movement)return false;const x=Math.max(0,Math.min(state.photo.width-r.width,r.x+movement[0])),y=Math.max(0,Math.min(state.photo.height-r.height,r.y+movement[1]));return setSelected([x,y,x+r.width,y+r.height],before);}
 if(request.kind==='field'){if(!['x','y','width','height'].includes(request.field))return false;const next={...r,[request.field]:r[request.field]+delta};return setSelected([next.x,next.y,next.x+next.width,next.y+next.height],before);}
 if(request.kind==='edge'){if(request.edge==='left')b[0]+=delta;else if(request.edge==='right')b[2]+=delta;else if(request.edge==='top')b[1]+=delta;else if(request.edge==='bottom')b[3]+=delta;else return false;return setSelected(b,before);}return false;};
window.mncApplyPreparedROI=count=>{if(locked()||!state.photo||!Number.isInteger(count)||count<1||count>32)return false;const W=state.photo.width,H=state.photo.height,w=Math.max(1,Math.round(W*.095)),h=Math.max(1,Math.round(H*.10));const columns=Math.ceil(Math.sqrt(count)),rows=Math.ceil(count/columns);state.regions=[];for(let i=0;i<count;i++){const cx=(i%columns+1)/(columns+1),cy=(Math.floor(i/columns)+1)/(rows+1);state.regions.push({id:crypto.randomUUID(),number:i+1,label:'',x:Math.max(0,Math.min(W-w,Math.round(W*cx-w/2))),y:Math.max(0,Math.min(H-h,Math.round(H*cy-h/2))),width:w,height:h});}state.selected=state.regions[0].id;invalidate();notice('suggested');render();signal(true);return true;};
window.mncDemoState=()=>({mode:'demo',modelCalls:0,backendCalls:0,photoLoaded:!!state.photo,regionCount:state.regions.length,revision:state.revision,savedRevision:state.savedRevision,confirmedRevision:state.confirmedRevision,busy:state.busy,resultCurrent:!!state.result,reportRevisions:state.reports.map(r=>r.revision)});
function geometryStatus(){return state.confirmedRevision===state.revision?'confirmed':state.savedRevision===state.revision?'saved':'draft';}
function exampleFor(index){return ['hole','reflection','line'][index%3];}
function projectRegion(region,index,locale=language){const code=region.example||exampleFor(index),word=key=>lex[key]?.[locale]||key;return {...region,label:region.label||`${word('region')} ${region.number}`,type:word(code+'Type'),cause:word(code+'Cause'),actions:word(code+'Action'),notes:region.notes||''};}
function metadata(){return {customer:$('customer').value.trim(),product:$('product').value.trim(),process:$('process').value.trim(),operator:$('operator').value.trim()||t('defaultOperator'),photoName:state.photo?.name||''};}
function setWorkflow(){const active=state.reportVisible?'stepReport':state.result?'stepResult':state.photo?'stepROI':'stepPhoto';for(const id of ['stepPhoto','stepROI','stepResult','stepReport'])if(id===active)$(id).setAttribute('aria-current','step');else $(id).removeAttribute('aria-current');}
function renderGeometry(){const layer=$('regionsLayer');layer.replaceChildren();$('regions').replaceChildren();for(const [index,r]of state.regions.entries()){const rect=svg('rect',{x:r.x,y:r.y,width:r.width,height:r.height,class:r.id===state.selected?'region selected':'region'}),number=svg('text',{x:r.x+3,y:r.y+Math.min(20,r.height*.4),class:'region-label'});number.textContent=String(index+1);layer.append(rect,number);const li=document.createElement('li'),button=document.createElement('button');button.type='button';button.setAttribute('aria-selected',String(r.id===state.selected));button.disabled=locked();button.append(text('span',String(index+1),'region-number'),text('span',label(r)));button.addEventListener('click',()=>{if(locked())return;if(state.selected!==r.id)state.viewEpoch++;state.selected=r.id;render();signal(true);});li.append(button);$('regions').append(li);}
 const r=current();for(const [id,key]of [['x','x'],['y','y'],['w','width'],['h','height']]){const field=$(id);if(document.activeElement!==field)field.value=r?String(r[key]):'';field.disabled=!r||locked();}if(document.activeElement!==$('regionName'))$('regionName').value=r?label(r):'';$('regionName').disabled=!r||locked();$('applyGeometry').disabled=!r||locked();$('remove').disabled=!r||locked();$('regionCount').textContent=String(state.regions.length);$('noRegions').hidden=!!state.regions.length;$('save').disabled=locked()||!state.regions.length||state.savedRevision===state.revision;$('confirm').disabled=locked()||!state.regions.length||state.savedRevision!==state.revision||state.confirmedRevision===state.revision;$('suggest').disabled=locked();$('candidateCount').disabled=locked();$('geometryStatus').textContent=t(geometryStatus());$('geometryStatus').dataset.state=geometryStatus();for(const listener of listeners)listener();signal();}
function renderResults(){const panel=$('resultPanel');panel.hidden=!state.result;if(!state.result)return;$('resultCards').replaceChildren();state.result.regions.forEach((r,index)=>{const p=projectRegion(r,index),card=document.createElement('article');card.className='result-card';const header=document.createElement('header');header.append(text('span',String(index+1),'result-number'),text('h3',p.label));const dl=document.createElement('dl');for(const [key,value]of [['type',p.type],['cause',p.cause],['action',p.actions]])dl.append(text('dt',t(key)),text('dd',value));card.append(header,dl,text('p',t('exampleCaption'),'sample-caption'));$('resultCards').append(card);});}
function chosenReport(){return state.reports.find(report=>report.revision===state.selectedReport)||null;}
function reportContent(){return state.draft||chosenReport();}
function renderReport(){const panel=$('reportPanel');panel.hidden=!state.reportVisible;if(!state.reportVisible)return;const content=reportContent();if(!content)return;
 const picker=$('reportVersions');picker.replaceChildren();if(state.draft){const o=document.createElement('option');o.value='draft';o.textContent=t('reportDraft');picker.append(o);}for(const report of [...state.reports].reverse()){const o=document.createElement('option');o.value=String(report.revision);o.textContent=`R${report.revision} · ${report.metadata.photoName}`;picker.append(o);}picker.value=state.draft?'draft':String(state.selectedReport);picker.disabled=state.reportDirty;
 const historical=!state.draft&&(content.geometryRevision!==state.revision||content.photoToken!==state.photoToken);$('reportState').textContent=t(state.reportDirty?'unsaved':state.draft?'reportDraft':historical?'pastRevision':'savedRevision');$('reportSummary').replaceChildren();for(const [key,value]of Object.entries(content.metadata)){if(!value||!['customer','product','process','operator'].includes(key))continue;const box=document.createElement('div');box.append(text('span',t(key)),text('strong',value));$('reportSummary').append(box);}
 const preview=$('reportPreview');preview.replaceChildren();const photoWrap=document.createElement('div');photoWrap.className='preview-photo';const image=document.createElement('img');image.src=content.photoSrc;image.alt=t('original');const overlay=svg('svg',{viewBox:`0 0 ${content.imageWidth} ${content.imageHeight}`});for(const r of content.regions)overlay.append(svg('rect',{x:r.x,y:r.y,width:r.width,height:r.height,class:'region'}));photoWrap.append(image,overlay);const lines=document.createElement('div');lines.className='preview-lines';content.regions.forEach((r,index)=>{const p=projectRegion(r,index),line=document.createElement('p');line.append(text('strong',`${index+1}. ${p.label}`),document.createTextNode(p.type));lines.append(line);});preview.append(photoWrap,lines);
 if(document.activeElement!==$('reportNotes'))$('reportNotes').value=content.notes||'';if(document.activeElement!==$('reportAuthor'))$('reportAuthor').value=content.author||content.metadata.operator||'';$('saveReport').disabled=!state.draft&&!state.reportDirty;$('discardReport').hidden=!state.reportDirty;$('loadReport').disabled=!chosenReport()||state.reportDirty;$('exportPDF').disabled=!!state.draft||state.reportDirty||state.pdfBusy||!chosenReport();$('openPDF').disabled=!state.lastPDF||!samePDFBinding(state.lastPDF.binding)||state.pdfBusy||state.reportDirty;}
function render(){setWorkflow();$('workspace').hidden=!state.photo;if(state.photo){$('imageSize').textContent=`${state.photo.width} × ${state.photo.height} px`;renderGeometry();}$('inspect').disabled=locked()||!state.photo||state.confirmedRevision!==state.revision;$('cancel').hidden=!state.busy;$('progressBox').hidden=!state.busy;$('progress').value=state.progress;$('progressText').textContent=t(state.progress<40?'processing1':state.progress<80?'processing2':'processing3');$('loadSample').disabled=state.busy;$('file').disabled=state.busy;renderResults();renderReport();}
function updateLanguage(){state.viewEpoch++;const previous=language;language=$('lang').value;if(!['ko','vi','en'].includes(language))language='ko';document.documentElement.lang=language;document.body.dataset.mncDisplayLang=language;document.documentElement.dataset.mncDisplayLang=language;
 for(const element of document.querySelectorAll('[data-t]'))element.textContent=t(element.dataset.t);$('lang').setAttribute('aria-label',t('language'));document.querySelector('.workflow').setAttribute('aria-label',t('workflow'));
 for(const [id,key]of [['product','defaultProduct'],['process','defaultProcess']])if(!$(id).value||$(id).value===lex[key][previous])$(id).value=t(key);
 if(!$('message').hidden)$('message').textContent=t($('message').dataset.key);state.lastPDF=null;$('pdfStatus').textContent=t('pdfNote');render();window.dispatchEvent(new CustomEvent('mnc-display-language-change',{detail:{locale:language,language}}));}
async function loadPhoto(src,name,isSample){if(locked()){notice('reviewUnsaved');return;}state.viewEpoch++;const epoch=++photoLoadEpoch;const image=new Image();image.src=src;try{await image.decode();if(!image.naturalWidth||!image.naturalHeight||image.naturalWidth*image.naturalHeight>25000000)throw Error('image_bounds');if(locked()||epoch!==photoLoadEpoch)return;state.photoToken++;state.photo={src,name,width:image.naturalWidth,height:image.naturalHeight,isSample};$('photo').src=src;$('photo').alt=t('original');$('overlay').setAttribute('viewBox',`0 0 ${image.naturalWidth} ${image.naturalHeight}`);state.regions=[];state.selected=null;invalidate();state.reportVisible=state.reports.length>0;$('photoMeta').textContent=`${name} · ${image.naturalWidth} × ${image.naturalHeight} px`;$('sampleSource').textContent=isSample?[t('source'),window.mncDemoSample?.attribution,window.mncDemoSample?.license].filter(Boolean).join(' · '):'';notice('photoLoaded');render();}catch(_){notice('imageError');}}
function openReport(){if(!state.result){notice('confirmRequired');return;}if(state.reportDirty){notice('reviewUnsaved');return;}state.viewEpoch++;state.draft={revision:null,geometryRevision:state.revision,photoToken:state.photoToken,photoSrc:state.photo.src,imageWidth:state.photo.width,imageHeight:state.photo.height,metadata:metadata(),regions:clone(state.result.regions),notes:'',author:$('operator').value.trim()||t('defaultOperator')};state.reportVisible=true;state.reportDirty=false;state.lastPDF=null;$('pdfStatus').textContent=t('pdfNote');render();$('reportPanel').scrollIntoView({block:'start',behavior:matchMedia('(prefers-reduced-motion:reduce)').matches?'auto':'smooth'});}
function editedReport(){state.viewEpoch++;const base=reportContent();if(!base)return;if(!state.draft)state.draft=clone(base);state.draft.notes=$('reportNotes').value;state.draft.author=$('reportAuthor').value;state.reportDirty=true;state.lastPDF=null;render();}
function saveReport(){const content=reportContent();if(!content||!state.draft&&!state.reportDirty)return;state.viewEpoch++;const saved=clone(content);saved.revision=(state.reports.at(-1)?.revision||0)+1;saved.notes=$('reportNotes').value;saved.author=$('reportAuthor').value;saved.metadata.savedAt=new Date().toISOString();state.reports.push(saved);state.selectedReport=saved.revision;state.draft=null;state.reportDirty=false;state.lastPDF=null;notice('reportSaved');render();}
function inspect(){if(state.busy)return;if(state.reportDirty){notice('reviewUnsaved');return;}if(!state.photo||!state.regions.length||state.savedRevision!==state.revision||state.confirmedRevision!==state.revision){notice('confirmRequired');return;}state.viewEpoch++;state.lastPDF=null;state.busy=true;state.progress=15;state.result=null;const token=++state.run,revision=state.revision,photoToken=state.photoToken;notice('processing1');render();const progress=(value,delay)=>timers.push(setTimeout(()=>{if(token!==state.run)return;state.progress=value;render();},delay));progress(55,320);progress(85,760);timers.push(setTimeout(()=>{if(token!==state.run||revision!==state.revision||photoToken!==state.photoToken)return;state.busy=false;state.result={geometryRevision:revision,regions:state.regions.map((r,i)=>({...clone(r),example:exampleFor(i)}))};notice('demoComplete');render();},1250));}
function pdfBinding(){return {epoch:state.viewEpoch,photoToken:state.photoToken,photoLoadEpoch,revision:state.selectedReport,language,dirty:state.reportDirty,draft:!!state.draft};}
function samePDFBinding(binding){const current=pdfBinding();return Object.keys(binding).every(key=>binding[key]===current[key])&&!current.dirty&&!current.draft;}
async function exportPDF(){const saved=chosenReport();if(!saved||state.draft||state.reportDirty||state.pdfBusy){notice('noSavedReport');return;}if(!window.mncDemoPDF){notice('pdfUnavailable');return;}
 const snapshot=clone(saved),binding=pdfBinding(),selectedLanguage=language,key=`${selectedLanguage}:${snapshot.revision}`;state.pdfBusy=true;state.lastPDF=null;$('pdfStatus').textContent=t('pdfBusy');render();
 try{let result=pdfCache.get(key);if(!result){const image=new Image();image.src=snapshot.photoSrc;await image.decode();if(!samePDFBinding(binding)){$('pdfStatus').textContent=t('pdfStale');return;}const regions=snapshot.regions.map((r,i)=>projectRegion(r,i,selectedLanguage));result=await window.mncDemoPDF.export({language:selectedLanguage,revision:snapshot.revision,metadata:{...snapshot.metadata,operator:snapshot.author},photo:image,regions,notes:snapshot.notes,title:lex.reportTitle[selectedLanguage]});if(!(result?.blob instanceof Blob)||result.blob.type!=='application/pdf')throw Error('pdf_invalid');}
  if(!samePDFBinding(binding)){$('pdfStatus').textContent=t('pdfStale');return;}pdfCache.set(key,result);window.mncDemoPDF.download(result);state.lastPDF={result,binding};$('pdfStatus').textContent=t('pdfDone');
 }catch(_){$('pdfStatus').textContent=t('pdfError');}finally{state.pdfBusy=false;render();}}

function mount(){const sample=window.mncDemoSample;if(sample?.logoSrc)$('brandLogo').src=sample.logoSrc;else $('brandLogo').hidden=true;
 if(typeof productOperatorROI==='function')pointer=productOperatorROI({svg:$('overlay'),stage:$('photoStage'),viewer:$('roiViewer'),language:()=>$('lang').value,size:()=>state.photo?[state.photo.width,state.photo.height]:[1,1],ready:()=>!!state.photo,locked,fullframe:false,box:selectedBox,set:(box,fresh)=>fresh?addRegion(box):setSelected(box),remove:()=>{if(!locked()&&current()){state.regions=state.regions.filter(r=>r.id!==state.selected);state.selected=state.regions[0]?.id||null;invalidate();render();signal(true);}},selectAt,selectionKey:()=>current()?.id??null,repaint:render,subscribe:fn=>listeners.push(fn)});
 $('lang').addEventListener('change',updateLanguage);$('loadSample').addEventListener('click',()=>{if(!window.mncDemoSample?.src){notice('sampleUnavailable');return;}loadPhoto(window.mncDemoSample.src,window.mncDemoSample.name||t('sample'),true);});
 $('file').addEventListener('change',()=>{const file=$('file').files[0];if(!file)return;if(!['image/png','image/jpeg'].includes(file.type)){notice('imageError');return;}const reader=new FileReader();reader.onload=()=>loadPhoto(reader.result,file.name,false);reader.onerror=()=>notice('imageError');reader.readAsDataURL(file);});
 $('suggest').addEventListener('click',()=>{const n=Number($('candidateCount').value);if(!state.photo){notice('photoRequired');return;}if(!Number.isInteger(n)||n<1||n>32){notice('countError');return;}window.mncApplyPreparedROI(n);});
 $('applyGeometry').addEventListener('click',()=>{const values=['x','y','w','h'].map(id=>Number($(id).value));if(!values.every(Number.isSafeInteger)||!setSelected([values[0],values[1],values[0]+values[2],values[1]+values[3]])){notice('badGeometry');render();}});
 $('regionName').addEventListener('change',()=>{const r=current();if(!r||locked())return;const value=$('regionName').value.trim();if(value&&value!==label(r)){r.label=value;invalidate();render();}});
 $('remove').addEventListener('click',()=>{if(locked()||!current())return;state.regions=state.regions.filter(r=>r.id!==state.selected);state.selected=state.regions[0]?.id||null;invalidate();render();signal(true);});
 $('save').addEventListener('click',()=>{if(locked()||!state.regions.length)return;state.viewEpoch++;state.lastPDF=null;state.savedRevision=state.revision;state.confirmedRevision=-1;notice('geometrySaved');render();});$('confirm').addEventListener('click',()=>{if(locked()||state.savedRevision!==state.revision||!state.regions.length)return;state.viewEpoch++;state.lastPDF=null;state.confirmedRevision=state.revision;notice('geometryConfirmed');render();});$('inspect').addEventListener('click',inspect);
 $('cancel').addEventListener('click',()=>{if(!state.busy)return;state.viewEpoch++;state.lastPDF=null;state.run++;for(const timer of timers)clearTimeout(timer);timers=[];state.busy=false;state.result=null;notice('cancelled');render();});$('openReport').addEventListener('click',openReport);$('reportNotes').addEventListener('input',editedReport);$('reportAuthor').addEventListener('input',editedReport);$('saveReport').addEventListener('click',saveReport);
 $('reportVersions').addEventListener('change',()=>{if(state.reportDirty){notice('reviewUnsaved');render();return;}if($('reportVersions').value==='draft')return;state.viewEpoch++;state.selectedReport=Number($('reportVersions').value);state.draft=null;state.lastPDF=null;render();});$('loadReport').addEventListener('click',()=>{if(state.reportDirty){notice('reviewUnsaved');return;}state.viewEpoch++;state.draft=null;state.lastPDF=null;render();});$('discardReport').addEventListener('click',()=>{state.viewEpoch++;state.draft=null;state.reportDirty=false;if(!chosenReport())state.reportVisible=false;render();});
 $('exportPDF').addEventListener('click',exportPDF);$('openPDF').addEventListener('click',()=>{if(state.lastPDF&&samePDFBinding(state.lastPDF.binding))window.mncDemoPDF?.open(state.lastPDF.result);else notice('pdfStale');});
 window.addEventListener('pagehide',()=>{state.run++;for(const timer of timers)clearTimeout(timer);for(const url of objectURLs)URL.revokeObjectURL(url);});updateLanguage();
}
if(document.readyState==='loading')document.addEventListener('DOMContentLoaded',mount,{once:true});else mount();
})();
