$ErrorActionPreference='Stop'
Set-Location (Split-Path -Parent $PSScriptRoot)
Add-Type -AssemblyName UIAutomationClient
Add-Type -AssemblyName UIAutomationTypes
$exe=(Resolve-Path 'package\UniversalPDFSign\UniversalPDFSign.exe').Path
$p=Start-Process $exe -PassThru
try {
  $root=$null
  for($i=0;$i -lt 30;$i++){
    Start-Sleep -Seconds 1
    $p.Refresh()
    if($p.MainWindowHandle -ne 0){ $root=[System.Windows.Automation.AutomationElement]::FromHandle($p.MainWindowHandle); break }
  }
  if($null -eq $root){throw 'Window not exposed to UI Automation'}
  $nodes=$root.FindAll([System.Windows.Automation.TreeScope]::Descendants,[System.Windows.Automation.Condition]::TrueCondition)
  $rows=@(foreach($node in $nodes){try{[pscustomobject]@{name=$node.Current.Name;type=$node.Current.ControlType.ProgrammaticName;keyboard=$node.Current.IsKeyboardFocusable}}catch{}})
  $report=[pscustomobject]@{window=$root.Current.Name;count=$rows.Count;named=@($rows|Where-Object {$_.name}).Count;focusable=@($rows|Where-Object {$_.keyboard}).Count;nodes=$rows;note='UIA inspection only, not Narrator certification'}
  $report|ConvertTo-Json -Depth 5|Set-Content -Encoding utf8 'dist\accessibility-uia.json'
  if($rows.Count -eq 0 -or $report.named -eq 0 -or $report.focusable -eq 0){Write-Warning 'UIA coverage inadequate; manual assistive technology validation remains mandatory'}
}finally{if(!$p.HasExited){Stop-Process -Id $p.Id -Force}}
