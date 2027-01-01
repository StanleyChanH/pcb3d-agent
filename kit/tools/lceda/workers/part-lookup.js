// part lookup — exact LCSC C-number. Args: { lcsc, multi }
const lcsc = String(__A.lcsc || '').trim().toUpperCase();
if (!/^C\d{3,}$/.test(lcsc)) __fail('BAD_LCSC', `Not an LCSC part number: "${__A.lcsc}"`);
let dev;
try {
  dev = await eda.lib_Device.getByLcscIds(lcsc, undefined, __A.multi ? true : undefined);
} catch (e) {
  __fail('LOOKUP_FAILED', `getByLcscIds(${lcsc}) threw`, { message: e && e.message });
}
if (!dev) __fail('NOT_FOUND', `No device for ${lcsc}`);
const slim = (d) => ({
  name: d.name,
  uuid: d.uuid,
  libraryUuid: d.libraryUuid,
  lcsc: d.supplierId || (d.otherProperty && d.otherProperty['Supplier Part']) || lcsc,
  partClass: d.otherProperty && d.otherProperty['JLCPCB Part Class'],
  manufacturer: d.otherProperty && d.otherProperty['Manufacturer'],
  manufacturerPart: d.otherProperty && d.otherProperty['Manufacturer Part'],
  description: d.description,
  value: d.otherProperty && d.otherProperty.Value,
  footprint: d.footprintName || (d.footprint && d.footprint.name),
  symbol: d.symbolName || (d.symbol && d.symbol.name),
  model3d: d.model3DName,
  datasheet: d.otherProperty && d.otherProperty.Datasheet,
  designator: d.otherProperty && d.otherProperty.Designator,
  supplierFootprint: d.otherProperty && d.otherProperty['Supplier Footprint'],
  addIntoBom: d.otherProperty && d.otherProperty['Add into BOM'],
  pseudo: /^C99/.test(String(d.supplierId || '')),
});
if (Array.isArray(dev)) return { lcsc, matches: dev.map(slim) };
return { lcsc, match: slim(dev) };
