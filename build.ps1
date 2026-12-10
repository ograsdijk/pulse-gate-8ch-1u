param([switch]$SkipRender,[switch]$RefreshParts)
# Full regeneration and release of pulse_gate_8ch_1u. The generators in scripts/ are the
# source of truth: footprints -> schematic -> netlist checks -> routed PCB -> ERC/DRC/parity
# -> isolation audit -> JLC BOM/CPL -> 1U front plate -> Gerbers, drills, STEP and renders.
$ErrorActionPreference='Stop'
$root=$PSScriptRoot
$name='pulse_gate_8ch_1u'          # file names; independent of the checkout folder name
$tools=Join-Path $root 'tools'
$bin=if($env:KICAD_BIN){$env:KICAD_BIN}else{Join-Path $env:LOCALAPPDATA 'Programs/KiCad/10.0/bin'}
$python=Join-Path $bin 'python.exe'
$cli=Join-Path $bin 'kicad-cli.exe'
$sch=Join-Path $root "hardware/$name.kicad_sch"
$pcb=Join-Path $root "hardware/$name.kicad_pcb"
$net=Join-Path $root 'docs/draft.net.xml'
$fab=Join-Path $root 'fab'
$geometry=Join-Path $root 'docs/board_geometry.json'
$extra=Join-Path $root 'scripts/assembly_extra.json'
function Run-Checked([string]$exe,[string[]]$arguments){
    & $exe @arguments
    if($LASTEXITCODE -ne 0){throw "Failed ($LASTEXITCODE): $exe $arguments"}
}
Run-Checked $python @((Join-Path $root 'scripts/gen_footprints.py'))
Run-Checked $python @((Join-Path $root 'scripts/gen_schematic.py'))
Run-Checked $cli @('sch','export','netlist','--format','kicadxml','-o',$net,$sch)
# keep the checkout path out of the published netlist
[IO.File]::WriteAllText($net,((Get-Content -Raw -Encoding UTF8 $net) -replace '<source>[A-Za-z]:[^<]*[\\/]([^\\/<]+)</source>','<source>hardware/$1</source>'),(New-Object Text.UTF8Encoding $false))
Run-Checked $python @((Join-Path $root 'scripts/check_draft.py'),$net)
Run-Checked $python @((Join-Path $root 'scripts/gen_pcb.py'))
& (Join-Path $tools 'kicad/validate.ps1') -Project $root -Name $name
Run-Checked $python @((Join-Path $root 'scripts/check_isolation.py'))
$hand='CM1,'+((0..7|ForEach-Object{"JIN$_,JOUT$_"}) -join ',')
Run-Checked $python @((Join-Path $tools 'kicad/export_board.py'),$pcb,$fab,$geometry,'--hand-fit',$hand,'--extra-assembly',$extra,'--group-bom')
Run-Checked $python @((Join-Path $root 'scripts/check_cpl.py'))
$auditBase=@((Join-Path $tools 'jlcpcb/audit_bom.py'),$geometry,(Join-Path $fab 'BOM_jlcpcb.csv'),(Join-Path $fab 'CPL_jlcpcb.csv'),(Join-Path $fab 'hand_fit.csv'))
Run-Checked $python @($auditBase+(Join-Path $fab 'assembly_audit.json')+@('--extra-assembly',$extra))
if($RefreshParts){
    Run-Checked $python @($auditBase+(Join-Path $fab 'jlc_stock_audit.json')+@('--extra-assembly',$extra,'--refresh'))
}
# CAD python for the front panel (cadquery, ezdxf, reportlab, pymupdf): $env:CAD_PYTHON,
# else this repository's .venv-cad (see README.md)
$cadPython=if($env:CAD_PYTHON){$env:CAD_PYTHON}else{Join-Path $root '.venv-cad/Scripts/python.exe'}
if(!(Test-Path -LiteralPath $cadPython)){
    throw "No CAD python at $cadPython. Create it: uv venv --python 3.12 .venv-cad; uv pip install --python .venv-cad/Scripts/python.exe -r tools/requirements-hardware.txt"
}
$panel=Join-Path $root 'mechanical/front_panel'
Run-Checked $cadPython @((Join-Path $tools 'mechanical/front_panel.py'),$geometry,$panel,(Join-Path $root 'mechanical/front_panel_spec.json'))
Run-Checked $cadPython @((Join-Path $root 'scripts/panel_marking_drawing.py'),$panel)
$panelFiles=@('01_panel_cut_only.dxf','02_front_engraving_only.dxf','03_panel_cut_and_engraving_layers.dxf','front_panel.step','front_panel_dimensioned.pdf','front_panel_laser_marking.pdf','front_panel_preview.svg','inspection_coordinates.csv','README.md','validation_report.txt','manufacturing_manifest.sha256','sources')
Compress-Archive -LiteralPath ($panelFiles | ForEach-Object { Join-Path $panel $_ }) -DestinationPath (Join-Path $panel 'front_panel_manufacturing.zip') -Force
$release=Join-Path $tools 'kicad/export_release.ps1'
if($SkipRender){ & $release -Project $root -Name $name -SkipRender } else { & $release -Project $root -Name $name }
Write-Output 'Build complete: generated, validated, isolation-audited PCB release with assembly files.'
