# Bakes one walk-through garage into app\public\<style>: blender\build-garage.ps1 night   (or warehouse; -Draft for a quick look)
param([Parameter(Mandatory)][ValidateSet('night', 'warehouse')][string]$Style, [switch]$Draft,
      [string[]]$Jobs = @('export', 'wall', 'struct', 'props', 'ceiling', 'light', 'tile', 'env'),
      [string]$Blender = "$env:USERPROFILE\Tools\Blender\Blender Foundation\Blender 5.3\blender.exe")
$root = Split-Path $PSScriptRoot
$cli = "$root\app\node_modules\@gltf-transform\cli\bin\cli.js"
$extra = if ($Draft) { '--draft' }
foreach ($job in $Jobs) {
  & $Blender -b --factory-startup --python-exit-code 1 --python "$PSScriptRoot\garage.py" -- $Style $job $extra | Select-String '^BAKED|^DONE|Error:|File "'
  if ($LASTEXITCODE) { throw "$job failed" }
}
if ($Jobs -contains 'export') {
  node $cli weld "$PSScriptRoot\out\$Style.glb" "$PSScriptRoot\out\$Style.weld.glb" | Out-Null
  if ($LASTEXITCODE) { throw 'weld failed' }
  node $cli meshopt "$PSScriptRoot\out\$Style.weld.glb" "$root\app\public\$Style\hall.glb" --quantize-texcoord 14 | Out-Null
  if ($LASTEXITCODE) { throw 'compression failed' }
}
Get-ChildItem "$root\app\public\$Style" | Select-Object Name, Length
