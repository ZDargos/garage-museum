# Builds one vehicle for the app: Blender export, then compression.
#   blender\build-vehicle.ps1 toyota_sequoia_2001 toyota-sequoia-2001
param([Parameter(Mandatory)][string]$Script, [Parameter(Mandatory)][string]$Folder,
      [string]$Blender = "$env:USERPROFILE\Tools\Blender\Blender Foundation\Blender 5.3\blender.exe")
$root = Split-Path $PSScriptRoot
$out = "$PSScriptRoot\out"
$cli = "$root\app\node_modules\@gltf-transform\cli\bin\cli.js"

& $Blender -b --factory-startup --python-exit-code 1 --python "$PSScriptRoot\vehicle.py" -- $Script $Folder export |
  Select-String '^VEHICLE|^EXPORT|Error:|File "'
if ($LASTEXITCODE) { throw 'Blender failed' }
node $cli weld "$out\$Folder.glb" "$out\$Folder.weld.glb" | Out-Null
if ($LASTEXITCODE) { throw 'weld failed' }
node $cli simplify "$out\$Folder.weld.glb" "$out\$Folder.small.glb" --ratio 0.6 --error 0.0002 | Out-Null
if ($LASTEXITCODE) { throw 'simplify failed' }
node $cli meshopt "$out\$Folder.small.glb" "$root\app\src\vehicles\$Folder\model.glb" | Out-Null
if ($LASTEXITCODE) { throw 'compression failed' }
Get-ChildItem "$root\app\src\vehicles\$Folder" | Select-Object Name, Length
