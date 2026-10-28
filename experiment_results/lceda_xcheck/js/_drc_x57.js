
const pcbUuid = '6a724f64c1f94548863c87f1eda319f4';
await eda.dmt_EditorControl.openDocument(pcbUuid);
await new Promise(r => setTimeout(r, 10000));
let vs = null, err = null;
try { vs = await eda.pcb_Drc.check(true, false, true); } catch (e) { err = String((e && e.message) || e); }
const items = Array.isArray(vs) ? vs : (vs == null ? [] : [vs]);
return { err, n: items.length, items: items.map(d => typeof d === 'string' ? d.slice(0, 400) : JSON.stringify(d).slice(0, 400)) };
