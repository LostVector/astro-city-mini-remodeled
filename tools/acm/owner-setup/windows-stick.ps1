param(
    [ValidateSet('List', 'Format')][string]$Action = 'List',
    [ValidatePattern('^[A-Z]$')][string]$Letter,
    [ValidatePattern('^[0-9a-f]{64}$')][string]$Identity
)
$ErrorActionPreference = 'Stop'
function Get-EligibleStick {
    foreach ($volume in Get-Volume) {
        if (-not $volume.DriveLetter -or $volume.DriveType -ne 'Removable' -or
            "$($volume.DriveLetter):" -eq $env:SystemDrive) { continue }
        $partition = Get-Partition -DriveLetter $volume.DriveLetter
        $disk = Get-Disk -Number $partition.DiskNumber
        if ($disk.BusType -ne 'USB' -or $disk.IsBoot -or $disk.IsSystem -or
            $disk.IsReadOnly -or $disk.IsOffline -or $partition.IsBoot -or
            $partition.IsSystem -or $partition.IsHidden -or $partition.IsReadOnly -or
            -not $disk.UniqueId -or -not $disk.SerialNumber -or
            @(Get-Partition -DiskNumber $disk.Number).Count -ne 1) { continue }
        $key = @($disk.UniqueId, $disk.SerialNumber, $disk.Path, $disk.Size,
                 $partition.Offset, $partition.Size,
                 $volume.DriveLetter) -join '|'
        $hasher = [Security.Cryptography.SHA256]::Create()
        try {
            $hash = $hasher.ComputeHash([Text.Encoding]::UTF8.GetBytes($key))
            $id = [BitConverter]::ToString($hash).Replace('-', '').ToLowerInvariant()
        } finally { $hasher.Dispose() }
        [pscustomobject]@{
            Letter = [string]$volume.DriveLetter
            Model = [string]$disk.FriendlyName
            Size = $disk.Size
            PartitionSize = $partition.Size
            FileSystem = [string]$volume.FileSystem
            Identity = $id
            Volume = $volume
        }
    }
}

if ($Action -eq 'List') {
    ConvertTo-Json -InputObject @(Get-EligibleStick | Select-Object Letter,Model,Size,PartitionSize,FileSystem,Identity) -Compress
    exit
}
try {
    $chosen = @(Get-EligibleStick | Where-Object { $_.Letter -eq $Letter -and $_.Identity -eq $Identity })
    if ($chosen.Count -ne 1) { throw 'The selected USB volume changed. Refresh and select it again.' }
    if ($chosen[0].PartitionSize -lt 2GB -or $chosen[0].PartitionSize -gt 32GB) {
        throw 'Select a USB stick with one partition between 2 GB and 32 GB.'
    }
    Format-Volume -InputObject $chosen[0].Volume -FileSystem FAT32 -NewFileSystemLabel ACM_SETUP -Confirm:$false -Force | Out-Null
} catch {
    Write-Error $_
    exit 1
}
exit 0
