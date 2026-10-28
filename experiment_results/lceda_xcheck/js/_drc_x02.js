
const pcbUuid = '19504c9277084d459f2acd6ab5b234cf';
await eda.dmt_EditorControl.openDocument(pcbUuid);
await new Promise(r => setTimeout(r, 10000));
let vs = null, err = null;
try { vs = await eda.pcb_Drc.check(true, false, true); } catch (e) { err = String((e && e.message) || e); }
const items = Array.isArray(vs) ? vs : (vs == null ? [] : [vs]);
return { err, n: items.length, items: items.map(d => typeof d === 'string' ? d : JSON.stringify(d)) };
