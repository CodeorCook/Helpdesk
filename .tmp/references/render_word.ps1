$ErrorActionPreference = 'Stop'
$taskRoot = (Get-Location).Path
$inputPath = Join-Path $taskRoot 'nhom09_baocao_temp_cited.docx'
$pdfPath = Join-Path $taskRoot '.tmp\references\word-preview.pdf'
$metaPath = Join-Path $taskRoot '.tmp\references\word-pages.json'
$word = $null
$document = $null
try {
    $word = New-Object -ComObject Word.Application
    $word.Visible = $false
    $word.DisplayAlerts = 0
    $word.AutomationSecurity = 3
    $oldFields = $word.Options.UpdateFieldsAtPrint
    $oldLinks = $word.Options.UpdateLinksAtPrint
    $word.Options.UpdateFieldsAtPrint = $false
    $word.Options.UpdateLinksAtPrint = $false
    $document = $word.Documents.Open($inputPath, $false, $true, $false)
    $document.Repaginate()
    $start = 0
    if ($document.TablesOfContents.Count -gt 0) { $start = $document.TablesOfContents.Item(1).Range.End }
    function Find-HeadingRange($value) {
        $r = $document.Range($start, $document.Content.End)
        $r.Find.ClearFormatting()
        $r.Find.Text = $value
        if (-not $r.Find.Execute()) { throw "Heading was not found: $value" }
        return $r
    }
    $chapter = Find-HeadingRange 'GIỚI THIỆU ĐỀ TÀI'
    $chapter2 = Find-HeadingRange 'KHẢO SÁT HỆ THỐNG ODOO'
    $references = Find-HeadingRange 'TÀI LIỆU THAM KHẢO'
    $appendix = Find-HeadingRange 'PHỤ LỤC'
    $meta = @{
        pages = $document.ComputeStatistics(2)
        chapter1_from = $chapter.Information(3)
        chapter1_to = $document.Range($chapter2.Start - 1, $chapter2.Start - 1).Information(3)
        references_from = $references.Information(3)
        references_to = $document.Range($appendix.Start - 1, $appendix.Start - 1).Information(3)
    }
    $document.ExportAsFixedFormat($pdfPath, 17)
    $meta | ConvertTo-Json | Set-Content -LiteralPath $metaPath -Encoding UTF8
    Write-Output ($meta | ConvertTo-Json -Compress)
} finally {
    if ($document) { $document.Close(0) }
    if ($word) {
        if ($null -ne $oldFields) { $word.Options.UpdateFieldsAtPrint = $oldFields }
        if ($null -ne $oldLinks) { $word.Options.UpdateLinksAtPrint = $oldLinks }
        $word.Quit()
    }
}
