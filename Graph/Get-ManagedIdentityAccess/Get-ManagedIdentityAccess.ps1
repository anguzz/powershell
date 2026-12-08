
param(
    [Parameter(Mandatory = $false)]
    [string]$IdentityName = "", # Provide the managed identity display name here
    
    [Parameter(Mandatory = $false)]
    [string]$ClientId = "",
    
    [Parameter(Mandatory = $false)]
    [string]$TenantId = ""
)

try {
    $graphParams = @{
        Scopes    = @(
            "RoleManagement.Read.Directory",
            "Directory.Read.All",
            "User.Read.All"
        )
        NoWelcome = $true
    }
    
    if ($ClientId) { $graphParams['ClientId'] = $ClientId }
    if ($TenantId) { $graphParams['TenantId'] = $TenantId }
    
    Connect-MgGraph @graphParams -ErrorAction Stop
}
catch {
    Write-Error "Failed to connect to Microsoft Graph: $_"
    exit 1
}

# Find managed identity service principal
try {
    $sp = Get-MgServicePrincipal `
        -Filter "displayName eq '$IdentityName'" `
        -ErrorAction Stop
}
catch {
    Write-Error "Failed to query service principal: $_"
    exit 1
}

if (-not $sp) {
    Write-Error "Managed identity '$IdentityName' not found."
    exit 1
}

Write-Host "`n=== MANAGED IDENTITY ===" -ForegroundColor Cyan

$sp | Select-Object DisplayName, Id, AppId | Format-List

# Get Microsoft Graph service principal
try {
    $graph = Get-MgServicePrincipal `
        -Filter "appId eq '00000003-0000-0000-c000-000000000000'" ` # Microsoft Graph default appId
        -Property "id,appId,appRoles" `
        -ErrorAction Stop
}
catch {
    Write-Error "Failed to retrieve Microsoft Graph service principal: $_"
    exit 1
}

# Check Microsoft Graph application permissions
Write-Host "`n=== GRAPH APPLICATION PERMISSIONS ===" -ForegroundColor Cyan

try {
    $assignments = Get-MgServicePrincipalAppRoleAssignment `
        -ServicePrincipalId $sp.Id -All `
        -ErrorAction Stop |
        Where-Object { $_.ResourceId -eq $graph.Id }
}
catch {
    Write-Error "Failed to retrieve app role assignments: $_"
    exit 1
}

if ($assignments) {
    $assignments | ForEach-Object {
        $assignment = $_
        $role = $graph.AppRoles | Where-Object { $_.Id -eq $assignment.AppRoleId }
        
        [PSCustomObject]@{
            Permission = $role.Value
            Type       = "Application"
        }
    } | Format-Table -AutoSize
}
else {
    Write-Host "No Graph application permissions assigned." -ForegroundColor Yellow
}

# Check direct Entra directory role assignments
Write-Host "`n=== ENTRA DIRECTORY ROLES ===" -ForegroundColor Cyan

try {
    $directoryRoles = Get-MgRoleManagementDirectoryRoleAssignment `
        -Filter "principalId eq '$($sp.Id)'" -All `
        -ErrorAction Stop
}
catch {
    Write-Error "Failed to retrieve directory role assignments: $_"
    exit 1
}

if ($directoryRoles) {
    $directoryRoles | ForEach-Object {
        $assignment = $_
        
        try {
            $role = Get-MgRoleManagementDirectoryRoleDefinition `
                -UnifiedRoleDefinitionId $assignment.RoleDefinitionId `
                -ErrorAction Stop
        }
        catch {
            Write-Warning "Failed to retrieve role definition for $($assignment.RoleDefinitionId): $_"
            return
        }

        [PSCustomObject]@{
            Role  = $role.DisplayName
            Scope = $assignment.DirectoryScopeId
        }
    } | Format-Table -AutoSize
}
else {
    Write-Host "No direct Entra directory roles assigned." -ForegroundColor Yellow
}

Write-Host "`nQuery completed successfully." -ForegroundColor Green