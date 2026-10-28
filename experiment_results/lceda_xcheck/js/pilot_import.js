const f = await eda.sys_FileSystem.readFileFromFileSystem('C:/Users/ASUS/Documents/LCEDA-Pro/projects/xcheck_epro2/esp32_test.epro2');
let imported = null;
try {
  imported = await eda.sys_FileManager.importProjectByProjectFile(f, 'JLCEDA Pro', null, {
    operation: 'Offline Client Local Path',
    folderPath: 'C:/Users/ASUS/Documents/LCEDA-Pro/projects/xcheck_eprj3'
  });
} catch (e) {
  return { stage: 'import', error: String((e && e.message) || e) };
}
return { stage: 'imported', imported: JSON.parse(JSON.stringify(imported)) };
