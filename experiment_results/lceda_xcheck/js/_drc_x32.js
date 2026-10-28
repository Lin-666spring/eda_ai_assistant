
const pcbUuid = '940f529b0194473baec715d3e63025aa';
await eda.dmt_EditorControl.openDocument(pcbUuid);
await new Promise(r => setTimeout(r, 10000));
let vs = null, err = null;
try { vs = await eda.pcb_Drc.check(true, false, true); } catch (e) { err = String((e && e.message) || e); }
const items = Array.isArray(vs) ? vs : (vs == null ? [] : [vs]);
return { err, n: items.length, items: items.map(d => typeof d === 'string' ? d.slice(0, 400) : JSON.stringify(d).slice(0, 400)) };
