param([ValidateSet(64,128)][int]$GB)
$ErrorActionPreference = 'Stop'
$disk = [pscustomobject]@{ BusType='USB'; Number=12; Path='fixture-usb'; UniqueId='test'; SerialNumber='fixture'
    Size=[uint64]($GB * 1000000000L); PartitionStyle='GPT'; FriendlyName='Fixture' }
$partition = [pscustomobject]@{ DiskNumber=12; PartitionNumber=1; Offset=1MB
    Size=$disk.Size-2MB; DriveLetter='R'; MbrType=0 }
$volume = [pscustomobject]@{ DriveType='Removable'; DriveLetter='R'; FileSystem='exFAT'; AllocationUnitSize=0 }
function Get-Volume { $volume }
function Get-Disk { param($Path,$Number) $disk }
function Get-Partition { param($DriveLetter,$DiskNumber) $partition }
function Clear-Disk { param($InputObject,[switch]$RemoveData,$Confirm)
    if ($InputObject -ne $disk -or -not $RemoveData) { throw 'Incorrect erase target' }
    $disk.PartitionStyle='RAW'
}
function Initialize-Disk { param($InputObject,$PartitionStyle,$Confirm)
    if ($InputObject -ne $disk -or $disk.PartitionStyle -ne 'RAW') { throw 'Expected the cleared fixture' }
    $disk.PartitionStyle=$PartitionStyle
}
function New-Partition { param($InputObject,$Offset,$Size,[switch]$AssignDriveLetter,$MbrType)
    if ($InputObject -ne $disk -or $MbrType -ne 'FAT32' -or $disk.PartitionStyle -ne 'MBR' -or
        $Offset -ne 1MB -or $Size -ne 8GB -or -not $AssignDriveLetter) { throw 'Unexpected layout' }
    $partition.Offset=$Offset; $partition.Size=$Size; $partition.MbrType=12
    $partition.DriveLetter='T'; $volume.DriveLetter='T'
    $partition
}
function Format-Volume { param($Partition,$FileSystem,$AllocationUnitSize,$NewFileSystemLabel,$Confirm,[switch]$Force)
    if ($Partition -ne $partition -or $FileSystem -ne 'FAT32' -or $AllocationUnitSize -ne 4096) {
        throw 'Unexpected format arguments'
    }
    $volume.FileSystem=$FileSystem; $volume.AllocationUnitSize=$AllocationUnitSize
}
$tool = Join-Path $PSScriptRoot windows-stick.ps1
$before = (& $tool -Action List | ConvertFrom-Json)[0]
& $tool -Action Format -Letter $before.Letter -Identity $before.Identity
if ($LASTEXITCODE) { throw "Format failed: $LASTEXITCODE" }
$after = (& $tool -Action List | ConvertFrom-Json)[0]
if ($after.Identity -eq $before.Identity -or $after.DiskIdentity -ne $before.DiskIdentity -or
    $after.FileSystem -ne 'FAT32' -or $after.Letter -ne 'T') { throw 'USB re-identification failed' }
[pscustomobject]@{ disk=$disk.Size; offset=$partition.Offset; partition=$partition.Size
    mbrType=$partition.MbrType; cluster=$volume.AllocationUnitSize } | ConvertTo-Json -Compress
