/* Presentation only: no HTTP, storage, original action clicks or editor state writes. */
(()=>{'use strict';
  function mount(){
    if(document.body.classList.contains('mc-operator'))return;
    const main=document.querySelector('main');if(!main)return;
    document.body.classList.add('mc-operator');
    const roi=!!main.dataset.photo,native=main.matches('.roi-workspace')||!!main.querySelector('.canvas'),registration=location.pathname==='/photo-registration';
    document.body.classList.add(roi?'mc-page-roi':native?'mc-page-native':registration?'mc-page-registration':'mc-page-start');
    const language=document.getElementById('lang')||document.getElementById('language');
    const words={ko:{steps:['품목 선택','사진 등록','부위 · 검사','결과 · 보고서'],area:'검사 부위',foot:'M&C ELECTRONICS  /  QUALITY INSPECTION',eyebrow:'INSPECTION WORKSPACE'},vi:{steps:['Sản phẩm','Đăng ký ảnh','Vùng · Kiểm tra','Kết quả · Báo cáo'],area:'Vùng kiểm tra',foot:'M&C ELECTRONICS  /  QUALITY INSPECTION',eyebrow:'INSPECTION WORKSPACE'}};
    const stepper=document.createElement('ol');stepper.className='mc-stepper';stepper.setAttribute('aria-label','Inspection workflow');
    const active=roi||native?2:registration?1:0;
    const names=[];for(let i=0;i<4;i++){const item=document.createElement('li'),number=document.createElement('span'),name=document.createElement('span');number.className='mc-step-number';number.textContent=String(i+1);item.append(number,name);if(i===active)item.setAttribute('aria-current','step');stepper.append(item);names.push(name);}
    const header=main.querySelector(':scope > header');if(main.matches('.roi-workspace'))main.before(stepper);else if(header)header.after(stepper);else main.prepend(stepper);
    const brand=document.querySelector('body>header .brand');
    if(brand&&!brand.querySelector('img')&&document.body.dataset.mncLogo){const logo=document.createElement('img');logo.className='mc-brand-logo';logo.src=document.body.dataset.mncLogo;logo.alt='M&C Electronics';logo.width=112;logo.height=48;brand.prepend(logo);}
    const eyebrow=document.createElement('p');eyebrow.className='mc-eyebrow';
    if(!roi&&!native){const title=main.querySelector('h1');if(title)title.before(eyebrow);}
    let sideHeading=null;const aside=main.querySelector('.layout>aside');if(aside){sideHeading=document.createElement('h2');sideHeading.className='mc-side-heading';aside.prepend(sideHeading);}
    const footer=document.createElement('footer');footer.className='mc-footer';if(main.matches('.roi-workspace'))main.after(footer);else main.append(footer);
    let candidate=null,candidateHint=null,candidateState='';
    const candidateWords={ko:{title:'검사 부위 제안',badge:'시연 예시',description:'모델 검출이 아닌 작은 국소 위치의 시연 후보입니다. 개수를 선택해 초안에 적용하고, 사진에서 위치·크기를 조정한 뒤 직접 저장·확정하세요. 후보는 불량 판정이 아닙니다.',count:'시연 후보 수',apply:'후보 초안 적용',applied:'편집 초안에 적용했습니다. 사진에서 위치를 확인한 후 저장하고 확정하세요.',invalid:'후보 수는 1~32 사이의 정수로 입력하세요.',blocked:'현재 작업 상태에서는 적용할 수 없습니다. 진행 중인 작업이나 저장하지 않은 보고서를 먼저 확인하세요.'},vi:{title:'Gợi ý vùng kiểm tra',badge:'Ví dụ minh họa',description:'Đây là các vị trí cục bộ nhỏ dùng để minh họa, không phải phát hiện của mô hình. Chọn số lượng, áp dụng vào bản nháp, điều chỉnh vị trí và kích thước trên ảnh rồi tự lưu và xác nhận. Vùng gợi ý không phải kết luận lỗi.',count:'Số vùng minh họa',apply:'Áp dụng vùng gợi ý vào bản nháp',applied:'Đã áp dụng vào bản nháp. Kiểm tra vị trí trên ảnh rồi lưu và xác nhận.',invalid:'Nhập số nguyên từ 1 đến 32.',blocked:'Chưa thể áp dụng trong trạng thái hiện tại. Kiểm tra tác vụ đang chạy hoặc báo cáo chưa lưu.'},en:{title:'Suggested inspection regions',badge:'Demo example',description:'Small local positions for demonstration, not model detections. Choose a count, apply to the draft, adjust positions and sizes on the photo, then explicitly save and confirm. Candidates are not defect decisions.',count:'Demo candidate count',apply:'Apply candidate draft',applied:'Applied to the editing draft. Check positions on the photo, then save and confirm.',invalid:'Enter an integer from 1 to 32.',blocked:'Cannot apply in the current state. Check active work or an unsaved report first.'}};
    let candidateTitle,candidateBadge,candidateDescription,candidateButton,candidateCount,candidateCountText;
    if(roi&&typeof window.mncApplyPreparedROI==='function'){
      candidate=document.createElement('section');candidate.className='mc-candidate';candidateTitle=document.createElement('h2');candidateBadge=document.createElement('span');candidateBadge.className='mc-candidate-badge';candidateDescription=document.createElement('p');candidateButton=document.createElement('button');candidateButton.type='button';candidateHint=document.createElement('p');candidateHint.className='mc-candidate-hint';candidateHint.setAttribute('role','status');
      const countLabel=document.createElement('label');countLabel.className='mc-candidate-count';candidateCountText=document.createElement('span');candidateCount=document.createElement('input');candidateCount.id='mncCandidateCount';candidateCount.type='number';candidateCount.min='1';candidateCount.max='32';candidateCount.step='1';candidateCount.value='3';countLabel.append(candidateCountText,candidateCount);
      candidate.append(candidateBadge,candidateTitle,candidateDescription,countLabel,candidateButton,candidateHint);
      candidateButton.addEventListener('click',()=>{const count=Number(candidateCount.value);if(!Number.isInteger(count)||count<1||count>32){candidateState='invalid';render();candidateCount.focus();return;}candidateState=window.mncApplyPreparedROI(count)===true?'applied':'blocked';render();});
      const workspace=main.querySelector('.layout');if(workspace)workspace.before(candidate);else stepper.after(candidate);
    }
    const render=()=>{const lang=language?.value==='vi'?'vi':'ko',text=words[lang];names.forEach((name,i)=>{name.textContent=text.steps[i];});if(sideHeading)sideHeading.textContent=text.area;eyebrow.textContent=text.eyebrow;footer.textContent=text.foot;if(candidate){const displayLang=document.body.dataset.mncDisplayLang==='en'?'en':lang,c=candidateWords[displayLang];candidateCountText.textContent=c.count;candidateCount.setAttribute('aria-label',c.count);candidateTitle.textContent=c.title;candidateBadge.textContent=c.badge;candidateDescription.textContent=c.description;candidateButton.textContent=c.apply;candidateHint.textContent=candidateState?c[candidateState]:'';}};
    language?.addEventListener('change',render);window.addEventListener('mnc-display-language-change',render);render();
    /* Reflect report visibility only. No polling, observing mutable text or writing app attributes. */
    const report=document.getElementById('reportPanel');if(report){const update=()=>{const index=report.hidden?2:3;[...stepper.children].forEach((item,i)=>{if(i===index)item.setAttribute('aria-current','step');else item.removeAttribute('aria-current');});};const observer=new MutationObserver(update);observer.observe(report,{attributes:true,attributeFilter:['hidden']});window.addEventListener('pagehide',()=>observer.disconnect(),{once:true});update();}
  }
  if(document.readyState==='loading')document.addEventListener('DOMContentLoaded',mount,{once:true});else mount();
})();
