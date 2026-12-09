param(
    [Parameter(Mandatory=$true)][string]$Project,
    [string]$Name,
    [switch]$SkipRender
)
$ErrorActionPreference='Stop'
$projectPath=(Resolve-Path -LiteralPath $Project).Path
if(!$Name){$Name=Split-Path -Leaf $projectPath}
$tools=Split-Path -Parent $PSScriptRoot
$bin=if($env:KICAD_BIN){$env:KICAD_BIN}else{Join-Path $env:LOCALAPPDATA 'Programs/KiCad/10.0/bin'}
$cli=Join-Path $bin 'kicad-cli.exe'
$python=Join-Path $bin 'python.exe'
$pcb=Join-Path $projectPath "hardware/$Name.kicad_pcb"
$sch=Join-Path $projectPath "hardware/$Name.kicad_sch"
$fab=Join-Path $projectPath 'fab'
$docs=Join-Path $projectPath 'docs'
$stamp=[guid]::NewGuid().ToString('N')
$stage=Join-Path $fab "staging_$stamp"
$zipTemp=Join-Path $fab ($Name+'_gerbers.new.zip')
$zipFinal=Join-Path $fab ($Name+'_gerbers.zip')
function Run-Checked([string]$exe,[string[]]$arguments){
    & $exe @arguments
    if($LASTEXITCODE -ne 0){throw "Failed ($LASTEXITCODE): $exe $arguments"}
}
New-Item -ItemType Directory -Force -Path $fab,$docs,(Join-Path $docs 'img'),$stage | Out-Null
$copper=@()
foreach($line in Get-Content -LiteralPath $pcb){
    if($line -match '^\s*\(\d+\s+"((?:F|B|In\d+)\.Cu)"'){$copper+=$Matches[1]}
}
if($copper.Count -lt 2){throw 'Could not discover the PCB copper stack'}
$layers=($copper+@('F.Paste','B.Paste','F.Silkscreen','B.Silkscreen','F.Mask','B.Mask','Edge.Cuts')) -join ','
Run-Checked $cli @('pcb','export','gerbers','--check-zones','--layers',$layers,'-o',($stage+'/'),$pcb)
Run-Checked $cli @('pcb','export','drill','--format','excellon','--excellon-separate-th','--excellon-units','mm','--drill-origin','absolute','-o',($stage+'/'),$pcb)
Compress-Archive -Path (Join-Path $stage '*') -DestinationPath $zipTemp -Force
Run-Checked $python @((Join-Path $PSScriptRoot 'verify_fab_package.py'),$pcb,$stage,$zipTemp,(Join-Path $fab 'release_manifest.new.json'))
$gerbers=Join-Path $fab 'gerbers'
if(Test-Path -LiteralPath $gerbers){
    $resolved=(Resolve-Path -LiteralPath $gerbers).Path
    if(!$resolved.StartsWith($projectPath+[IO.Path]::DirectorySeparatorChar)){throw 'Refusing to replace Gerbers outside project'}
    Remove-Item -LiteralPath $resolved -Recurse -Force
}
Move-Item -LiteralPath $stage -Destination $gerbers
Move-Item -LiteralPath $zipTemp -Destination $zipFinal -Force
Remove-Item -LiteralPath (Join-Path $fab 'release_manifest.new.json') -Force
Run-Checked $python @((Join-Path $PSScriptRoot 'verify_fab_package.py'),$pcb,$gerbers,$zipFinal,(Join-Path $fab 'release_manifest.json'))
Run-Checked $cli @('sch','export','pdf','-o',(Join-Path $docs 'schematic.pdf'),$sch)
Run-Checked $cli @('pcb','export','pdf','--layers','F.Cu,F.Silkscreen,Edge.Cuts','-o',(Join-Path $docs 'pcb.pdf'),$pcb)
$step=Join-Path $fab ($Name+'.step')
if(Test-Path -LiteralPath $step){Remove-Item -LiteralPath $step -Force}
& $cli pcb export step --force --subst-models -o $step $pcb
if($LASTEXITCODE -ne 0){
    # kicad-cli returns non-zero when a footprint carries a VRML-only model (no STEP body);
    # the STEP is still written without those bodies. It is a mechanical aid, not a fab file.
    if(!(Test-Path -LiteralPath $step)){throw "Failed ($LASTEXITCODE): STEP export"}
    Write-Warning "STEP written without bodies for VRML-only models (kicad-cli exit $LASTEXITCODE)"
}
if(!$SkipRender){
    Run-Checked $cli @('pcb','render','--side','top','--quality','high','--width','2200','--height','1600','-o',(Join-Path $docs 'img/pcb_top.png'),$pcb)
    Run-Checked $cli @('pcb','render','--side','bottom','--quality','high','--width','2200','--height','1600','-o',(Join-Path $docs 'img/pcb_bottom.png'),$pcb)
    Run-Checked $cli @('pcb','render','--side','top','--perspective','--quality','high','--width','1800','--height','1200','-o',(Join-Path $docs 'img/pcb_3d.png'),$pcb)
}
Write-Output "Exported verified $($copper.Count)-layer fabrication release."
