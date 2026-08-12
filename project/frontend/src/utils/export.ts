import * as XLSX from 'xlsx'

// Excel 导出工具

/** 将数据导出为 Excel 文件 */
export function exportToExcel(
  data: Record<string, any>[],
  filename: string,
  sheetName = 'Sheet1',
): void {
  const worksheet = XLSX.utils.json_to_sheet(data)
  const workbook = XLSX.utils.book_new()
  XLSX.utils.book_append_sheet(workbook, worksheet, sheetName)
  XLSX.writeFile(workbook, `${filename}.xlsx`)
}
