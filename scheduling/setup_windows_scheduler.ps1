<#
.SYNOPSIS
    Register AI Employee tasks in Windows Task Scheduler.

.DESCRIPTION
    Creates two scheduled tasks:
      1. CEO Briefing     — Mon-Fri at 08:00 AM
      2. Weekly Audit     — Every Sunday at 11:00 PM

.USAGE
    Run in an elevated PowerShell session:
        Set-ExecutionPolicy RemoteSigned -Scope CurrentUser
        .\scheduling\setup_windows_scheduler.ps1

.NOTES
    Requires: Claude Code CLI installed globally (npm install -g @anthropic/claude-code)
              ANTHROPIC_API_KEY set in system environment variables
#>

$ErrorActionPreference = "Stop"

# ---------------------------------------------------------------------------
# Configuration
# ---------------------------------------------------------------------------
# Resolve the project root from this script's own location, so the
# scheduler works wherever the repo is cloned.
$ProjectRoot = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
$VaultPath   = "$ProjectRoot\AI_Employee_Vault"
$LogDir      = "$ProjectRoot\logs"
$ClaudeExe   = (Get-Command claude -ErrorAction SilentlyContinue)?.Source

if (-not $ClaudeExe) {
    Write-Warning "Claude Code CLI not found in PATH. Install with: npm install -g @anthropic/claude-code"
    Write-Warning "Continuing — update the task action manually after installing Claude."
    $ClaudeExe = "claude"
}

# Ensure log directory exists
New-Item -ItemType Directory -Force -Path $LogDir | Out-Null

# ---------------------------------------------------------------------------
# Helper: create a task action that runs claude with a skill
# ---------------------------------------------------------------------------
function New-ClaudeAction {
    param(
        [string]$Skill,
        [string]$LogFile
    )
    $args = "--dangerously-skip-permissions -p `"Run the $Skill skill`" >> `"$LogFile`" 2>&1"
    return New-ScheduledTaskAction `
        -Execute $ClaudeExe `
        -Argument $args `
        -WorkingDirectory $VaultPath
}

# ---------------------------------------------------------------------------
# Task 1: CEO Briefing — Monday to Friday at 08:00
# ---------------------------------------------------------------------------
$briefingLogFile  = "$LogDir\ceo-briefing.log"
$briefingAction   = New-ClaudeAction -Skill "/ceo-briefing" -LogFile $briefingLogFile
$briefingTrigger  = New-ScheduledTaskTrigger -Weekly -DaysOfWeek Monday,Tuesday,Wednesday,Thursday,Friday -At "08:00AM"
$briefingSettings = New-ScheduledTaskSettingsSet `
    -ExecutionTimeLimit (New-TimeSpan -Minutes 30) `
    -StartWhenAvailable `
    -RunOnlyIfNetworkAvailable

$briefingPrincipal = New-ScheduledTaskPrincipal `
    -UserId $env:USERNAME `
    -LogonType InteractiveToken `
    -RunLevel Limited

Register-ScheduledTask `
    -TaskName "AIEmployee-CEOBriefing" `
    -TaskPath "\AIEmployee\" `
    -Action $briefingAction `
    -Trigger $briefingTrigger `
    -Settings $briefingSettings `
    -Principal $briefingPrincipal `
    -Description "AI Employee: Generate CEO briefing Mon-Fri at 8 AM" `
    -Force

Write-Host "Registered: AIEmployee-CEOBriefing (Mon-Fri 08:00)" -ForegroundColor Green

# ---------------------------------------------------------------------------
# Task 2: Weekly Audit — Every Sunday at 23:00
# ---------------------------------------------------------------------------
$auditLogFile  = "$LogDir\weekly-audit.log"
$auditAction   = New-ClaudeAction -Skill "/weekly-audit" -LogFile $auditLogFile
$auditTrigger  = New-ScheduledTaskTrigger -Weekly -DaysOfWeek Sunday -At "11:00PM"
$auditSettings = New-ScheduledTaskSettingsSet `
    -ExecutionTimeLimit (New-TimeSpan -Hours 1) `
    -StartWhenAvailable `
    -RunOnlyIfNetworkAvailable

$auditPrincipal = New-ScheduledTaskPrincipal `
    -UserId $env:USERNAME `
    -LogonType InteractiveToken `
    -RunLevel Limited

Register-ScheduledTask `
    -TaskName "AIEmployee-WeeklyAudit" `
    -TaskPath "\AIEmployee\" `
    -Action $auditAction `
    -Trigger $auditTrigger `
    -Settings $auditSettings `
    -Principal $auditPrincipal `
    -Description "AI Employee: Weekly subscription + revenue audit every Sunday at 11 PM" `
    -Force

Write-Host "Registered: AIEmployee-WeeklyAudit (Sundays 23:00)" -ForegroundColor Green

# ---------------------------------------------------------------------------
# Summary
# ---------------------------------------------------------------------------
Write-Host ""
Write-Host "Task Scheduler setup complete." -ForegroundColor Cyan
Write-Host "View tasks: taskschd.msc → Task Scheduler Library → \AIEmployee\"
Write-Host ""
Write-Host "To verify:"
Write-Host "  Get-ScheduledTask -TaskPath '\AIEmployee\' | Select-Object TaskName, State"
