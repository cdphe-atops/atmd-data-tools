# Program & Site Explorer

!!! info "Coming Soon"
An interactive, searchable catalog of CDPHE `program` → `asset` → `monitoring_location` codes (with copy-pasteable query snippets) is planned for this page.

In the meantime, you can explore all currently published programs, assets, and monitoring locations directly in Python:

```python
import atmd_data_tools as atmd

print("Programs:", atmd.list_programs())
print("Assets:", atmd.list_assets())

# List sites for a specific asset
print("Locations:", atmd.list_locations(asset="coatts-metals"))
```
