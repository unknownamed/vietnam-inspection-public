/* V2 standalone DEMO-only client PDF; frozen v1 remains unchanged. No backend/model requests, CDN, storage or printing. */
(() => {
  'use strict';
  if (window.mncDemoPDF) return;
  const WIDTH=1240, HEIGHT=1754, MARGIN=70, TOP=150, BOTTOM=1648, MAX_PAGES=128, MAX_REGIONS=32, MAX_JPEG_BYTES=96*1024*1024;
  const FONT='"Segoe UI", "Malgun Gothic", "Noto Sans", Arial, sans-serif';
  const words={
    ko:{title:'품질검사 시연 보고서',demo:'DEMO · 준비된 시연 예시',notice:'실제 모델을 새로 검사한 결과가 아닌 시연용 보고서입니다. 선택한 저장 차수의 사진·부위·문안을 사용합니다.',
      customer:'거래처',product:'품목',process:'공정',operator:'검수자',photoName:'사진',savedAt:'저장 시각',photo:'사진과 검사 부위',regions:'부위별 내용',
      type:'유형',cause:'원인',actions:'조치',notes:'검수자 작성',revision:'저장 차수',footer:'DEMO · 준비된 예시 · 실제 모델 신규 검사 아님',page:'페이지'},
    vi:{title:'Báo cáo minh họa kiểm tra chất lượng',demo:'DEMO · Ví dụ đã chuẩn bị',notice:'Đây là báo cáo minh họa, không phải kết quả kiểm tra mô hình mới. Ảnh, vùng và nội dung thuộc phiên bản đã lưu được chọn.',
      customer:'Khách hàng',product:'Sản phẩm',process:'Công đoạn',operator:'Người kiểm tra',photoName:'Ảnh',savedAt:'Thời điểm lưu',photo:'Ảnh và vùng kiểm tra',regions:'Nội dung theo vùng',
      type:'Loại lỗi',cause:'Nguyên nhân',actions:'Biện pháp',notes:'Nội dung người kiểm tra',revision:'Phiên bản đã lưu',footer:'DEMO · Ví dụ đã chuẩn bị · Không kiểm tra mô hình mới',page:'Trang'},
    en:{title:'Quality inspection demonstration report',demo:'DEMO · Prepared example',notice:'This is a demonstration report, not a new machine inspection result. Its photo, regions and text belong to the selected saved revision.',
      customer:'Customer',product:'Product',process:'Process',operator:'Inspector',photoName:'Photo',savedAt:'Saved at',photo:'Photo and inspection regions',regions:'Region details',
      type:'Type',cause:'Cause',actions:'Action',notes:'Operator-written notes',revision:'Saved revision',footer:'DEMO · Prepared example · No new machine inspection',page:'Page'}
  };
  const fail=code=>{throw new Error('MNC_DEMO_PDF_'+code);};
  const require=(value,code)=>{if(value!==true)fail(code);};
  const string=(value,limit=6000)=>{if(value===null||value===undefined)return '';require(typeof value==='string'&&value.length<=limit,'BOUNDED_TEXT');return value;};
  const font=(size,weight=400)=>`${weight} ${size}px ${FONT}`;

  function wrap(ctx,value,width) {
    const result=[];
    const segmenter=typeof Intl.Segmenter==='function'?new Intl.Segmenter(undefined,{granularity:'grapheme'}):null;
    for(const paragraph of value.replace(/\r\n?/g,'\n').split('\n')) {
      const graphemes=segmenter?Array.from(segmenter.segment(paragraph),s=>s.segment):Array.from(paragraph);
      let line='';
      for(const part of graphemes) {
        if(line&&ctx.measureText(line+part).width>width) {
          const gap=line.lastIndexOf(' ');
          if(gap>0){result.push(line.slice(0,gap).trimEnd());line=line.slice(gap+1)+part;}
          else{result.push(line);line=part;}
        } else line+=part;
      }
      result.push(line);
    }
    return result;
  }

  function snapshotPhoto(photo) {
    const canvas=typeof HTMLCanvasElement!=='undefined'&&photo instanceof HTMLCanvasElement;
    const image=typeof HTMLImageElement!=='undefined'&&photo instanceof HTMLImageElement;
    require(canvas||image,'PHOTO_ELEMENT_REQUIRED');
    // Caller decodes first. Pixels are copied synchronously before any await.
    require(!image||photo.complete===true,'PHOTO_NOT_READY');
    const width=canvas?photo.width:photo.naturalWidth, height=canvas?photo.height:photo.naturalHeight;
    require(Number.isSafeInteger(width)&&Number.isSafeInteger(height)&&width>0&&height>0&&width<=16384&&height<=16384&&width*height<=32*1024*1024,'PHOTO_DIMENSIONS');
    const snapshot=document.createElement('canvas');snapshot.width=width;snapshot.height=height;
    const context=snapshot.getContext('2d',{alpha:false});require(!!context,'PHOTO_SNAPSHOT_CONTEXT');
    try{context.drawImage(photo,0,0,width,height);}catch(error){snapshot.width=0;snapshot.height=0;throw error;}
    return {element:snapshot,width,height};
  }

  function validated(input,image) {
    require(input&&typeof input==='object'&&['ko','vi','en'].includes(input.language),'LANGUAGE');
    require(Number.isSafeInteger(input.revision)&&input.revision>=1&&input.revision<=1000000,'SAVED_REVISION');
    require(Array.isArray(input.regions)&&input.regions.length>=1&&input.regions.length<=MAX_REGIONS,'REGIONS');
    const metadata={};
    for(const key of ['customer','product','process','operator','photoName','savedAt'])metadata[key]=string(input.metadata?.[key],500);
    const regions=input.regions.map((row,index)=>{
      require(row&&typeof row==='object','REGION');
      for(const key of ['x','y','width','height'])require(Number.isSafeInteger(row[key]),'NATIVE_PIXEL_COORDINATE');
      require(row.x>=0&&row.y>=0&&row.width>0&&row.height>0&&row.x+row.width<=image.width&&row.y+row.height<=image.height,'REGION_BOUNDS');
      let actions=row.actions;
      if(Array.isArray(actions)){require(actions.length<=30,'ACTION_COUNT');actions=actions.map(x=>string(x));}
      else actions=string(actions);
      return {number:index+1,label:string(row.label,300),x:row.x,y:row.y,width:row.width,height:row.height,
        type:string(row.type),cause:string(row.cause),actions,notes:string(row.notes)};
    });
    return {language:input.language,revision:input.revision,metadata,regions,notes:string(input.notes),title:string(input.title,300)};
  }

  class Pages {
    constructor(data){this.data=data;this.w=words[data.language];this.pages=[];this.jpegBytes=0;this.canvas=null;this.ctx=null;this.y=TOP;}
    async finishPage(){
      if(!this.canvas)return;
      const ctx=this.ctx;
      ctx.strokeStyle='#e5e2dd';ctx.lineWidth=1;ctx.beginPath();ctx.moveTo(MARGIN,BOTTOM+22);ctx.lineTo(WIDTH-MARGIN,BOTTOM+22);ctx.stroke();
      ctx.font=font(16);ctx.fillStyle='#77736d';ctx.textAlign='left';
      ctx.fillText(this.w.footer,MARGIN,BOTTOM+48,WIDTH-2*MARGIN-220);
      ctx.textAlign='right';ctx.fillText('R'+this.data.revision+' · '+this.w.page+' '+(this.pages.length+1),WIDTH-MARGIN,BOTTOM+48);ctx.textAlign='left';
      const blob=await new Promise((resolve,reject)=>{
        try{this.canvas.toBlob(value=>value?resolve(value):reject(new Error('MNC_DEMO_PDF_JPEG_ENCODING')),'image/jpeg',.92);}catch(error){reject(error);}
      });
      require(blob.type==='image/jpeg','JPEG_MIME');
      const bytes=new Uint8Array(await blob.arrayBuffer());
      require(this.jpegBytes+bytes.length<=MAX_JPEG_BYTES,'JPEG_TOTAL_BUDGET');
      this.jpegBytes+=bytes.length;this.pages.push({bytes,width:WIDTH,height:HEIGHT});
      this.canvas.width=0;this.canvas.height=0;this.canvas=null;this.ctx=null;
    }
    async next(){
      await this.finishPage();require(this.pages.length<MAX_PAGES,'PAGE_LIMIT');
      this.canvas=document.createElement('canvas');this.canvas.width=WIDTH;this.canvas.height=HEIGHT;
      this.ctx=this.canvas.getContext('2d',{alpha:false});require(!!this.ctx,'CANVAS_CONTEXT');
      const ctx=this.ctx;ctx.fillStyle='#fff';ctx.fillRect(0,0,WIDTH,HEIGHT);ctx.textBaseline='alphabetic';
      ctx.fillStyle='#e35929';ctx.fillRect(MARGIN,44,5,56);ctx.fillStyle='#242321';ctx.font=font(24,700);ctx.fillText('M&C',MARGIN+20,67);
      ctx.font=font(16,600);ctx.fillStyle='#a2431e';ctx.fillText(this.w.demo,MARGIN+20,94);
      ctx.textAlign='right';ctx.font=font(18,600);ctx.fillStyle='#57524d';ctx.fillText(this.w.revision+' · R'+this.data.revision,WIDTH-MARGIN,67);ctx.textAlign='left';
      ctx.strokeStyle='#e5e2dd';ctx.beginPath();ctx.moveTo(MARGIN,119);ctx.lineTo(WIDTH-MARGIN,119);ctx.stroke();this.y=TOP;
    }
    async ensure(height){if(this.y+height>BOTTOM)await this.next();}
    async paragraph(text,{size=22,weight=400,color='#3d3935',indent=0,gap=12}={}){
      if(!text)return;
      this.ctx.font=font(size,weight);
      const lines=wrap(this.ctx,text,WIDTH-2*MARGIN-indent),lineHeight=Math.ceil(size*1.55);
      for(const line of lines){await this.ensure(lineHeight);this.ctx.font=font(size,weight);this.ctx.fillStyle=color;this.ctx.fillText(line,MARGIN+indent,this.y+size);this.y+=lineHeight;}
      this.y+=gap;
    }
    async heading(text){await this.ensure(85);this.y+=14;await this.paragraph(text,{size:27,weight:650,color:'#242321',gap:14});}
    async labelled(label,value){if(value)await this.paragraph(label+' · '+value,{size:21,gap:8});}
  }

  const encoder=new TextEncoder();
  const ascii=value=>encoder.encode(value);
  function binaryPDF(pages){
    require(Array.isArray(pages)&&pages.length>=1&&pages.length<=MAX_PAGES,'PDF_PAGES');
    const chunks=[],offsets=[0];let length=0,jpegTotal=0;
    const push=bytes=>{chunks.push(bytes);length+=bytes.length;};
    const text=value=>push(ascii(value));
    const object=(id,parts)=>{offsets[id]=length;text(id+' 0 obj\n');for(const part of parts)typeof part==='string'?text(part):push(part);text('\nendobj\n');};
    push(new Uint8Array([37,80,68,70,45,49,46,52,10,37,226,227,207,211,10]));
    object(1,['<< /Type /Catalog /Pages 2 0 R >>']);
    object(2,['<< /Type /Pages /Count '+pages.length+' /Kids ['+pages.map((_,i)=>(3+i*3)+' 0 R').join(' ')+'] >>']);
    for(let i=0;i<pages.length;i++){
      const {bytes,width,height}=pages[i];
      require(bytes instanceof Uint8Array&&bytes.length>=4&&bytes.length<=24*1024*1024&&bytes[0]===255&&bytes[1]===216&&bytes[bytes.length-2]===255&&bytes[bytes.length-1]===217,'JPEG_BYTES');
      jpegTotal+=bytes.length;require(jpegTotal<=MAX_JPEG_BYTES,'JPEG_TOTAL_BUDGET');
      require(Number.isSafeInteger(width)&&Number.isSafeInteger(height)&&width>=1&&height>=1&&width<=4096&&height<=4096,'JPEG_DIMENSIONS');
      const page=3+i*3,content=page+1,image=page+2;
      object(page,['<< /Type /Page /Parent 2 0 R /MediaBox [0 0 595.2756 841.8898] /Resources << /XObject << /Im0 '+image+' 0 R >> >> /Contents '+content+' 0 R >>']);
      const drawing='q\n595.2756 0 0 841.8898 0 0 cm\n/Im0 Do\nQ\n';
      object(content,['<< /Length '+ascii(drawing).length+' >>\nstream\n',ascii(drawing),'endstream']);
      object(image,['<< /Type /XObject /Subtype /Image /Width '+width+' /Height '+height+' /ColorSpace /DeviceRGB /BitsPerComponent 8 /Filter /DCTDecode /Length '+bytes.length+' >>\nstream\n',bytes,'\nendstream']);
    }
    const count=3+pages.length*3,xref=length;
    text('xref\n0 '+count+'\n0000000000 65535 f \n');
    for(let id=1;id<count;id++){require(Number.isSafeInteger(offsets[id]),'OBJECT_OFFSET');text(String(offsets[id]).padStart(10,'0')+' 00000 n \n');}
    text('trailer\n<< /Size '+count+' /Root 1 0 R >>\nstartxref\n'+xref+'\n%%EOF\n');
    require(length<=128*1024*1024,'PDF_SIZE_LIMIT');
    const all=new Uint8Array(length);let cursor=0;for(const part of chunks){all.set(part,cursor);cursor+=part.length;}
    return all;
  }

  async function exportPDF(input){
    require(input&&typeof input==='object','INPUT');
    const image=snapshotPhoto(input.photo);let pages=null;
    try{
      const data=validated(input,image),w=words[data.language];
      pages=new Pages(data);
      if(document.fonts?.ready)await document.fonts.ready;
      await pages.next();await pages.paragraph(w.title,{size:34,weight:650,color:'#242321',gap:16});
      if(data.title)await pages.paragraph(data.title,{size:25,weight:600});
      await pages.paragraph(w.notice,{size:19,color:'#99502d',gap:18});
      for(const [key,value]of Object.entries(data.metadata))await pages.labelled(w[key],value);
      await pages.heading(w.photo);
      const scale=Math.min((WIDTH-2*MARGIN)/image.width,510/image.height),pw=image.width*scale,ph=image.height*scale;
      await pages.ensure(ph+35);const px=(WIDTH-pw)/2,py=pages.y;
      const ctx=pages.ctx;ctx.drawImage(image.element,px,py,pw,ph);ctx.strokeStyle='#e35929';ctx.lineWidth=3;
      for(const region of data.regions){
        const x=px+region.x*scale,y=py+region.y*scale;
        ctx.strokeRect(x,y,region.width*scale,region.height*scale);
        const label=String(region.number);ctx.font=font(19,650);const lw=ctx.measureText(label).width+14;
        const lx=Math.min(x,px+pw-lw),ly=Math.min(Math.max(y,py),py+ph-29);
        ctx.fillStyle='#e35929';ctx.fillRect(lx,ly,lw,29);ctx.fillStyle='#fff';ctx.fillText(label,lx+7,ly+21);
      }
      pages.y+=ph+24;
      await pages.heading(w.regions);
      for(const region of data.regions){
        await pages.ensure(100);await pages.paragraph(region.number+'. '+(region.label||'ROI '+region.number),{size:25,weight:650,color:'#a84721',gap:8});
        await pages.paragraph(`X ${region.x} · Y ${region.y} · W ${region.width} · H ${region.height} px`,{size:18,color:'#79716a',gap:12});
        await pages.labelled(w.type,region.type);await pages.labelled(w.cause,region.cause);
        if(Array.isArray(region.actions)){for(const action of region.actions)if(action)await pages.labelled(w.actions,action);}
        else await pages.labelled(w.actions,region.actions);
        await pages.labelled(w.notes,region.notes);pages.y+=12;
      }
      if(data.notes){await pages.heading(w.notes);await pages.paragraph(data.notes);}
      await pages.finishPage();
      const bytes=binaryPDF(pages.pages);
      return {blob:new Blob([bytes],{type:'application/pdf'}),fileName:'MNC-demo-R'+data.revision+'-'+data.language+'.pdf',pageCount:pages.pages.length};
    } finally {
      if(pages?.canvas){pages.canvas.width=0;pages.canvas.height=0;}
      image.element.width=0;image.element.height=0;
    }
  }

  function result(value){require(value?.blob instanceof Blob&&value.blob.type==='application/pdf'&&typeof value.fileName==='string','EXPORTED_RESULT');return value;}
  function download(value){
    const item=result(value),url=URL.createObjectURL(item.blob),link=document.createElement('a');
    link.href=url;link.download=item.fileName;link.hidden=true;document.body.append(link);link.click();link.remove();
    setTimeout(()=>URL.revokeObjectURL(url),60000);
  }
  function open(value){
    const item=result(value),url=URL.createObjectURL(item.blob),viewer=window.open(url,'_blank','noopener');
    // noopener may return null even when a tab opens. Caller should keep a direct
    // Blob-URL link as an alternative rather than claiming successful viewer opening.
    return {url,viewer,revoke:()=>URL.revokeObjectURL(url)};
  }
  window.mncDemoPDF=Object.freeze({version:2,export:exportPDF,download,open,
    // Pure binary structure fixture hook; does not render or create actual demo evidence.
    _buildBinaryForTest:binaryPDF,_validateForTest:validated,_snapshotForTest:snapshotPhoto});
})();
