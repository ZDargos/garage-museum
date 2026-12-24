# Builds one vehicle for the app: Blender export, then compression.
#   blender\build-vehicle.ps1 toyota_sequoia_2003 toyota-sequoia-2003 -Simplify
# -Simplify is for models over about 150,000 triangles (Sequoia, Ninja). On lighter ones it smears shading across flat panels.
param([Parameter(Mandatory)][string]$Script, [Parameter(Mandatory)][string]$Folder, [switch]$Simplify,
      [string]$Blender = "$env:USERPROFILE\Tools\Blender\Blender Foundation\Blender 5.3\blender.exe")
$root = Split-Path $PSScriptRoot
$out = "$PSScriptRoot\out"
$cli = "$root\app\node_modules\@gltf-transform\cli\bin\cli.js"

& $Blender -b --factory-startup --python-exit-code 1 --python "$PSScriptRoot\vehicle.py" -- $Script $Folder export |
  Select-String '^VEHICLE|^EXPORT|Error:|File "'
if ($LASTEXITCODE) { throw 'Blender failed' }
node $cli weld "$out\$Folder.glb" "$out\$Folder.weld.glb" | Out-Null
if ($LASTEXITCODE) { throw 'weld failed' }
$mesh = "$out\$Folder.weld.glb"
if ($Simplify) {
  node $cli simplify $mesh "$out\$Folder.small.glb" --ratio 0.6 --error 0.0002 | Out-Null
  if ($LASTEXITCODE) { throw 'simplify failed' }
  $mesh = "$out\$Folder.small.glb"
}
node $cli resize $mesh "$out\$Folder.fit.glb" --width 2048 --height 2048 | Out-Null   # phone memory; never enlarges
if ($LASTEXITCODE) { throw 'resize failed' }
node $cli webp "$out\$Folder.fit.glb" "$out\$Folder.webp.glb" --quality 88 | Out-Null
if ($LASTEXITCODE) { throw 'texture compression failed' }
node $cli meshopt "$out\$Folder.webp.glb" "$root\app\src\vehicles\$Folder\model.glb" | Out-Null
if ($LASTEXITCODE) { throw 'compression failed' }
node "$root\app\scripts\slim.mjs" $Folder   # drops what is never seen, adds the levels of detail
if ($LASTEXITCODE) { throw 'slimming failed' }
Get-ChildItem "$root\app\src\vehicles\$Folder" | Select-Object Name, Length
