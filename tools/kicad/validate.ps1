param([Parameter(Mandatory=$true)][string]$Project,[string]$Name)
$ErrorActionPreference = 'Stop'
$Project = (Resolve-Path -LiteralPath $Project).Path
if (!$Name) { $Name = Split-Path -Leaf $Project }
$bin = if ($env:KICAD_BIN) { $env:KICAD_BIN } else { Join-Path $env:LOCALAPPDATA 'Programs/KiCad/10.0/bin' }
$cli = Join-Path $bin 'kicad-cli.exe'
$fab = Join-Path $Project 'fab'
New-Item -ItemType Directory -Force -Path $fab | Out-Null
& $cli sch erc --format json --exit-code-violations -o (Join-Path $fab 'erc.json') (Join-Path $Project "hardware/$Name.kicad_sch")
if ($LASTEXITCODE -ne 0) { throw 'ERC failed' }
& $cli pcb drc --format json --schematic-parity --refill-zones --save-board --exit-code-violations -o (Join-Path $fab 'drc.json') (Join-Path $Project "hardware/$Name.kicad_pcb")
if ($LASTEXITCODE -ne 0) { throw 'DRC or schematic parity failed' }
$drc = Get-Content -Raw (Join-Path $fab 'drc.json') | ConvertFrom-Json
if ($drc.violations.Count -or $drc.unconnected_items.Count -or $drc.schematic_parity.Count) { throw 'Nonempty DRC result' }
Write-Output 'ERC, refilled DRC, connectivity, and schematic parity passed.'
