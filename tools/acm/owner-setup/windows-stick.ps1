param(
    [ValidateSet('List', 'Format')][string]$Action = 'List',
    [ValidatePattern('^[A-Z]$')][string]$Letter,
    [ValidatePattern('^[0-9a-f]{64}$')][string]$Identity
)
$ErrorActionPreference = 'Stop'
$MinStickBytes = 2000000000
$MaxPartitionBytes = 8GB
$PartitionOffset = 1MB
$AllocationUnitBytes = 4096

function Get-IdentityHash([string]$Key) {
    $hasher = [Security.Cryptography.SHA256]::Create()
    try {
        $bytes = $hasher.ComputeHash([Text.Encoding]::UTF8.GetBytes($Key))
        [BitConverter]::ToString($bytes).Replace('-', '').ToLowerInvariant()
    } finally { $hasher.Dispose() }
}

function Get-DiskIdentity($Disk) {
    Get-IdentityHash (@($Disk.SerialNumber, $Disk.Path, $Disk.Size) -join '|')
}

function Test-OwnerDisk($Disk) {
    $Disk -and $Disk.BusType -eq 'USB' -and -not $Disk.IsBoot -and -not $Disk.IsSystem -and
        -not $Disk.IsReadOnly -and -not $Disk.IsOffline -and $Disk.Path -and $Disk.SerialNumber -and
        $Disk.Size -ge $MinStickBytes
}

function Get-VerifiedDisk($Selection) {
    $matches = @(Get-Disk -Path $Selection.DiskPath)
    if ($matches.Count -ne 1 -or -not (Test-OwnerDisk $matches[0]) -or
        (Get-DiskIdentity $matches[0]) -ne $Selection.DiskIdentity) {
        throw 'The selected USB stick changed. Refresh and select it again.'
    }
    $matches[0]
}

function Get-EligibleStick {
    foreach ($volume in Get-Volume) {
        if (-not $volume.DriveLetter -or $volume.DriveType -ne 'Removable' -or
            "$($volume.DriveLetter):" -eq $env:SystemDrive) { continue }
        $partition = Get-Partition -DriveLetter $volume.DriveLetter
        $disk = Get-Disk -Number $partition.DiskNumber
        if (-not (Test-OwnerDisk $disk) -or $partition.IsBoot -or
            $partition.IsSystem -or $partition.IsHidden -or $partition.IsReadOnly -or
            -not $disk.UniqueId -or -not $disk.SerialNumber -or
            @(Get-Partition -DiskNumber $disk.Number).Count -ne 1) { continue }
        $key = @($disk.UniqueId, $disk.SerialNumber, $disk.Path, $disk.Size,
                 $partition.Offset, $partition.Size) -join '|'
        $id = Get-IdentityHash $key
        [pscustomobject]@{
            Letter = [string]$volume.DriveLetter
            Model = [string]$disk.FriendlyName
            Size = $disk.Size
            PartitionSize = $partition.Size
            FileSystem = [string]$volume.FileSystem
            Identity = $id
            Volume = $volume
            DiskIdentity = Get-DiskIdentity $disk
            DiskPath = $disk.Path
        }
    }
}

if ($Action -eq 'List') {
    ConvertTo-Json -InputObject @(Get-EligibleStick | Select-Object Letter,Model,Size,PartitionSize,FileSystem,Identity,DiskIdentity) -Compress
    exit
}
try {
    $chosen = @(Get-EligibleStick | Where-Object { $_.Letter -eq $Letter -and $_.Identity -eq $Identity })
    if ($chosen.Count -ne 1) { throw 'The selected USB volume changed. Refresh and select it again.' }
    $selected = $chosen[0]
    $disk = Get-VerifiedDisk $selected
    $size = [uint64][Math]::Min($MaxPartitionBytes, $disk.Size - 2 * $PartitionOffset)
    $size -= $size % $PartitionOffset
    Clear-Disk -InputObject $disk -RemoveData -Confirm:$false
    $disk = Get-VerifiedDisk $selected
    Initialize-Disk -InputObject $disk -PartitionStyle MBR -Confirm:$false
    $disk = Get-VerifiedDisk $selected
    $partition = New-Partition -InputObject $disk -Offset $PartitionOffset -Size $size -AssignDriveLetter -MbrType FAT32
    $disk = Get-VerifiedDisk $selected
    if ($disk.PartitionStyle -ne 'MBR' -or $partition.DiskNumber -ne $disk.Number -or
        $partition.PartitionNumber -ne 1 -or $partition.Offset -ne $PartitionOffset -or
        $partition.Size -ne $size -or [int]$partition.MbrType -ne 12 -or
        -not $partition.DriveLetter -or "$($partition.DriveLetter):" -eq $env:SystemDrive -or
        @(Get-Partition -DiskNumber $disk.Number).Count -ne 1) {
        throw 'Windows did not create the expected first MBR partition on the selected USB stick.'
    }
    Format-Volume -Partition $partition -FileSystem FAT32 -AllocationUnitSize $AllocationUnitBytes -NewFileSystemLabel ACM_SETUP -Confirm:$false -Force | Out-Null
    $result = @(Get-EligibleStick | Where-Object { $_.DiskIdentity -eq $selected.DiskIdentity })
    if ($result.Count -ne 1 -or $result[0].FileSystem -ne 'FAT32' -or
        $result[0].PartitionSize -ne $size -or $result[0].Volume.AllocationUnitSize -ne $AllocationUnitBytes) {
        throw 'Windows did not verify the formatted FAT32 partition.'
    }
} catch {
    Write-Error $_
    exit 1
}
exit 0
