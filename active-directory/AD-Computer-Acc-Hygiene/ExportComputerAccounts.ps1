Import-Module ActiveDirectory

$ExportPath = ".\AD_Computer_Account_Inventory.csv"
$Now = Get-Date

# Get all AD computer accounts and relevant properties
$ComputerData = Get-ADComputer -Filter * -Properties `
    whenCreated,
    whenChanged,
    LastLogonDate,
    PasswordLastSet,
    LogonCount,
    OperatingSystem,
    OperatingSystemVersion,
    DNSHostName,
    IPv4Address,
    Description,
    ManagedBy,
    Location,
    userAccountControl,
    servicePrincipalName,
    msDS-SupportedEncryptionTypes,
    ProtectedFromAccidentalDeletion |
ForEach-Object {

    $UAC = [int64]$_.userAccountControl

    # Calculate days since recorded AD activity
    $DaysInactive = if ($_.LastLogonDate) {
        [math]::Floor(($Now - $_.LastLogonDate).TotalDays)
    }
    else {
        $null
    }

    # Extract OU/container path from DistinguishedName
    $DirectoryPath = if ($_.DistinguishedName -match '^[^,]+,(.+)$') {
        $Matches[1]
    }
    else {
        $null
    }

    [PSCustomObject]@{
        Name                            = $_.Name
        SamAccountName                  = $_.SamAccountName
        Enabled                         = $_.Enabled
        DNSHostName                     = $_.DNSHostName
        IPv4Address                     = $_.IPv4Address

        OperatingSystem                 = $_.OperatingSystem
        OperatingSystemVersion          = $_.OperatingSystemVersion

        CreatedDate                     = if ($_.whenCreated) {
            $_.whenCreated.ToString("yyyy-MM-dd HH:mm:ss")
        } else { $null }

        ModifiedDate                    = if ($_.whenChanged) {
            $_.whenChanged.ToString("yyyy-MM-dd HH:mm:ss")
        } else { $null }

        LastLogonDate                   = if ($_.LastLogonDate) {
            $_.LastLogonDate.ToString("yyyy-MM-dd HH:mm:ss")
        } else { $null }

        PasswordLastSet                 = if ($_.PasswordLastSet) {
            $_.PasswordLastSet.ToString("yyyy-MM-dd HH:mm:ss")
        } else { $null }

        DaysInactive                    = $DaysInactive
        Inactive60Days                  = ($null -eq $DaysInactive -or $DaysInactive -ge 60)
        NoRecordedLastLogon             = ($null -eq $_.LastLogonDate)
        NoOperatingSystem               = [string]::IsNullOrWhiteSpace($_.OperatingSystem)
        NoPasswordLastSet               = ($null -eq $_.PasswordLastSet)

        LogonCount                      = $_.LogonCount
        UserAccountControl              = $UAC

        # UAC 32
        PasswordNotRequired             = (($UAC -band 32) -eq 32)

        # UAC 4096
        WorkstationTrustAccount         = (($UAC -band 4096) -eq 4096)

        # Exact 4128 fingerprint
        ExactUAC4128                    = ($UAC -eq 4128)

        PotentialPreCreatedCandidate    = (
            (($UAC -band 32) -eq 32) -and
            (($UAC -band 4096) -eq 4096) -and
            ($null -eq $_.LastLogonDate) -and
            ($null -eq $_.PasswordLastSet) -and
            [string]::IsNullOrWhiteSpace($_.OperatingSystem)
        )

        Description                     = $_.Description
        Location                        = $_.Location
        ManagedBy                       = $_.ManagedBy
        ProtectedFromAccidentalDeletion = $_.ProtectedFromAccidentalDeletion
        SupportedEncryptionTypes        = $_.'msDS-SupportedEncryptionTypes'

        SPNCount = @($_.servicePrincipalName).Count
        ServicePrincipalNames = $_.servicePrincipalName -join "; "

        OrganizationalPath = $DirectoryPath
        DistinguishedName = $_.DistinguishedName
        ObjectGUID = $_.ObjectGUID
        SID = $_.SID.Value



    }
}

# Sort and export
$ComputerData |
    Sort-Object Name |
    Export-Csv -Path $ExportPath -NoTypeInformation -Encoding UTF8

# Summary
Write-Host ""
Write-Host "AD computer inventory export completed."
Write-Host "Total computer accounts: $($ComputerData.Count)"
Write-Host "Inactive 60+ days or no recorded logon: $(($ComputerData | Where-Object Inactive60Days).Count)"
Write-Host "Exact UAC 4128: $(($ComputerData | Where-Object ExactUAC4128).Count)"
Write-Host "Potential pre-created candidates: $(($ComputerData | Where-Object PotentialPreCreatedCandidate).Count)"
Write-Host "Output: $((Resolve-Path $ExportPath).Path)"