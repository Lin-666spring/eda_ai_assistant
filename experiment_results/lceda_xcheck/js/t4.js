const items = await eda.sys_FileManager.listFilesOfFileSystem('C:/Users/ASUS/Documents/LCEDA-Pro/projects/xcheck_epro2');
return { n: items ? items.length : null };
