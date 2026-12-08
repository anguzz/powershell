# Get-ManagedIdentityAccess.ps1

## Purpose
Audits the permissions and directory roles assigned to a managed identity in Microsoft Entra.

## Why This Script Exists
Microsoft Entra does not provide a single, consolidated view of a managed identity's permissions.

Managed identities appear under Enterprise Applications but are not regular user accounts.

The Enterprise Application's "Roles and administrators" page shows roles for managing that application, not the tenant-wide directory roles assigned to its service principal.

Entra directory role assignments can be viewed under Identity > Roles & admins > [Role] > Assignments, but must be checked separately.

Microsoft Graph application permissions are managed separately and are not reliably exposed through the standard managed identity portal experience.

Azure RBAC assignments are also maintained in a separate interface.

This script fills that gap by querying Microsoft Graph directly to show:
1. **Graph Application Permissions** - What APIs the identity can call
2. **Entra Directory Roles** - What admin roles are assigned (e.g., Application Admin, Directory Readers)

## Usage

### Basic usage (uses your current Azure context)
```powershell
.\Get-ManagedIdentityAccess.ps1 -IdentityName "your-managed-identity-name"
```

### With specific credentials
```powershell
.\Get-ManagedIdentityAccess.ps1 -IdentityName "your-managed-identity-name" -ClientId "xxx" -TenantId "yyy"
```

### Parameters
- **IdentityName** - The display name of the managed identity (required)
- **ClientId** - Service principal app ID (optional; uses current context if omitted)
- **TenantId** - Tenant ID (optional; uses current context if omitted)

## Output
- **Service Principal Details** - Display name, ID, App ID
- **Graph Permissions** - Application permissions assigned to the identity
- **Directory Roles** - Entra roles like "Helpdesk Administrator", "Directory Readers", etc.

### Example Output
```
=== MANAGED IDENTITY ===

DisplayName : my-automation-identity
Id          : a1b2c3d4-e5f6-47g8-h9i0-j1k2l3m4n5o6
AppId       : 12345678-90ab-cdef-1234-567890abcdef

=== GRAPH APPLICATION PERMISSIONS ===

Permission                              Type
----------                              ----
User.Read.All                          Application
Directory.Read.All                     Application

=== ENTRA DIRECTORY ROLES ===

Role                              Scope
----                              -----
Directory Readers                 /
Application Administrator         /

Query completed successfully.
```


