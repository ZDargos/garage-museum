# Builds the app and publishes it to GitHub Pages (the gh-pages branch).
$app = "$PSScriptRoot\app"
npm --prefix $app run build
if ($LASTEXITCODE) { throw 'The build failed; nothing was published.' }
New-Item -ItemType File -Force "$app\dist\.nojekyll" | Out-Null

# Commit app/dist as a branch of its own, through a temporary index, without touching the working branch.
$env:GIT_INDEX_FILE = "$PSScriptRoot\.git\publish-index"
try {
  git -C "$PSScriptRoot" --work-tree="$app\dist" -c core.autocrlf=false add -A -f .
  $tree = git -C "$PSScriptRoot" write-tree
  $commit = git -C "$PSScriptRoot" commit-tree $tree -m 'Publish site'
} finally {
  Remove-Item $env:GIT_INDEX_FILE -ErrorAction SilentlyContinue
  Remove-Item Env:GIT_INDEX_FILE
}
if (-not $commit) { throw 'Could not package the site; nothing was published.' }
# gh-pages only ever holds the latest build, so it is replaced each time
git -C "$PSScriptRoot" push --force origin "${commit}:refs/heads/gh-pages"
if ($LASTEXITCODE) { throw 'The push failed; the published site is unchanged.' }
'Published. GitHub Pages usually updates within a minute or two.'
