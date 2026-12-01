/* Fixed registered profile navigation only. No transport, upload or inspection. */
(()=>{'use strict';
const $=id=>document.getElementById(id),key='mnc-inspection:product-start:choice:v1';
const teamKey='mnc-inspection:team-registration:product-choice:v1';
const choices={
 'surface-profile':{url:'http://127.0.0.1:8901/',ko:'표면 검사 품목',vi:'Chi tiết kiểm tra bề mặt'},
 'thread-profile':{url:'http://127.0.0.1:8801/',ko:'나사산 검사 품목',vi:'Chi tiết kiểm tra ren'},
 'team-amf':{url:'http://127.0.0.1:8908/photo-registration',ko:'알루미늄 중간 프레임',vi:'Khung giữa nhôm',team:'AMF'},
 'team-anmf':{url:'http://127.0.0.1:8908/photo-registration',ko:'알루미늄 신형 중간 프레임',vi:'Khung giữa nhôm kiểu mới',team:'ANMF'}
};
const words={ko:{brand:'품질검사',languageLabel:'언어',title:'검사 품목 선택',intro:'검사할 품목을 선택하고 사진 등록을 계속하세요.',currentLabel:'검사 품목',productLabel:'검사 품목',change:'품목 변경',continue:'선택 품목 계속',choose:'품목 선택',required:'검사할 품목을 선택하세요.',thread:'의심 부위를 지정·확정한 뒤 해당 부위를 검토합니다.'},vi:{brand:'Kiểm tra chất lượng',languageLabel:'Ngôn ngữ',title:'Chọn sản phẩm kiểm tra',intro:'Chọn sản phẩm cần kiểm tra rồi tiếp tục đăng ký ảnh.',currentLabel:'Sản phẩm kiểm tra',productLabel:'Sản phẩm kiểm tra',change:'Đổi sản phẩm',continue:'Tiếp tục với sản phẩm đã chọn',choose:'Chọn sản phẩm',required:'Chọn sản phẩm cần kiểm tra.',thread:'Chỉ định và xác nhận vùng nghi ngờ trước khi kiểm tra vùng đó.'}};
let storage=null,expanded=true;
try{storage=window.localStorage;}catch(_){}
const valid=value=>Object.hasOwn(choices,value)&&[...$('product').options].some(option=>option.value===value);
const lang=()=>$('lang').value==='vi'?'vi':'ko';
function draw(){
 const w=words[lang()],value=$('product').value,selected=valid(value);
 for(const id of ['brand','languageLabel','title','intro','currentLabel','productLabel','change','continue'])$(id).textContent=w[id];
 document.documentElement.lang=lang();$('product').options[0].textContent=w.choose;
 for(const option of $('product').options)if(valid(option.value))option.textContent=choices[option.value][lang()];
 $('current').hidden=!selected;$('picker').hidden=selected&&!expanded;
 $('selectedName').textContent=selected?choices[value][lang()]:'';
 $('profileNote').textContent=selected&&value==='thread-profile'?w.thread:'';
 $('continue').setAttribute('aria-disabled',String(!selected));
 if(selected)$('continue').href=choices[value].url;else $('continue').removeAttribute('href');
 $('notice').textContent='';
}
try{const remembered=storage?.getItem(key);if(valid(remembered))$('product').value=remembered;}catch(_){}
expanded=!valid($('product').value);
$('product').addEventListener('change',()=>{const value=$('product').value;try{if(valid(value))storage?.setItem(key,value);else storage?.removeItem(key);}catch(_){}expanded=!valid(value);draw();});
$('change').addEventListener('click',()=>{expanded=true;draw();$('product').focus();});
$('lang').addEventListener('change',draw);
$('continue').addEventListener('click',event=>{
 const value=$('product').value;if(!valid(value)){event.preventDefault();$('notice').textContent=words[lang()].required;return;}
 // Only an explicit navigation commits the Team hint; its existing registration
 // controller still validates the enum. No event/upload/confirmation is triggered.
 try{storage?.setItem(key,value);if(choices[value].team)storage?.setItem(teamKey,choices[value].team);}catch(_){}
 $('continue').href=choices[value].url;
});
draw();
})();
