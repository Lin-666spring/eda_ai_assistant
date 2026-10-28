
const info = await eda.dmt_Project.getCurrentProjectInfo();
return info ? JSON.parse(JSON.stringify(info)) : null;
