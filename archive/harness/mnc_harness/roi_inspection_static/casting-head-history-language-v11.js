// Display only. Preserve assessment ID, model record, ROI and execution routes.
const chHistoryLanguageBaseRender=chRender;
chRender=function(){
 chHistoryLanguageBaseRender();
 const id=state?.inspection.id;if(!id)return;
 $('chHistory').querySelectorAll('a').forEach(a=>{
  const url=new URL(a.href,location.origin);
  if(url.origin!==location.origin||url.pathname!==`/api/inspections/${id}/report`||!url.searchParams.has('assessment_id'))return;
  url.searchParams.set('lang',lang);a.href=url.pathname+url.search+url.hash;
 });
};
chRender();
