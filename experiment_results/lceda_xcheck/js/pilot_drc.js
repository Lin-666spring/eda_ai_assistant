const pcbUuid = 'a3ee86bb4cd342c3965b21d8a90bbdda';
await eda.dmt_EditorControl.openDocument(pcbUuid);
await new Promise(r => setTimeout(r, 10000));
let vs = null, cfg = null, err = null;
try {
  vs = await eda.pcb_Drc.check(true, false, true);
} catch (e) { err = String((e && e.message) || e); }
try { cfg = await eda.pcb_Drc.getCurrentRuleConfiguration(); } catch (e) {}
const items = Array.isArray(vs) ? vs : [vs];
return {
  err, n: items.length,
  sample: items.slice(0, 25).map(d => typeof d === 'string' ? d.slice(0, 180) : JSON.stringify(d).slice(0, 240)),
  cfg: cfg ? JSON.parse(JSON.stringify(cfg)) : null
};
