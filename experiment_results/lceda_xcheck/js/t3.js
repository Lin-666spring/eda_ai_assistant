const f = await eda.sys_FileSystem.readFileFromFileSystem('C:/Users/ASUS/Documents/LCEDA-Pro/projects/xcheck_epro2/esp32_test.epro2');
let r = null;
try {
  r = await eda.sys_FileManager.importProjectByProjectFile(f, 'JLCEDA Pro');
} catch (e) {
  return { stage: 'import', error: String((e && e.message) || e) };
}
return { stage: 'ok', r: JSON.parse(JSON.stringify(r)) };
