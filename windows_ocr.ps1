# Windows PowerShell 5.1 menyediakan akses ke mesin OCR bawaan Windows.
$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName System.Runtime.WindowsRuntime
$null = [Windows.Storage.StorageFile, Windows.Storage, ContentType=WindowsRuntime]
$null = [Windows.Storage.Streams.IRandomAccessStream, Windows.Storage.Streams, ContentType=WindowsRuntime]
$null = [Windows.Graphics.Imaging.BitmapDecoder, Windows.Graphics.Imaging, ContentType=WindowsRuntime]
$null = [Windows.Graphics.Imaging.SoftwareBitmap, Windows.Graphics.Imaging, ContentType=WindowsRuntime]
$null = [Windows.Media.Ocr.OcrEngine, Windows.Foundation, ContentType=WindowsRuntime]
$null = [Windows.Media.Ocr.OcrResult, Windows.Foundation, ContentType=WindowsRuntime]

# Ubah operasi WinRT yang asinkron ke hasil yang bisa dibaca PowerShell.
$asTask = [System.WindowsRuntimeSystemExtensions].GetMethods() | Where-Object {
    $_.Name -eq 'AsTask' -and $_.GetParameters().Count -eq 1 -and
    $_.GetParameters()[0].ParameterType.Name -eq 'IAsyncOperation' + [char]96 + '1'
} | Select-Object -First 1
function Wait-Result($op, [type]$resultType) {
    $job = $asTask.MakeGenericMethod($resultType).Invoke($null, @($op))
    return $job.GetAwaiter().GetResult()
}

function Read-InvoiceGrid([string]$path) {
    $file = Wait-Result ([Windows.Storage.StorageFile]::GetFileFromPathAsync($path)) ([Windows.Storage.StorageFile])
    $stream = Wait-Result ($file.OpenAsync([Windows.Storage.FileAccessMode]::Read)) ([Windows.Storage.Streams.IRandomAccessStream])
    try {
        $decoder = Wait-Result ([Windows.Graphics.Imaging.BitmapDecoder]::CreateAsync($stream)) ([Windows.Graphics.Imaging.BitmapDecoder])
        $bitmap = Wait-Result ($decoder.GetSoftwareBitmapAsync()) ([Windows.Graphics.Imaging.SoftwareBitmap])
        $result = Wait-Result ($engine.RecognizeAsync($bitmap)) ([Windows.Media.Ocr.OcrResult])
        foreach ($line in $result.Lines) {
            foreach ($word in $line.Words) {
                $box = $word.BoundingRect
                [PSCustomObject]@{x=[int]$box.X; y=[int]$box.Y; text=$word.Text}
            }
        }
    } finally {
        if ($bitmap) { $bitmap.Dispose() }
        $stream.Dispose()
    }
}

[Console]::OutputEncoding = [Text.Encoding]::UTF8
$lang = [Windows.Media.Ocr.OcrEngine]::AvailableRecognizerLanguages |
    Where-Object { $_.LanguageTag -like 'en-*' } | Select-Object -First 1
if (-not $lang) { throw 'Pasang pengenalan teks bahasa Inggris di Settings > Language terlebih dahulu.' }
$engine = [Windows.Media.Ocr.OcrEngine]::TryCreateFromLanguage($lang)
$grid = Join-Path $env:INVOICE_WORK 'warmup.png'
$null = Read-InvoiceGrid $grid
[Console]::WriteLine('READY')
while (($request = [Console]::ReadLine()) -match '^READ([0-9]+)$') {
    $grid = Join-Path $env:INVOICE_WORK ("grid" + $Matches[1] + ".png")
    $words = @(Read-InvoiceGrid $grid)
    [Console]::WriteLine((ConvertTo-Json -Compress -InputObject $words))
}
