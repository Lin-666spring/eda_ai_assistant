const f = await eda.sys_FileSystem.readFileFromFileSystem('C:/Users/ASUS/Documents/LCEDA-Pro/projects/xcheck_epro2/esp32_test.epro2');
return { name: f.name, size: f.size };
