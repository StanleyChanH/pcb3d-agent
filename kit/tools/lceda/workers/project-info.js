// project info: boards, schematics, pages, pcb uuids, on-disk state. Args: {}
const files = await eda.sys_FileSystem.getProjectsPaths?.().catch(() => null);
return {
  project: { uuid: projectId, name: __cur.name, friendlyName: __cur.friendlyName, description: __cur.description },
  boards: __boards.map((b) => ({
    name: b.name,
    schematic: b.schematic && { uuid: b.schematic.uuid, name: b.schematic.name, pages: (b.schematic.page || []).map((p) => ({ uuid: p.uuid, name: p.name })) },
    pcb: b.pcb && { uuid: b.pcb.uuid, name: b.pcb.name },
  })),
  projectsPaths: Array.isArray(files) ? files : null,
};
