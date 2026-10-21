/* Injected only inside the existing named-ROI editor closure in the inactive UI successor.
 * No HTTP, persistence, model calls, confirmation or report mutation except original invalidation.
 */
window.mncGetSelectedROIGeometry = function () {
  const r = current();
  if (!r) return null;
  const [imageWidth, imageHeight] = size();
  const reason = !state ? 'notReady' : busy ? 'busy' : historical ? 'historical' :
    (reuseUnknown || baselineUnknown) ? 'unknown' : reportDirty ? 'reportDirty' : '';
  return {x:r.x, y:r.y, width:r.width, height:r.height, imageWidth, imageHeight,
    locked:!!reason, reason};
};
window.mncFineAdjustROI = function (request) {
  const s = window.mncGetSelectedROIGeometry();
  if (!request || !s || s.locked || !Number.isSafeInteger(request.delta)) return false;
  const old = [s.x, s.y, s.x+s.width, s.y+s.height], next = old.slice();
  const bounds = [s.imageWidth, s.imageHeight];
  if (!productOperatorValid(old, bounds)) return false;
  const clamp = (n, low, high) => Math.min(high, Math.max(low, n));
  if (request.kind === 'move') {
    if (![1,10].includes(request.delta) || !['left','right','up','down'].includes(request.direction)) return false;
    const dx = request.direction === 'left' ? -request.delta : request.direction === 'right' ? request.delta : 0;
    const dy = request.direction === 'up' ? -request.delta : request.direction === 'down' ? request.delta : 0;
    next[0] = clamp(s.x+dx,0,s.imageWidth-s.width); next[1] = clamp(s.y+dy,0,s.imageHeight-s.height);
    next[2] = next[0]+s.width; next[3] = next[1]+s.height;
  } else if (request.kind === 'field') {
    if (![-1,1].includes(request.delta)) return false;
    if (request.field === 'x') { next[0]=clamp(s.x+request.delta,0,s.imageWidth-s.width);next[2]=next[0]+s.width; }
    else if (request.field === 'y') { next[1]=clamp(s.y+request.delta,0,s.imageHeight-s.height);next[3]=next[1]+s.height; }
    else if (request.field === 'width') next[2]=clamp(old[2]+request.delta,old[0]+1,s.imageWidth);
    else if (request.field === 'height') next[3]=clamp(old[3]+request.delta,old[1]+1,s.imageHeight);
    else return false;
  } else if (request.kind === 'edge') {
    if (![-1,1].includes(request.delta)) return false;
    if (request.edge === 'left') next[0]=clamp(old[0]+request.delta,0,old[2]-1);
    else if (request.edge === 'right') next[2]=clamp(old[2]+request.delta,old[0]+1,s.imageWidth);
    else if (request.edge === 'top') next[1]=clamp(old[1]+request.delta,0,old[3]-1);
    else if (request.edge === 'bottom') next[3]=clamp(old[3]+request.delta,old[1]+1,s.imageHeight);
    else return false;
  } else return false;
  if (!productOperatorValid(next,bounds) || next.every((v,i)=>v===old[i])) return false;
  const r = current();
  Object.assign(r,{x:next[0],y:next[1],width:next[2]-next[0],height:next[3]-next[1]});
  reuseSource=null; invalidate(); render();
  return true;
};
listeners.push(() => window.dispatchEvent(new Event('mnc-roi-selection-change')));
