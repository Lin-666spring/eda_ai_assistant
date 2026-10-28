const ready = await eda.dmt_Project.getReadyState().catch(e => 'ERR:' + e.message);
let info = null;
try { info = await eda.dmt_Project.getCurrentProjectInfo(); } catch (e) { info = 'ERR:' + e.message; }
return { ready, info: info ? JSON.parse(JSON.stringify(info)) : null };
