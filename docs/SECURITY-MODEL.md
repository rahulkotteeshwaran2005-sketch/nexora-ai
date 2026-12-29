# Security model in this demo

| Capability | Super Admin | Company Admin | Employee |
|---|---:|---:|---:|
| Sign in to role portal | Yes | Yes | Yes |
| View company documents | Platform demo scope | Own company | Own company, read-only |
| Upload official PDF | Yes | Own company | No |
| Delete official PDF | Yes | Own company | No |
| Ask knowledge questions | Yes | Own company | Own company |
| View users | All demo users | Own company | No |
| View audit activity | Platform | Own company | No |

The API applies these rules. Frontend visibility is only a usability layer. The demo currently has one seeded company; it is not a complete tenant-management product.
