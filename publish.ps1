# Builds the app and publishes it to GitHub Pages (the gh-pages branch).
$ErrorActionPreference = 'Stop'
$app = "$PSScriptRoot\app"
npm --prefix $app run build
if ($LASTEXITCODE) { throw 'The build failed; nothing was published.' }

$remote = git -C $PSScriptRoot remote get-url origin
$name = git -C $PSScriptRoot config user.name
$mail = git -C $PSScriptRoot config user.email
$dist = "$app\dist"
New-Item -ItemType File -Force "$dist\.nojekyll" | Out-Null
git -C $dist init -q -b gh-pages
git -C $dist config user.name $name
git -C $dist config user.email $mail
git -C $dist config core.autocrlf false
git -C $dist add -A
git -C $dist commit -q -m "Publish site"
# gh-pages only ever holds the latest build, so its history is replaced each time
git -C $dist push -q --force $remote gh-pages
if ($LASTEXITCODE) { throw 'The push failed; the published site is unchanged.' }
Remove-Item "$dist\.git" -Recurse -Force
'Published. GitHub Pages usually updates within a minute or two.'
